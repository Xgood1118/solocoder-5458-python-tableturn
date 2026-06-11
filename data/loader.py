import pandas as pd
import random
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

from config import TIME_WINDOW_MINUTES
from .order import OrderModule
from .turn import TurnModule
from .table import TableModule
from .segment import get_segment_from_time


def _generate_orders_from_turns(turns: List[Dict], invalid_count: int = 100) -> List[Dict]:
    orders = []
    order_id = 1

    for turn in turns:
        time_offset = timedelta(
            minutes=random.randint(-2, 2),
            seconds=random.randint(-30, 30),
        )
        order_checkout = turn['checkout_time'] + time_offset

        table_type = turn.get('table_type', '4人桌')
        if table_type == '2人桌':
            spend = random.randint(60, 180)
            people = random.randint(1, 3)
        elif table_type == '4人桌':
            spend = random.randint(150, 450)
            people = random.randint(2, 5)
        elif table_type == '6人桌':
            spend = random.randint(350, 900)
            people = random.randint(4, 7)
        else:
            spend = random.randint(800, 3000)
            people = random.randint(6, 12)

        orders.append({
            'order_id': f'O{order_id:08d}',
            'store_name': turn['store_name'],
            'table_id': turn['table_id'],
            'checkout_time_str': order_checkout.strftime('%Y-%m-%d %H:%M:%S'),
            'total_amount': spend,
            'people_count': people,
            'is_paid': True,
        })
        order_id += 1

    for i in range(invalid_count):
        store = random.choice(list(set(t['store_name'] for t in turns)))
        table_id = f'T{random.randint(1, 30):03d}'
        base_date = random.choice(turns)['checkout_time']
        random_time = base_date + timedelta(
            hours=random.randint(-12, 12),
            minutes=random.randint(0, 59),
        )
        orders.append({
            'order_id': f'O_INVALID_{i:04d}',
            'store_name': store,
            'table_id': table_id,
            'checkout_time_str': random_time.strftime('%Y-%m-%d %H:%M:%S'),
            'total_amount': random.randint(50, 500),
            'people_count': random.randint(1, 8),
            'is_paid': True,
        })

    random.shuffle(orders)
    return orders


