import pandas as pd
from typing import Dict, List, Optional

from config import LONG_MEAL_THRESHOLD_MINUTES, EMPTY_TABLE_RATIO_THRESHOLD
from data.segment import get_all_segments


class MealDurationAnalyzer:
    def __init__(self, merged_df: pd.DataFrame):
        self.df = merged_df[merged_df['status'] == 'completed'].copy()

    def get_avg_duration(self, store_name: Optional[str] = None) -> Dict:
        df = self.df
        if store_name:
            df = df[df['store_name'] == store_name]

        if df.empty:
            return {'avg_minutes': 0, 'count': 0}

        avg = df['meal_duration_min'].mean()
        return {
            'avg_minutes': round(avg, 1),
            'count': len(df),
        }

    def get_duration_by_segment(self, store_name: Optional[str] = None) -> Dict:
        df = self.df
        if store_name:
            df = df[df['store_name'] == store_name]

        if df.empty:
            return {'items': [], 'overall_avg': 0}

        segments = get_all_segments()
        results = []

        for seg_name in segments.keys():
            seg_df = df[df['segment'] == seg_name]
            if seg_df.empty:
                continue

            avg = seg_df['meal_duration_min'].mean()
            long_count = len(seg_df[seg_df['meal_duration_min'] > LONG_MEAL_THRESHOLD_MINUTES])

            results.append({
                'segment': seg_name,
                'avg_minutes': round(avg, 1),
                'count': len(seg_df),
                'long_meal_count': long_count,
                'long_meal_ratio': round(long_count / len(seg_df) * 100, 2),
            })

        overall_avg = df['meal_duration_min'].mean()

        return {
            'items': results,
            'overall_avg': round(overall_avg, 1),
        }

    def get_duration_by_store(self) -> Dict:
        if self.df.empty:
            return {'items': [], 'overall_avg': 0}

        results = []
        for store in self.df['store_name'].unique():
            store_df = self.df[self.df['store_name'] == store]
            if store_df.empty:
                continue

            avg = store_df['meal_duration_min'].mean()
            long_count = len(store_df[store_df['meal_duration_min'] > LONG_MEAL_THRESHOLD_MINUTES])

            results.append({
                'store_name': store,
                'avg_minutes': round(avg, 1),
                'count': len(store_df),
                'long_meal_count': long_count,
                'long_meal_ratio': round(long_count / len(store_df) * 100, 2),
            })

        results.sort(key=lambda x: x['avg_minutes'], reverse=True)
        overall_avg = self.df['meal_duration_min'].mean()

        return {
            'items': results,
            'overall_avg': round(overall_avg, 1),
        }

    def get_long_meal_tables(self, store_name: Optional[str] = None, top_n: int = 20) -> List[Dict]:
        df = self.df[self.df['meal_duration_min'] > LONG_MEAL_THRESHOLD_MINUTES].copy()
        if store_name:
            df = df[df['store_name'] == store_name]

        if df.empty:
            return []

        df = df.sort_values('meal_duration_min', ascending=False)
        result = df.head(top_n)[[
            'store_name', 'table_id', 'table_type', 'segment',
            'open_time', 'checkout_time', 'meal_duration_min',
            'total_amount', 'people_count',
        ]].to_dict('records')

        for item in result:
            if 'open_time' in item and hasattr(item['open_time'], 'isoformat'):
                item['open_time'] = item['open_time'].isoformat()
            if 'checkout_time' in item and hasattr(item['checkout_time'], 'isoformat'):
                item['checkout_time'] = item['checkout_time'].isoformat()

        return result


class EmptyTableAnalyzer:
    def __init__(self, merged_df: pd.DataFrame, table_module):
        self.df = merged_df[merged_df['status'] == 'completed'].copy()
        self.table_module = table_module

    def get_empty_table_rate_by_segment(self, store_name: Optional[str] = None) -> Dict:
        df = self.df
        stores = df['store_name'].unique() if not store_name else [store_name]
        if not store_name:
            stores = df['store_name'].unique()
        else:
            stores = [store_name]

        segments = get_all_segments()
        total_tables = sum(
            self.table_module.get_total_table_count(s) for s in stores
        )

        if total_tables == 0:
            return {'items': [], 'low_demand_segments': []}

        date_list = df['date'].unique() if not df.empty else []
        days_count = len(date_list) if len(date_list) > 0 else 1

        results = []
        low_demand = []

        for seg_name in segments.keys():
            seg_df = df[df['segment'] == seg_name]
            if seg_df.empty:
                occupied_avg = 0
            else:
                daily_occupied = seg_df.groupby('date').size()
                occupied_avg = daily_occupied.mean() if not daily_occupied.empty else 0

            empty_count = max(0, total_tables - occupied_avg)
            empty_rate = (empty_count / total_tables) * 100

            item = {
                'segment': seg_name,
                'total_tables': total_tables,
                'avg_occupied_tables': round(occupied_avg, 1),
                'avg_empty_tables': round(empty_count, 1),
                'empty_rate': round(empty_rate, 2),
                'days_count': days_count,
            }
            results.append(item)

            if empty_rate > EMPTY_TABLE_RATIO_THRESHOLD * 100:
                low_demand.append(seg_name)

        return {
            'items': results,
            'low_demand_segments': low_demand,
            'threshold': EMPTY_TABLE_RATIO_THRESHOLD * 100,
        }

    def get_empty_table_rate_by_store(self) -> Dict:
        if self.df.empty:
            return {'items': [], 'low_demand_stores': []}

        stores = self.df['store_name'].unique()
        segments = get_all_segments()
        results = []
        low_demand = []

        for store in stores:
            store_df = self.df[self.df['store_name'] == store]
            total_tables = self.table_module.get_total_table_count(store)
            if total_tables == 0:
                continue

            date_list = store_df['date'].unique()
            days_count = len(date_list) if len(date_list) > 0 else 1

            daily_turns = store_df.groupby('date').size()
            avg_daily_turns = daily_turns.mean() if not daily_turns.empty else 0

            total_segment_hours = sum(
                s['end'] - s['start'] for s in segments.values()
            )
            avg_occupied = min(total_tables, avg_daily_turns / total_segment_hours * 4)

            empty_rate = max(0, (total_tables - avg_occupied) / total_tables * 100)

            item = {
                'store_name': store,
                'total_tables': total_tables,
                'avg_daily_turns': round(avg_daily_turns, 1),
                'empty_rate': round(empty_rate, 2),
                'days_count': days_count,
            }
            results.append(item)

            if empty_rate > EMPTY_TABLE_RATIO_THRESHOLD * 100:
                low_demand.append(store)

        results.sort(key=lambda x: x['empty_rate'], reverse=True)

        return {
            'items': results,
            'low_demand_stores': low_demand,
            'threshold': EMPTY_TABLE_RATIO_THRESHOLD * 100,
        }


