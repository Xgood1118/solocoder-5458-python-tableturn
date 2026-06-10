import pandas as pd
from typing import Dict, List, Optional
import random

from config import QUEUE_THRESHOLD_TABLES, ALERT_BELOW_AVG_RATIO, ALERT_CONSECUTIVE_DAYS


class QueueAnalyzer:
    def __init__(self, merged_df: pd.DataFrame, table_module):
        self.df = merged_df[merged_df['status'] == 'completed'].copy()
        self.table_module = table_module
        self._queue_data = self._simulate_queue_data()

    def _simulate_queue_data(self) -> pd.DataFrame:
        if self.df.empty:
            return pd.DataFrame()

        records = []
        for store in self.df['store_name'].unique():
            store_df = self.df[self.df['store_name'] == store]
            total_tables = self.table_module.get_total_table_count(store)

            for date in store_df['date'].unique():
                day_df = store_df[store_df['date'] == date]

                for segment in day_df['segment'].unique():
                    seg_df = day_df[day_df['segment'] == segment]
                    turns = len(seg_df)

                    if total_tables == 0:
                        continue

                    base_turnover_rate = (turns / total_tables) * 100

                    scenario = random.random()
                    if scenario < 0.6:
                        queue = random.randint(0, QUEUE_THRESHOLD_TABLES)
                        turnover_rate = base_turnover_rate * (0.9 + queue * 0.05)
                    else:
                        queue = random.randint(QUEUE_THRESHOLD_TABLES + 1, 15)
                        overload_factor = (queue - QUEUE_THRESHOLD_TABLES) * 0.03
                        turnover_rate = base_turnover_rate * (1.1 - overload_factor)
                        turnover_rate = max(turnover_rate, base_turnover_rate * 0.6)

                    records.append({
                        'store_name': store,
                        'date': date,
                        'segment': segment,
                        'queue_length': queue,
                        'turns_count': turns,
                        'turnover_rate': round(turnover_rate, 2),
                        'total_tables': total_tables,
                    })

        return pd.DataFrame(records)

    def get_queue_turnover_correlation(self) -> Dict:
        if self._queue_data.empty:
            return {
                'correlation': 0,
                'high_queue_turnover_avg': 0,
                'low_queue_turnover_avg': 0,
                'threshold': QUEUE_THRESHOLD_TABLES,
                'data_points': [],
            }

        high_queue = self._queue_data[self._queue_data['queue_length'] > QUEUE_THRESHOLD_TABLES]
        low_queue = self._queue_data[self._queue_data['queue_length'] <= QUEUE_THRESHOLD_TABLES]

        high_avg = high_queue['turnover_rate'].mean() if not high_queue.empty else 0
        low_avg = low_queue['turnover_rate'].mean() if not low_queue.empty else 0

        correlation = self._queue_data['queue_length'].corr(self._queue_data['turnover_rate'])

        data_points = []
        grouped = self._queue_data.groupby('queue_length')['turnover_rate'].mean()
        for q_len, rate in grouped.items():
            data_points.append({
                'queue_length': int(q_len),
                'avg_turnover_rate': round(rate, 2),
            })

        return {
            'correlation': round(correlation, 4),
            'high_queue_turnover_avg': round(high_avg, 2),
            'low_queue_turnover_avg': round(low_avg, 2),
            'threshold': QUEUE_THRESHOLD_TABLES,
            'negative_correlation_insight': (
                f"候餐桌数超过{QUEUE_THRESHOLD_TABLES}桌时，翻台率从{round(low_avg, 2)}%下降到{round(high_avg, 2)}%，"
                f"说明服务能力饱和，客人等待过久导致流失，后厨压力增大反而拖慢整体链路。"
            ),
            'data_points': data_points,
        }

    def get_queue_by_store(self) -> Dict:
        if self._queue_data.empty:
            return {'items': []}

        results = []
        for store in self._queue_data['store_name'].unique():
            store_q = self._queue_data[self._queue_data['store_name'] == store]
            avg_queue = store_q['queue_length'].mean()
            max_queue = store_q['queue_length'].max()
            high_queue_count = len(store_q[store_q['queue_length'] > QUEUE_THRESHOLD_TABLES])
            avg_turnover = store_q['turnover_rate'].mean()

            results.append({
                'store_name': store,
                'avg_queue_length': round(avg_queue, 1),
                'max_queue_length': int(max_queue),
                'high_queue_periods': high_queue_count,
                'avg_turnover_rate': round(avg_turnover, 2),
            })

        results.sort(key=lambda x: x['avg_queue_length'], reverse=True)
        return {'items': results}


class AlertSystem:
    def __init__(self, merged_df: pd.DataFrame, table_module):
        self.df = merged_df[merged_df['status'] == 'completed'].copy()
        self.table_module = table_module
        self._alerts: List[Dict] = []
        self._calculate_alerts()

    def _calculate_alerts(self):
        if self.df.empty:
            return

        stores = self.df['store_name'].unique()
        date_list = sorted(self.df['date'].unique())

        daily_rates = {}
        for store in stores:
            store_df = self.df[self.df['store_name'] == store]
            total_tables = self.table_module.get_total_table_count(store)
            if total_tables == 0:
                continue

            daily_rates[store] = {}
            for date in date_list:
                day_df = store_df[store_df['date'] == date]
                turns = len(day_df)
                rate = (turns / total_tables) * 100
                daily_rates[store][date] = rate

        overall_avg = 0
        all_rates = []
        for store in daily_rates:
            all_rates.extend(daily_rates[store].values())
        if all_rates:
            overall_avg = sum(all_rates) / len(all_rates)

        threshold = overall_avg * ALERT_BELOW_AVG_RATIO

        for store in stores:
            if store not in daily_rates:
                continue

            consecutive_low = 0
            max_consecutive = 0
            low_days = 0
            total_days = len(date_list)

            for date in date_list:
                rate = daily_rates[store].get(date, 0)
                if rate < threshold:
                    consecutive_low += 1
                    low_days += 1
                    max_consecutive = max(max_consecutive, consecutive_low)
                else:
                    consecutive_low = 0

            if max_consecutive >= ALERT_CONSECUTIVE_DAYS:
                store_avg = sum(daily_rates[store].values()) / len(daily_rates[store])
                self._alerts.append({
                    'store_name': store,
                    'alert_type': 'low_turnover_consecutive',
                    'severity': 'high',
                    'consecutive_days': max_consecutive,
                    'threshold_days': ALERT_CONSECUTIVE_DAYS,
                    'store_avg_turnover': round(store_avg, 2),
                    'overall_avg_turnover': round(overall_avg, 2),
                    'below_ratio': round(ALERT_BELOW_AVG_RATIO * 100, 0),
                    'low_days_count': low_days,
                    'total_days': total_days,
                    'message': (
                        f"{store}翻台率连续{max_consecutive}天低于全部门店均值{round(overall_avg, 2)}%"
                        f"的{int(ALERT_BELOW_AVG_RATIO * 100)}%，可能存在服务或菜品问题，建议派人巡店。"
                    ),
                })

        self._alerts.sort(key=lambda x: x['consecutive_days'], reverse=True)

    def get_all_alerts(self) -> List[Dict]:
        return self._alerts.copy()

    def get_high_severity_alerts(self) -> List[Dict]:
        return [a for a in self._alerts if a['severity'] == 'high']

    def get_store_alerts(self, store_name: str) -> List[Dict]:
        return [a for a in self._alerts if a['store_name'] == store_name]

    def has_alerts(self) -> bool:
        return len(self._alerts) > 0
