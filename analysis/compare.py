import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional

from config import HOLIDAYS_2025
from data.segment import get_all_segments


class CompareEngine:
    def __init__(self, merged_df: pd.DataFrame, table_module):
        self.df = merged_df
        self.table_module = table_module

    def _is_holiday(self, date_obj) -> bool:
        return date_obj.strftime('%Y-%m-%d') in HOLIDAYS_2025

    def calculate_turnover_rate(
        self,
        group_by: str,
        store_filter: Optional[str] = None,
        date_filter: Optional[str] = None,
    ) -> Dict:
        df = self.df.copy()
        if df.empty:
            return {'items': [], 'overall_avg': 0}

        if store_filter:
            df = df[df['store_name'] == store_filter]
        if date_filter:
            df = df[df['date'].astype(str) == date_filter]

        if df.empty:
            return {'items': [], 'overall_avg': 0}

        df = df[df['status'] == 'completed']

        if group_by == 'store':
            return self._by_store(df)
        elif group_by == 'segment':
            return self._by_segment(df, store_filter)
        elif group_by == 'weekday':
            return self._by_weekday(df, store_filter)
        elif group_by == 'holiday':
            return self._by_holiday(df, store_filter)
        elif group_by == 'table_type':
            return self._by_table_type(df, store_filter)
        else:
            return {'items': [], 'overall_avg': 0}

    def _by_store(self, df: pd.DataFrame) -> Dict:
        date_list = sorted(df['date'].unique())
        stores = df['store_name'].unique()

        results = []
        for store in stores:
            store_df = df[df['store_name'] == store]
            total_tables = self.table_module.get_total_table_count(store)
            if total_tables == 0:
                continue

            total_turns = len(store_df)
            days_count = len(date_list)
            avg_daily_turns = total_turns / days_count if days_count > 0 else 0
            turnover_rate = (avg_daily_turns / total_tables) * 100

            results.append({
                'store_name': store,
                'total_tables': total_tables,
                'total_turns': total_turns,
                'avg_daily_turns': round(avg_daily_turns, 2),
                'turnover_rate': round(turnover_rate, 2),
                'days_count': days_count,
            })

        results.sort(key=lambda x: x['turnover_rate'], reverse=True)

        overall_avg = sum(r['turnover_rate'] for r in results) / len(results) if results else 0

        return {
            'items': results,
            'overall_avg': round(overall_avg, 2),
        }

    def _by_segment(self, df: pd.DataFrame, store_filter: Optional[str]) -> Dict:
        segments = get_all_segments()
        stores = df['store_name'].unique() if not store_filter else [store_filter]

        total_tables_by_store = {}
        for store in stores:
            total_tables_by_store[store] = self.table_module.get_total_table_count(store)

        results = []
        for seg_name in segments.keys():
            seg_df = df[df['segment'] == seg_name]
            if seg_df.empty:
                continue

            date_list = sorted(seg_df['date'].unique())
            total_turns = len(seg_df)

            total_tables_all = sum(total_tables_by_store.values())
            days_count = len(date_list)

            if total_tables_all == 0 or days_count == 0:
                continue

            avg_daily_turns = total_turns / days_count
            turnover_rate = (avg_daily_turns / total_tables_all) * 100

            results.append({
                'segment': seg_name,
                'total_turns': total_turns,
                'avg_daily_turns': round(avg_daily_turns, 2),
                'turnover_rate': round(turnover_rate, 2),
                'days_count': days_count,
            })

        overall_avg = sum(r['turnover_rate'] for r in results) / len(results) if results else 0

        return {
            'items': results,
            'overall_avg': round(overall_avg, 2),
        }

    def _by_weekday(self, df: pd.DataFrame, store_filter: Optional[str]) -> Dict:
        weekday_names = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
        stores = df['store_name'].unique() if not store_filter else [store_filter]

        total_tables_by_store = {}
        for store in stores:
            total_tables_by_store[store] = self.table_module.get_total_table_count(store)

        total_tables_all = sum(total_tables_by_store.values())

        results = []
        for wd_idx, wd_name in enumerate(weekday_names):
            wd_df = df[df['weekday'] == wd_idx]
            if wd_df.empty:
                continue

            weeks_count = wd_df['date'].nunique()
            if weeks_count == 0:
                continue

            total_turns = len(wd_df)
            avg_daily_turns = total_turns / weeks_count

            if total_tables_all == 0:
                continue

            turnover_rate = (avg_daily_turns / total_tables_all) * 100

            results.append({
                'weekday': wd_name,
                'weekday_idx': wd_idx,
                'total_turns': total_turns,
                'avg_daily_turns': round(avg_daily_turns, 2),
                'turnover_rate': round(turnover_rate, 2),
                'days_count': weeks_count,
            })

        overall_avg = sum(r['turnover_rate'] for r in results) / len(results) if results else 0

        return {
            'items': results,
            'overall_avg': round(overall_avg, 2),
        }

    def _by_holiday(self, df: pd.DataFrame, store_filter: Optional[str]) -> Dict:
        df = df.copy()
        df['is_holiday'] = df['date'].apply(self._is_holiday)

        stores = df['store_name'].unique() if not store_filter else [store_filter]
        total_tables_by_store = {}
        for store in stores:
            total_tables_by_store[store] = self.table_module.get_total_table_count(store)
        total_tables_all = sum(total_tables_by_store.values())

        results = []
        for is_holiday in [True, False]:
            h_df = df[df['is_holiday'] == is_holiday]
            if h_df.empty:
                continue

            days_count = h_df['date'].nunique()
            if days_count == 0:
                continue

            total_turns = len(h_df)
            avg_daily_turns = total_turns / days_count

            if total_tables_all == 0:
                continue

            turnover_rate = (avg_daily_turns / total_tables_all) * 100

            results.append({
                'type': '节假日' if is_holiday else '工作日',
                'is_holiday': is_holiday,
                'total_turns': total_turns,
                'avg_daily_turns': round(avg_daily_turns, 2),
                'turnover_rate': round(turnover_rate, 2),
                'days_count': days_count,
            })

        overall_avg = sum(r['turnover_rate'] for r in results) / len(results) if results else 0

        return {
            'items': results,
            'overall_avg': round(overall_avg, 2),
        }

    def _by_table_type(self, df: pd.DataFrame, store_filter: Optional[str]) -> Dict:
        stores = df['store_name'].unique() if not store_filter else [store_filter]
        table_count_by_type = self.table_module.get_table_count_by_type(
            store_filter
        ) if store_filter else self.table_module.get_table_count_by_type()

        results = []
        for table_type in table_count_by_type.keys():
            tt_df = df[df['table_type'] == table_type]
            if tt_df.empty:
                continue

            date_list = sorted(tt_df['date'].unique())
            total_tables = table_count_by_type.get(table_type, 0)
            days_count = len(date_list)

            if total_tables == 0 or days_count == 0:
                continue

            total_turns = len(tt_df)
            avg_daily_turns = total_turns / days_count
            turnover_rate = (avg_daily_turns / total_tables) * 100

            results.append({
                'table_type': table_type,
                'total_tables': total_tables,
                'total_turns': total_turns,
                'avg_daily_turns': round(avg_daily_turns, 2),
                'turnover_rate': round(turnover_rate, 2),
                'days_count': days_count,
            })

        results.sort(key=lambda x: x['turnover_rate'], reverse=True)

        overall_avg = sum(r['turnover_rate'] for r in results) / len(results) if results else 0

        return {
            'items': results,
            'overall_avg': round(overall_avg, 2),
        }

    def get_overall_turnover_rate(self, store_name: Optional[str] = None) -> float:
        df = self.df[self.df['status'] == 'completed']
        if store_name:
            df = df[df['store_name'] == store_name]

        if df.empty:
            return 0.0

        total_tables = self.table_module.get_total_table_count(store_name)
        if total_tables == 0:
            return 0.0

        date_count = df['date'].nunique()
        if date_count == 0:
            return 0.0

        total_turns = len(df)
        avg_daily_turns = total_turns / date_count
        return round((avg_daily_turns / total_tables) * 100, 2)

    def get_store_heatmap_data(self) -> pd.DataFrame:
        df = self.df[self.df['status'] == 'completed'].copy()
        if df.empty:
            return pd.DataFrame()

        stores = sorted(df['store_name'].unique())
        date_list = sorted(df['date'].unique())

        heatmap_data = []
        for store in stores:
            store_total = self.table_module.get_total_table_count(store)
            if store_total == 0:
                continue

            row = {'store_name': store}
            for date in date_list:
                day_df = df[(df['store_name'] == store) & (df['date'] == date)]
                turns = len(day_df)
                rate = (turns / store_total) * 100
                row[str(date)] = round(rate, 2)
            heatmap_data.append(row)

        return pd.DataFrame(heatmap_data)

    def generate_suggestions(self) -> List[str]:
        suggestions = []

        store_data = self.calculate_turnover_rate('store')
        if store_data['items']:
            avg = store_data['overall_avg']
            low_stores = [s for s in store_data['items'] if s['turnover_rate'] < avg * 0.8]
            for s in low_stores[:5]:
                suggestions.append(
                    f"{s['store_name']}翻台率仅{s['turnover_rate']}%，低于均值{avg}%的80%，建议派人巡店排查服务和菜品问题"
                )

        weekday_data = self.calculate_turnover_rate('weekday')
        if weekday_data['items']:
            wd_avg = weekday_data['overall_avg']
            low_days = [w for w in weekday_data['items'] if w['turnover_rate'] < wd_avg * 0.8]
            for w in low_days:
                suggestions.append(
                    f"{w['weekday']}翻台率仅{w['turnover_rate']}%，低于周均值{wd_avg}%，建议推出工作日特惠活动"
                )

        table_type_data = self.calculate_turnover_rate('table_type')
        if table_type_data['items']:
            tt_avg = table_type_data['overall_avg']
            low_types = [t for t in table_type_data['items']
                         if t['turnover_rate'] < tt_avg * 0.8 and t['table_type'] != '包间']
            for t in low_types:
                suggestions.append(
                    f"{t['table_type']}翻台率仅{t['turnover_rate']}%，建议优化该桌型点单流程提升翻台"
                )

        return suggestions
