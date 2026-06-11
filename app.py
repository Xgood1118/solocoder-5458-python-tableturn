import sys
import os
import io
import json
import numpy as np
import pandas as pd
from datetime import datetime, date
from typing import Dict, List

from flask import Flask, jsonify, request, send_file
from flask.json.provider import DefaultJSONProvider

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import PORT, HOST
from data.loader import DataLoader
from analysis.compare import CompareEngine
from analysis.metrics import MealDurationAnalyzer, EmptyTableAnalyzer, RevenueAnalyzer
from analysis.alerts import AlertSystem, QueueAnalyzer
from report.generator import ReportGenerator


class CustomJSONProvider(DefaultJSONProvider):
    def dumps(self, obj, **kwargs):
        kwargs.setdefault('default', self._convert)
        return json.dumps(obj, **kwargs)

    @staticmethod
    def _convert(obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, (np.ndarray,)):
            return obj.tolist()
        if isinstance(obj, (pd.Timestamp,)):
            return obj.isoformat()
        if isinstance(obj, (datetime,)):
            return obj.isoformat()
        if isinstance(obj, (date,)):
            return obj.isoformat()
        raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


app = Flask(__name__)
app.json = CustomJSONProvider(app)

data_loader = DataLoader(start_date='2025-06-01', days=30)


def _refresh_analyzers():
    global compare_engine, meal_duration_analyzer, empty_table_analyzer
    global revenue_analyzer, alert_system, queue_analyzer, report_generator

    df = data_loader.get_merged_data()
    table_mod = data_loader.table_module

    compare_engine = CompareEngine(df, table_mod)
    meal_duration_analyzer = MealDurationAnalyzer(df)
    empty_table_analyzer = EmptyTableAnalyzer(df, table_mod)
    revenue_analyzer = RevenueAnalyzer(df)
    alert_system = AlertSystem(df, table_mod)
    queue_analyzer = QueueAnalyzer(df, table_mod)
    report_generator = ReportGenerator(
        compare_engine,
        meal_duration_analyzer,
        empty_table_analyzer,
        revenue_analyzer,
        alert_system,
        queue_analyzer,
    )


_refresh_analyzers()


@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat(),
        'data_count': len(data_loader.get_merged_data()),
        'invalid_orders_count': len(data_loader.get_invalid_orders()),
    })


@app.route('/api/turnover/store', methods=['GET'])
def get_turnover_by_store():
    store = request.args.get('store')
    result = compare_engine.calculate_turnover_rate('store', store_filter=store)
    return jsonify(result)


@app.route('/api/turnover/segment', methods=['GET'])
def get_turnover_by_segment():
    store = request.args.get('store')
    result = compare_engine.calculate_turnover_rate('segment', store_filter=store)
    return jsonify(result)


@app.route('/api/turnover/weekday', methods=['GET'])
def get_turnover_by_weekday():
    store = request.args.get('store')
    result = compare_engine.calculate_turnover_rate('weekday', store_filter=store)
    return jsonify(result)


@app.route('/api/turnover/holiday', methods=['GET'])
def get_turnover_by_holiday():
    store = request.args.get('store')
    result = compare_engine.calculate_turnover_rate('holiday', store_filter=store)
    return jsonify(result)


@app.route('/api/turnover/table-type', methods=['GET'])
def get_turnover_by_table_type():
    store = request.args.get('store')
    result = compare_engine.calculate_turnover_rate('table_type', store_filter=store)
    return jsonify(result)


@app.route('/api/turnover/overview', methods=['GET'])
def get_turnover_overview():
    store = request.args.get('store')
    rate = compare_engine.get_overall_turnover_rate(store)
    return jsonify({
        'store': store if store else '全部门店',
        'overall_turnover_rate': rate,
    })


@app.route('/api/duration/avg', methods=['GET'])
def get_avg_duration():
    store = request.args.get('store')
    result = meal_duration_analyzer.get_avg_duration(store)
    return jsonify(result)


@app.route('/api/duration/by-segment', methods=['GET'])
def get_duration_by_segment():
    store = request.args.get('store')
    result = meal_duration_analyzer.get_duration_by_segment(store)
    return jsonify(result)


@app.route('/api/duration/by-store', methods=['GET'])
def get_duration_by_store():
    result = meal_duration_analyzer.get_duration_by_store()
    return jsonify(result)


@app.route('/api/duration/long-meals', methods=['GET'])
def get_long_meals():
    store = request.args.get('store')
    top = int(request.args.get('top', 20))
    result = meal_duration_analyzer.get_long_meal_tables(store, top)
    return jsonify({'items': result, 'count': len(result)})


@app.route('/api/empty-table/by-segment', methods=['GET'])
def get_empty_table_by_segment():
    store = request.args.get('store')
    result = empty_table_analyzer.get_empty_table_rate_by_segment(store)
    return jsonify(result)


@app.route('/api/empty-table/by-store', methods=['GET'])
def get_empty_table_by_store():
    result = empty_table_analyzer.get_empty_table_rate_by_store()
    return jsonify(result)


