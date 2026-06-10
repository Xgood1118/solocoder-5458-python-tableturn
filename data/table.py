import random
from typing import Dict, List


STORE_NAMES = [
    '朝阳店', '海淀店', '西城店', '东城店', '丰台店',
    '石景山店', '通州店', '昌平店', '大兴店', '顺义店',
    '房山店', '门头沟店', '平谷店', '怀柔店', '密云店',
    '延庆店', '亦庄店', '望京店', '国贸店', '中关村店',
    '五道口店', '西单店', '王府井店', '三里屯店', '后海店',
    '南锣鼓巷店', '798店', '奥体店', '颐和园店', '欢乐谷店',
]

TABLE_TYPE_CONFIG = {
    '2人桌': {'capacity': 2, 'min_spend': 0, 'count_per_store': 8},
    '4人桌': {'capacity': 4, 'min_spend': 0, 'count_per_store': 12},
    '6人桌': {'capacity': 6, 'min_spend': 200, 'count_per_store': 6},
    '包间': {'capacity': 10, 'min_spend': 800, 'count_per_store': 3},
}


def generate_table_data() -> Dict[str, List[Dict]]:
    all_tables = {}
    for store in STORE_NAMES:
        tables = []
        table_id = 1
        for table_type, config in TABLE_TYPE_CONFIG.items():
            for _ in range(config['count_per_store']):
                tables.append({
                    'table_id': f'T{table_id:03d}',
                    'store_name': store,
                    'table_type': table_type,
                    'capacity': config['capacity'],
                    'min_spend': config['min_spend'],
                })
                table_id += 1
        all_tables[store] = tables
    return all_tables


class TableModule:
    def __init__(self):
        self._tables = generate_table_data()

    def get_all_tables(self) -> Dict[str, List[Dict]]:
        return self._tables

    def get_store_tables(self, store_name: str) -> List[Dict]:
        return self._tables.get(store_name, [])

    def get_table_info(self, store_name: str, table_id: str) -> Dict:
        for t in self._tables.get(store_name, []):
            if t['table_id'] == table_id:
                return t
        return {}

    def get_total_table_count(self, store_name: str = None) -> int:
        if store_name:
            return len(self._tables.get(store_name, []))
        return sum(len(tables) for tables in self._tables.values())

    def get_table_count_by_type(self, store_name: str = None) -> Dict[str, int]:
        result = {}
        stores = [store_name] if store_name else list(self._tables.keys())
        for s in stores:
            for t in self._tables.get(s, []):
                tt = t['table_type']
                result[tt] = result.get(tt, 0) + 1
        return result
