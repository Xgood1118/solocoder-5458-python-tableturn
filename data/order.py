from datetime import datetime, timedelta
import random
from typing import Dict, List

from .table import STORE_NAMES, TABLE_TYPE_CONFIG


def generate_order_data(start_date: str, days: int = 30) -> List[Dict]:
    orders = []
    start_dt = datetime.strptime(start_date, '%Y-%m-%d')
    order_id = 1

    for day in range(days):
        current_date = start_dt + timedelta(days=day)
        weekday = current_date.weekday()

        for store_idx, store in enumerate(STORE_NAMES):
            store_factor = 0.7 + (store_idx % 10) * 0.05
            weekend_factor = 1.4 if weekday >= 5 else 1.0

            for table_type, config in TABLE_TYPE_CONFIG.items():
                table_count = config['count_per_store']

                for t_idx in range(table_count):
                    table_id = t_idx + 1
                    if table_type == '2人桌':
                        table_id = t_idx + 1
                    elif table_type == '4人桌':
                        table_id = 8 + t_idx + 1
                    elif table_type == '6人桌':
                        table_id = 20 + t_idx + 1
                    else:
                        table_id = 26 + t_idx + 1

                    if table_type == '2人桌':
                        turns_per_day = int(random.randint(3, 6) * store_factor * weekend_factor)
                        avg_spend = random.randint(80, 150)
                        avg_people = 2
                    elif table_type == '4人桌':
                        turns_per_day = int(random.randint(2, 5) * store_factor * weekend_factor)
                        avg_spend = random.randint(200, 400)
                        avg_people = 4
                    elif table_type == '6人桌':
                        turns_per_day = int(random.randint(1, 3) * store_factor * weekend_factor)
                        avg_spend = random.randint(400, 800)
                        avg_people = 6
                    else:
                        turns_per_day = int(random.randint(0, 2) * store_factor * weekend_factor)
                        avg_spend = random.randint(1000, 2500)
                        avg_people = 10

                    base_hours = [12, 13, 18, 19, 20]
                    if table_type in ['2人桌', '4人桌']:
                        base_hours = [12, 13, 18, 19, 20, 22]

                    for turn in range(min(turns_per_day, len(base_hours))):
                        hour = base_hours[turn % len(base_hours)] + random.randint(-1, 1)
                        hour = max(7, min(23, hour))
                        minute = random.randint(0, 59)
                        second = random.randint(0, 59)

                        checkout_time = current_date.replace(
                            hour=hour, minute=minute, second=second
                        )

                        spend = int(avg_spend * random.uniform(0.7, 1.3))
                        people = max(1, int(avg_people * random.uniform(0.6, 1.2)))

                        orders.append({
                            'order_id': f'O{order_id:08d}',
                            'store_name': store,
                            'table_id': f'T{table_id:03d}',
                            'checkout_time_str': checkout_time.strftime('%Y-%m-%d %H:%M:%S'),
                            'total_amount': spend,
                            'people_count': people,
                            'is_paid': True,
                        })
                        order_id += 1

    for i in range(50):
        store = random.choice(STORE_NAMES)
        table_id = f'T{random.randint(1, 30):03d}'
        random_date = start_dt + timedelta(days=random.randint(0, days - 1))
        checkout_time = random_date.replace(
            hour=random.randint(7, 23),
            minute=random.randint(0, 59),
            second=random.randint(0, 59),
        )
        orders.append({
            'order_id': f'O_INVALID_{i:04d}',
            'store_name': store,
            'table_id': table_id,
            'checkout_time_str': checkout_time.strftime('%Y-%m-%d %H:%M:%S'),
            'total_amount': random.randint(50, 500),
            'people_count': random.randint(1, 8),
            'is_paid': True,
        })

    return orders


class OrderModule:
    def __init__(self, start_date: str = '2025-06-01', days: int = 30):
        self._orders = generate_order_data(start_date, days)

    def get_all_orders(self) -> List[Dict]:
        return self._orders

    def get_store_orders(self, store_name: str) -> List[Dict]:
        return [o for o in self._orders if o['store_name'] == store_name]

    def add_order(self, order: Dict):
        self._orders.append(order)

    def add_orders_batch(self, orders: List[Dict]):
        self._orders.extend(orders)