@app.route('/api/revenue/per-table', methods=['GET'])
def get_revenue_per_table():
    store = request.args.get('store')
    result = revenue_analyzer.get_avg_spend_per_table(store)
    return jsonify(result)


@app.route('/api/revenue/per-person', methods=['GET'])
def get_revenue_per_person():
    store = request.args.get('store')
    result = revenue_analyzer.get_avg_spend_per_person(store)
    return jsonify(result)


@app.route('/api/revenue/min-spend', methods=['GET'])
def get_min_spend_achievement():
    store = request.args.get('store')
    result = revenue_analyzer.get_min_spend_achievement(store)
    return jsonify(result)


@app.route('/api/revenue/by-segment', methods=['GET'])
def get_revenue_by_segment():
    store = request.args.get('store')
    result = revenue_analyzer.get_revenue_by_segment(store)
    return jsonify(result)


@app.route('/api/revenue/by-table-type', methods=['GET'])
def get_revenue_by_table_type():
    store = request.args.get('store')
    result = revenue_analyzer.get_revenue_by_table_type(store)
    return jsonify(result)


@app.route('/api/queue/correlation', methods=['GET'])
def get_queue_correlation():
    result = queue_analyzer.get_queue_turnover_correlation()
    return jsonify(result)


@app.route('/api/queue/by-store', methods=['GET'])
def get_queue_by_store():
    result = queue_analyzer.get_queue_by_store()
    return jsonify(result)


@app.route('/api/alerts', methods=['GET'])
def get_alerts():
    severity = request.args.get('severity')
    store = request.args.get('store')

    if store:
        alerts = alert_system.get_store_alerts(store)
    elif severity == 'high':
        alerts = alert_system.get_high_severity_alerts()
    else:
        alerts = alert_system.get_all_alerts()

    return jsonify({
        'count': len(alerts),
        'alerts': alerts,
    })


@app.route('/api/suggestions', methods=['GET'])
def get_suggestions():
    suggestions = compare_engine.generate_suggestions()
    return jsonify({
        'count': len(suggestions),
        'suggestions': suggestions,
    })


@app.route('/api/heatmap', methods=['GET'])
def get_heatmap():
    df = compare_engine.get_store_heatmap_data()
    if df.empty:
        return jsonify({'data': [], 'stores': [], 'dates': []})

    stores = df['store_name'].tolist()
    date_cols = [c for c in df.columns if c != 'store_name']
    data = df[date_cols].values.tolist()

    return jsonify({
        'stores': stores,
        'dates': date_cols,
        'data': data,
    })


@app.route('/api/invalid-orders', methods=['GET'])
def get_invalid_orders():
    invalid = data_loader.get_invalid_orders()
    return jsonify({
        'count': len(invalid),
        'orders': invalid[:100],
    })