class RevenueAnalyzer:
    def __init__(self, merged_df: pd.DataFrame):
        self.df = merged_df[merged_df['status'] == 'completed'].copy()
        for col in ['total_amount', 'people_count', 'min_spend', 'capacity']:
            if col in self.df.columns:
                self.df[col] = self.df[col].fillna(0)

    def get_avg_spend_per_table(self, store_name: Optional[str] = None) -> Dict:
        df = self.df
        if store_name:
            df = df[df['store_name'] == store_name]

        if df.empty:
            return {'avg_per_table': 0, 'count': 0}

        avg = df['total_amount'].mean()
        return {
            'avg_per_table': round(avg, 2),
            'count': len(df),
            'total_revenue': round(df['total_amount'].sum(), 2),
        }

    def get_avg_spend_per_person(self, store_name: Optional[str] = None) -> Dict:
        df = self.df[self.df['people_count'] > 0].copy()
        if store_name:
            df = df[df['store_name'] == store_name]

        if df.empty:
            return {'avg_per_person': 0, 'count': 0}

        df['per_person'] = df['total_amount'] / df['people_count']
        avg = df['per_person'].mean()

        return {
            'avg_per_person': round(avg, 2),
            'count': len(df),
        }

    def get_min_spend_achievement(self, store_name: Optional[str] = None) -> Dict:
        df = self.df[self.df['min_spend'] > 0].copy()
        if store_name:
            df = df[df['store_name'] == store_name]

        if df.empty:
            return {
                'achievement_rate': 0,
                'total_tables': 0,
                'achieved_count': 0,
                'not_achieved_count': 0,
            }

        df['achieved'] = df['total_amount'] >= df['min_spend']
        achieved_count = df['achieved'].sum()
        total = len(df)
        rate = (achieved_count / total) * 100 if total > 0 else 0

        return {
            'achievement_rate': round(rate, 2),
            'total_tables': total,
            'achieved_count': int(achieved_count),
            'not_achieved_count': int(total - achieved_count),
            'avg_min_spend': round(df[df['achieved']]['total_amount'].mean(), 2) if achieved_count > 0 else 0,
        }

    def get_revenue_by_segment(self, store_name: Optional[str] = None) -> Dict:
        df = self.df
        if store_name:
            df = df[df['store_name'] == store_name]

        if df.empty:
            return {'items': [], 'total_revenue': 0}

        segments = get_all_segments()
        results = []

        for seg_name in segments.keys():
            seg_df = df[df['segment'] == seg_name]
            if seg_df.empty:
                continue

            total_rev = seg_df['total_amount'].sum()
            avg_per_table = seg_df['total_amount'].mean()

            results.append({
                'segment': seg_name,
                'total_revenue': round(total_rev, 2),
                'table_count': len(seg_df),
                'avg_per_table': round(avg_per_table, 2),
            })

        total_rev = df['total_amount'].sum()

        return {
            'items': results,
            'total_revenue': round(total_rev, 2),
        }

    def get_revenue_by_table_type(self, store_name: Optional[str] = None) -> Dict:
        df = self.df
        if store_name:
            df = df[df['store_name'] == store_name]

        if df.empty:
            return {'items': [], 'total_revenue': 0}

        results = []
        for tt in df['table_type'].unique():
            tt_df = df[df['table_type'] == tt]
            if tt_df.empty:
                continue

            total_rev = tt_df['total_amount'].sum()
            avg_per_table = tt_df['total_amount'].mean()

            results.append({
                'table_type': tt,
                'total_revenue': round(total_rev, 2),
                'table_count': len(tt_df),
                'avg_per_table': round(avg_per_table, 2),
            })

        results.sort(key=lambda x: x['total_revenue'], reverse=True)
        total_rev = df['total_amount'].sum()

        return {
            'items': results,
            'total_revenue': round(total_rev, 2),
        }
