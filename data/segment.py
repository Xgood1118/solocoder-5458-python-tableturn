from datetime import datetime
from typing import Dict, Tuple

from config import SEGMENTS


def get_segment(hour: int) -> str:
    for segment_name, times in SEGMENTS.items():
        start, end = times['start'], times['end']
        if start <= hour < end:
            return segment_name
    return '其他'


def get_segment_from_time(dt: datetime) -> str:
    return get_segment(dt.hour)


def get_all_segments() -> Dict[str, Dict[str, int]]:
    return SEGMENTS.copy()


def is_in_segment(dt: datetime, segment_name: str) -> bool:
    if segment_name not in SEGMENTS:
        return False
    times = SEGMENTS[segment_name]
    return times['start'] <= dt.hour < times['end']


def get_segment_hours(segment_name: str) -> Tuple[int, int]:
    if segment_name not in SEGMENTS:
        return (0, 0)
    times = SEGMENTS[segment_name]
    return (times['start'], times['end'])
