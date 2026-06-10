from datetime import datetime, timedelta
import random
from typing import Dict, List

from .table import STORE_NAMES, TABLE_TYPE_CONFIG


def generate_turn_data(start_date: str, days: int = 30) -> List[Dict]:
    turns = []
    start_dt = datetime.strptime(start_date, '%Y-%m-%d')
    turn_id = 1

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
                        meal_duration = 45
                    elif table_type == '4人桌':
                        table_id = 8 + t_idx + 1
                        meal_duration = 60
                    elif table_type == '6人桌':
                        table_id = 20 + t_idx + 1
                        meal_duration = 90
                    else:
                        table_id = 26 + t_idx + 1
                        meal_duration = 120

                    if table_type == '2人桌':
                        turns_per_day = int(random.randint(3, 6) * store_factor * weekend_factor)
                    elif table_type == '4人桌':
                        turns_per_day = int(random.randint(2, 5) * store_factor * weekend_factor)
                    elif table_type == '6人桌':
                        turns_per_day = int(random.randint(1, 3) * store_factor * weekend_factor)
                    else:
                        turns_per_day = int(random.randint(0, 2) * store_factor * weekend_factor)

                    base_hours = [12, 13, 18, 19, 20]
                    if table_type in ['2人桌', '4人桌']:
                        base_hours = [12, 13, 18, 19, 20, 22]

                    for turn in range(min(turns_per_day, len(base_hours))):
                        hour = base_hours[turn % len(base_hours)] + random.randint(-1, 1)
                        hour = max(7, min(22, hour))
                        minute = random.randint(0, 59)

                        open_time = current_date.replace(
                            hour=hour, minute=minute, second=0
                        )
                        duration = meal_duration + random.randint(-15, 30)
                        checkout_time = open_time + timedelta(minutes=duration)

                        turns.append({
                            'turn_id': f'TR{turn_id:08d}',
                            'store_name': store,
                            'table_id': f'T{table_id:03d}',
                            'open_time': open_time,
                            'checkout_time': checkout_time,
                            'status': 'completed',
                        })
                        turn_id += 1

    return turns


class TurnModule:
    def __init__(self, start_date: str = '2025-06-01', days: int = 30):
        self._turns = generate_turn_data(start_date, days)

    def get_all_turns(self) -> List[Dict]:
        return self._turns

    def get_store_turns(self, store_name: str) -> List[Dict]:
        return [t for t in self._turns if t['store_name'] == store_name]

    def add_turn(self, turn: Dict):
        self._turns.append(turn)

    def add_turns_batch(self, turns: List[Dict]):
        self._turns.extend(turns)