class DataLoader:
    def __init__(self, start_date: str = '2025-06-01', days: int = 30):
        self.turn_module = TurnModule(start_date, days)
        self.table_module = TableModule()
        self._table_info_map = self._build_table_info_map()

        turns = self.turn_module.get_all_turns()
        self._enrich_turns_with_table_info(turns)

        orders = _generate_orders_from_turns(turns, invalid_count=200)
        self.order_module = OrderModule.__new__(OrderModule)
        self.order_module._orders = orders

        self.merged_df = pd.DataFrame()
        self.invalid_orders: List[Dict] = []
        self._merge_data()

    def _build_table_info_map(self) -> Dict[Tuple, Dict]:
        table_info_map = {}
        for store, tables in self.table_module.get_all_tables().items():
            for t in tables:
                key = (store, t['table_id'])
                table_info_map[key] = t
        return table_info_map

    def _enrich_turns_with_table_info(self, turns: List[Dict]):
        for turn in turns:
            if 'store_name' not in turn or 'table_id' not in turn:
                turn.setdefault('table_type', '未知')
                turn.setdefault('capacity', 0)
                turn.setdefault('min_spend', 0)
                continue
            key = (turn['store_name'], turn['table_id'])
            tinfo = self._table_info_map.get(key, {})
            turn['table_type'] = tinfo.get('table_type', turn.get('table_type', '未知'))
            turn['capacity'] = tinfo.get('capacity', turn.get('capacity', 0))
            turn['min_spend'] = tinfo.get('min_spend', turn.get('min_spend', 0))

    def _fill_table_info_in_df(self, turns_df: pd.DataFrame) -> pd.DataFrame:
        table_type_map = {}
        capacity_map = {}
        min_spend_map = {}
        for key, tinfo in self._table_info_map.items():
            store, tid = key
            composite = f"{store}|{tid}"
            table_type_map[composite] = tinfo.get('table_type', '未知')
            capacity_map[composite] = tinfo.get('capacity', 0)
            min_spend_map[composite] = tinfo.get('min_spend', 0)

        composite_key = turns_df['store_name'] + '|' + turns_df['table_id']

        if 'table_type' not in turns_df.columns:
            turns_df['table_type'] = composite_key.map(table_type_map).fillna('未知')
        else:
            mask = turns_df['table_type'].isna()
            if mask.any():
                turns_df.loc[mask, 'table_type'] = composite_key[mask].map(table_type_map).fillna('未知')

        if 'capacity' not in turns_df.columns:
            turns_df['capacity'] = composite_key.map(capacity_map).fillna(0)
        else:
            mask = turns_df['capacity'].isna()
            if mask.any():
                turns_df.loc[mask, 'capacity'] = composite_key[mask].map(capacity_map).fillna(0)

        if 'min_spend' not in turns_df.columns:
            turns_df['min_spend'] = composite_key.map(min_spend_map).fillna(0)
        else:
            mask = turns_df['min_spend'].isna()
            if mask.any():
                turns_df.loc[mask, 'min_spend'] = composite_key[mask].map(min_spend_map).fillna(0)

        return turns_df

    def _merge_data(self):
        orders = self.order_module.get_all_orders()
        turns = self.turn_module.get_all_turns()
        tables = self.table_module.get_all_tables()

        orders_df = pd.DataFrame(orders)
        turns_df = pd.DataFrame(turns)

        if orders_df.empty or turns_df.empty:
            self.merged_df = pd.DataFrame()
            self.invalid_orders = []
            return

        required_order_cols = ['order_id', 'store_name', 'table_id', 'checkout_time_str',
                               'total_amount', 'people_count']
        for col in required_order_cols:
            if col not in orders_df.columns:
                if col == 'total_amount' or col == 'people_count':
                    orders_df[col] = 0
                else:
                    orders_df[col] = ''

        if 'checkout_time_str' not in orders_df.columns:
            if 'checkout_time' in orders_df.columns:
                orders_df['checkout_time_str'] = orders_df['checkout_time'].astype(str)
            else:
                orders_df['checkout_time_str'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        if 'checkout_time' in orders_df.columns and pd.api.types.is_datetime64_any_dtype(orders_df['checkout_time']):
            orders_df['checkout_time'] = pd.to_datetime(orders_df['checkout_time_str'])
        else:
            orders_df['checkout_time'] = pd.to_datetime(orders_df['checkout_time_str'])

        orders_df['date'] = orders_df['checkout_time'].dt.date

        if 'checkout_time' in turns_df.columns and pd.api.types.is_datetime64_any_dtype(turns_df['checkout_time']):
            pass
        else:
            turns_df['checkout_time'] = pd.to_datetime(turns_df['checkout_time'])
        if 'open_time' in turns_df.columns and not pd.api.types.is_datetime64_any_dtype(turns_df['open_time']):
            turns_df['open_time'] = pd.to_datetime(turns_df['open_time'])

        turns_df['date'] = turns_df['checkout_time'].dt.date
        turns_df['segment'] = turns_df['checkout_time'].apply(get_segment_from_time)
        turns_df['weekday'] = turns_df['checkout_time'].dt.weekday
        turns_df['weekday_name'] = turns_df['checkout_time'].dt.day_name()
        turns_df['is_weekend'] = turns_df['checkout_time'].dt.weekday >= 5
        turns_df['meal_duration_min'] = (
            (turns_df['checkout_time'] - turns_df['open_time']).dt.total_seconds() / 60
        )

        turns_df = self._fill_table_info_in_df(turns_df)

        all_merged = []
        invalid_list = []
        time_window = timedelta(minutes=TIME_WINDOW_MINUTES)

        turns_df = turns_df.sort_values(['store_name', 'table_id', 'date', 'checkout_time'])
        orders_df = orders_df.sort_values(['store_name', 'table_id', 'date', 'checkout_time'])

        turn_groups = turns_df.groupby(['store_name', 'table_id', 'date'])
        order_groups = orders_df.groupby(['store_name', 'table_id', 'date'])

        turn_group_dict = {name: group for name, group in turn_groups}

        for group_key, order_group in order_groups:
            if group_key not in turn_group_dict:
                for _, order in order_group.iterrows():
                    invalid_list.append(order.to_dict())
                continue

            turn_group = turn_group_dict[group_key].copy()
            turn_group = turn_group.sort_values('checkout_time')
            order_group = order_group.sort_values('checkout_time')

            used_turn_indices = set()
            turn_list = list(turn_group.iterrows())

            for _, order in order_group.iterrows():
                order_time = order['checkout_time']
                best_idx = None
                best_diff = None

                for idx, (turn_idx, turn) in enumerate(turn_list):
                    if idx in used_turn_indices:
                        continue
                    diff = abs((turn['checkout_time'] - order_time).total_seconds())
                    if diff <= time_window.total_seconds():
                        if best_diff is None or diff < best_diff:
                            best_diff = diff
                            best_idx = idx

                if best_idx is not None:
                    turn_idx, turn = turn_list[best_idx]
                    used_turn_indices.add(best_idx)
                    merged = turn.to_dict()
                    merged['order_id'] = order['order_id']
                    merged['total_amount'] = order['total_amount']
                    merged['people_count'] = order['people_count']
                    merged['checkout_time_order'] = order['checkout_time']
                    merged['time_diff_min'] = best_diff / 60
                    all_merged.append(merged)
                else:
                    invalid_list.append(order.to_dict())

        self.merged_df = pd.DataFrame(all_merged)
        self.invalid_orders = invalid_list

    def add_order(self, order: Dict):
        self.order_module.add_order(order)
        self._merge_data()

    def add_orders_batch(self, orders: List[Dict]):
        self.order_module.add_orders_batch(orders)
        self._merge_data()

    def add_turn(self, turn: Dict):
        self._enrich_turns_with_table_info([turn])
        self.order_module.add_order(self._create_order_for_turn(turn))
        self.turn_module.add_turn(turn)
        self._merge_data()

    def add_turns_batch(self, turns: List[Dict]):
        self._enrich_turns_with_table_info(turns)
        for turn in turns:
            self.order_module.add_order(self._create_order_for_turn(turn))
        self.turn_module.add_turns_batch(turns)
        self._merge_data()

    def _create_order_for_turn(self, turn: Dict) -> Dict:
        time_offset = timedelta(minutes=random.randint(-2, 2))
        checkout = turn.get('checkout_time')
        if checkout is None:
            checkout = datetime.now()
        order_checkout = checkout + time_offset
        table_type = turn.get('table_type', '4人桌')
        if table_type == '2人桌':
            spend = random.randint(60, 180)
            people = random.randint(1, 3)
        elif table_type == '4人桌':
            spend = random.randint(150, 450)
            people = random.randint(2, 5)
        elif table_type == '6人桌':
            spend = random.randint(350, 900)
            people = random.randint(4, 7)
        else:
            spend = random.randint(800, 3000)
            people = random.randint(6, 12)
        return {
            'order_id': f'O_WHOOK_{datetime.now().strftime("%Y%m%d%H%M%S")}_{random.randint(1000,9999)}',
            'store_name': turn.get('store_name', ''),
            'table_id': turn.get('table_id', ''),
            'checkout_time_str': order_checkout.strftime('%Y-%m-%d %H:%M:%S'),
            'total_amount': spend,
            'people_count': people,
            'is_paid': True,
        }

    def get_merged_data(self) -> pd.DataFrame:
        return self.merged_df.copy()

    def get_invalid_orders(self) -> List[Dict]:
        return self.invalid_orders