@app.route('/api/report/week', methods=['GET'])
def get_week_report():
    try:
        pdf_bytes = report_generator.generate_report('week')
        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'turnover_weekly_report_{datetime.now().strftime("%Y%m%d")}.pdf',
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/report/month', methods=['GET'])
def get_month_report():
    try:
        pdf_bytes = report_generator.generate_report('month')
        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'turnover_monthly_report_{datetime.now().strftime("%Y%m%d")}.pdf',
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def _normalize_order_fields(o: Dict) -> Dict:
    o = o.copy()
    if 'close_time_str' in o and 'checkout_time_str' not in o:
        o['checkout_time_str'] = o.pop('close_time_str')
    if 'checkout_str' in o and 'checkout_time_str' not in o:
        o['checkout_time_str'] = o.pop('checkout_str')
    if 'pay_time_str' in o and 'checkout_time_str' not in o:
        o['checkout_time_str'] = o.pop('pay_time_str')
    if 'checkout_time' in o and 'checkout_time_str' not in o:
        ct = o['checkout_time']
        if isinstance(ct, str):
            o['checkout_time_str'] = ct
        elif isinstance(ct, datetime):
            o['checkout_time_str'] = ct.strftime('%Y-%m-%d %H:%M:%S')
    if 'checkout_time_str' not in o:
        o['checkout_time_str'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if 'is_paid' not in o:
        o['is_paid'] = True
    if 'total_amount' not in o:
        o['total_amount'] = 0
    if 'people_count' not in o:
        o['people_count'] = 0
    return o


def _validate_order_fields(o: Dict):
    missing = []
    if not o.get('order_id'):
        missing.append('order_id')
    if not o.get('store_name'):
        missing.append('store_name')
    if not o.get('table_id'):
        missing.append('table_id')
    if not o.get('checkout_time_str'):
        missing.append('checkout_time_str (or close_time_str)')
    if missing:
        return f'Missing required fields: {", ".join(missing)}'
    return None


@app.route('/api/webhook/order', methods=['POST'])
def webhook_order():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        normalized_orders = []
        if 'orders' in data and isinstance(data['orders'], list):
            for idx, o in enumerate(data['orders']):
                no = _normalize_order_fields(o)
                err = _validate_order_fields(no)
                if err:
                    return jsonify({'error': f'orders[{idx}]: {err}'}), 400
                normalized_orders.append(no)
            data_loader.add_orders_batch(normalized_orders)
            count = len(normalized_orders)
        elif 'order_id' in data or (isinstance(data, dict) and 'table_id' in data):
            no = _normalize_order_fields(data)
            err = _validate_order_fields(no)
            if err:
                return jsonify({'error': err}), 400
            data_loader.add_order(no)
            count = 1
        else:
            return jsonify({'error': 'Invalid order format. Need order_id or orders[]'}), 400

        _refresh_analyzers()

        return jsonify({
            'status': 'success',
            'message': f'Added {count} order(s)',
            'total_orders': len(data_loader.order_module.get_all_orders()),
            'merged_count': len(data_loader.get_merged_data()),
            'invalid_count': len(data_loader.get_invalid_orders()),
        })
    except KeyError as e:
        return jsonify({'error': f'Missing required field: {e}'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def _normalize_turn_fields(t: Dict) -> Dict:
    t = t.copy()
    if 'close_time' in t and 'checkout_time' not in t:
        t['checkout_time'] = t.pop('close_time')
    if 'open_time' in t and isinstance(t['open_time'], str):
        try:
            t['open_time'] = datetime.fromisoformat(t['open_time'])
        except (ValueError, TypeError):
            pass
    if 'checkout_time' in t and isinstance(t['checkout_time'], str):
        try:
            t['checkout_time'] = datetime.fromisoformat(t['checkout_time'])
        except (ValueError, TypeError):
            pass
    if 'status' not in t:
        t['status'] = 'completed'
    return t


def _validate_turn_fields(t: Dict):
    missing = []
    if not t.get('turn_id'):
        missing.append('turn_id')
    if not t.get('store_name'):
        missing.append('store_name')
    if not t.get('table_id'):
        missing.append('table_id')
    if 'open_time' not in t:
        missing.append('open_time')
    if 'checkout_time' not in t:
        missing.append('checkout_time (or close_time)')
    if missing:
        return f'Missing required fields: {", ".join(missing)}'
    return None


@app.route('/api/webhook/turn', methods=['POST'])
def webhook_turn():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        normalized_turns = []
        if 'turns' in data and isinstance(data['turns'], list):
            for idx, t in enumerate(data['turns']):
                nt = _normalize_turn_fields(t)
                err = _validate_turn_fields(nt)
                if err:
                    return jsonify({'error': f'turns[{idx}]: {err}'}), 400
                normalized_turns.append(nt)
            data_loader.add_turns_batch(normalized_turns)
            count = len(normalized_turns)
        elif 'turn_id' in data or (isinstance(data, dict) and 'table_id' in data):
            nt = _normalize_turn_fields(data)
            err = _validate_turn_fields(nt)
            if err:
                return jsonify({'error': err}), 400
            data_loader.add_turn(nt)
            count = 1
        else:
            return jsonify({'error': 'Invalid turn format. Need turn_id or turns[]'}), 400

        _refresh_analyzers()

        return jsonify({
            'status': 'success',
            'message': f'Added {count} turn(s)',
            'total_turns': len(data_loader.turn_module.get_all_turns()),
            'merged_count': len(data_loader.get_merged_data()),
        })
    except KeyError as e:
        return jsonify({'error': f'Missing required field: {e}'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/dashboard-summary', methods=['GET'])
def dashboard_summary():
    store = request.args.get('store')

    overall_rate = compare_engine.get_overall_turnover_rate(store)
    avg_duration = meal_duration_analyzer.get_avg_duration(store)
    avg_spend = revenue_analyzer.get_avg_spend_per_table(store)
    avg_per_person = revenue_analyzer.get_avg_spend_per_person(store)
    min_spend = revenue_analyzer.get_min_spend_achievement(store)

    alerts = alert_system.get_store_alerts(store) if store else alert_system.get_all_alerts()
    high_alerts = [a for a in alerts if a['severity'] == 'high']

    store_data = compare_engine.calculate_turnover_rate('store')
    top_stores = store_data['items'][:5] if store_data['items'] else []

    suggestions = compare_engine.generate_suggestions()[:5]

    return jsonify({
        'summary': {
            'turnover_rate': overall_rate,
            'avg_meal_duration_min': avg_duration['avg_minutes'],
            'avg_spend_per_table': avg_spend['avg_per_table'],
            'avg_spend_per_person': avg_per_person['avg_per_person'],
            'min_spend_achievement_rate': min_spend['achievement_rate'],
        },
        'alerts': {
            'total': len(alerts),
            'high_severity': len(high_alerts),
        },
        'top_stores': top_stores,
        'suggestions': suggestions,
        'data_quality': {
            'merged_records': len(data_loader.get_merged_data()),
            'invalid_orders': len(data_loader.get_invalid_orders()),
        },
    })


if __name__ == '__main__':
    print(f"Starting Flask server on {HOST}:{PORT}")
    print(f"Data loaded: {len(data_loader.get_merged_data())} merged records")
    print(f"Invalid orders: {len(data_loader.get_invalid_orders())}")
    app.run(host=HOST, port=PORT, debug=True)
