import os
from dotenv import load_dotenv

load_dotenv()

PORT = int(os.getenv('PORT', 5000))
HOST = os.getenv('HOST', '0.0.0.0')

TIME_WINDOW_MINUTES = 5

SEGMENTS = {
    '早市': {'start': 7, 'end': 10},
    '午市': {'start': 11, 'end': 14},
    '晚市': {'start': 17, 'end': 21},
    '夜宵': {'start': 21, 'end': 24},
}

TABLE_TYPES = ['2人桌', '4人桌', '6人桌', '包间']

HOLIDAYS_2025 = [
    '2025-01-01', '2025-01-28', '2025-01-29', '2025-01-30', '2025-01-31',
    '2025-02-01', '2025-02-02', '2025-02-03', '2025-02-04', '2025-04-04',
    '2025-04-05', '2025-04-06', '2025-05-01', '2025-05-02', '2025-05-03',
    '2025-05-04', '2025-05-05', '2025-06-01', '2025-06-02', '2025-09-06',
    '2025-09-07', '2025-09-08', '2025-10-01', '2025-10-02', '2025-10-03',
    '2025-10-04', '2025-10-05', '2025-10-06', '2025-10-07',
]

LONG_MEAL_THRESHOLD_MINUTES = 120
EMPTY_TABLE_RATIO_THRESHOLD = 0.6
ALERT_BELOW_AVG_RATIO = 0.8
ALERT_CONSECUTIVE_DAYS = 7
QUEUE_THRESHOLD_TABLES = 5
