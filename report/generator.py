import os
import io
import base64
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib import rcParams

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image, PageBreak, ListFlowable, ListItem
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from analysis.compare import CompareEngine
from analysis.metrics import MealDurationAnalyzer, EmptyTableAnalyzer, RevenueAnalyzer
from analysis.alerts import AlertSystem, QueueAnalyzer

import config


def _setup_chinese_font():
    try:
        font_path = 'C:/Windows/Fonts/simhei.ttf'
        if os.path.exists(font_path):
            pdfmetrics.registerFont(TTFont('SimHei', font_path))
            rcParams['font.sans-serif'] = ['SimHei']
            rcParams['axes.unicode_minus'] = False
            return 'SimHei'
    except Exception:
        pass
    return 'Helvetica'


CHINESE_FONT = _setup_chinese_font()


class ReportGenerator:
    def __init__(
        self,
        compare_engine: CompareEngine,
        meal_duration_analyzer: MealDurationAnalyzer,
        empty_table_analyzer: EmptyTableAnalyzer,
        revenue_analyzer: RevenueAnalyzer,
        alert_system: AlertSystem,
        queue_analyzer: QueueAnalyzer,
    ):
        self.compare = compare_engine
        self.meal_duration = meal_duration_analyzer
        self.empty_table = empty_table_analyzer
        self.revenue = revenue_analyzer
        self.alerts = alert_system
        self.queue = queue_analyzer

    def generate_report(self, period: str = 'week', output_path: Optional[str] = None) -> bytes:
        if output_path is None:
            output_path = f'turnover_report_{period}_{datetime.now().strftime("%Y%m%d")}.pdf'

        buffer = io.BytesIO()

        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Title'],
            fontName=CHINESE_FONT,
            fontSize=20,
            spaceAfter=20,
            textColor=colors.darkblue,
        )
        h2_style = ParagraphStyle(
            'H2',
            parent=styles['Heading2'],
            fontName=CHINESE_FONT,
            fontSize=14,
            spaceAfter=10,
            spaceBefore=15,
            textColor=colors.darkblue,
        )
        h3_style = ParagraphStyle(
            'H3',
            parent=styles['Heading3'],
            fontName=CHINESE_FONT,
            fontSize=12,
            spaceAfter=8,
            spaceBefore=10,
        )
        body_style = ParagraphStyle(
            'Body',
            parent=styles['BodyText'],
            fontName=CHINESE_FONT,
            fontSize=10,
            spaceAfter=6,
            leading=14,
        )
        alert_style = ParagraphStyle(
            'Alert',
            parent=body_style,
            textColor=colors.red,
            fontName=CHINESE_FONT,
        )

        story = []

        period_text = '周报' if period == 'week' else '月报'
        story.append(Paragraph(f'连锁餐厅翻台率分析{period_text}', title_style))
        story.append(Paragraph(f'生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', body_style))
        story.append(Spacer(1, 0.5*cm))

        story.append(Paragraph('一、整体概览', h2_style))
        story.append(self._overview_section(body_style))
        story.append(Spacer(1, 0.3*cm))

        story.append(Paragraph('二、翻台率热力图', h2_style))
        heatmap_img = self._generate_heatmap()
        if heatmap_img:
            story.append(Image(heatmap_img, width=17*cm, height=10*cm))
        story.append(Spacer(1, 0.3*cm))

        story.append(Paragraph('三、各维度翻台率对比', h2_style))

        story.append(Paragraph('3.1 按门店', h3_style))
        store_chart = self._generate_store_bar_chart()
        if store_chart:
            story.append(Image(store_chart, width=17*cm, height=8*cm))

        story.append(Paragraph('3.2 按时段', h3_style))
        seg_chart = self._generate_segment_bar_chart()
        if seg_chart:
            story.append(Image(seg_chart, width=12*cm, height=6*cm))

        story.append(Paragraph('3.3 按星期', h3_style))
        wd_chart = self._generate_weekday_bar_chart()
        if wd_chart:
            story.append(Image(wd_chart, width=12*cm, height=6*cm))

        story.append(Paragraph('3.4 节假日vs工作日', h3_style))
        holi_data = self.compare.calculate_turnover_rate('holiday')
        holi_table = self._create_simple_table(
            ['类型', '翻台率(%)', '总桌次', '天数'],
            [[item['type'], item['turnover_rate'], item['total_turns'], item['days_count']]
             for item in holi_data['items']],
            body_style,
        )
        story.append(holi_table)

        story.append(Paragraph('3.5 按桌型', h3_style))
        tt_chart = self._generate_table_type_bar_chart()
        if tt_chart:
            story.append(Image(tt_chart, width=12*cm, height=6*cm))

        story.append(PageBreak())

        story.append(Paragraph('四、就餐时长分析', h2_style))
        dur_data = self.meal_duration.get_duration_by_segment()
        dur_table = self._create_simple_table(
            ['时段', '平均时长(分钟)', '桌次数', '超长桌数', '超长占比(%)'],
            [[item['segment'], item['avg_minutes'], item['count'],
              item['long_meal_count'], item['long_meal_ratio']]
             for item in dur_data['items']],
            body_style,
        )
        story.append(dur_table)
        story.append(Spacer(1, 0.3*cm))
        story.append(Paragraph(
            f'注：超长桌定义为就餐时长超过 {config.LONG_MEAL_THRESHOLD_MINUTES} 分钟',
            body_style,
        ))

        story.append(Paragraph('五、空桌率分析', h2_style))
        empty_data = self.empty_table.get_empty_table_rate_by_segment()
        empty_table_tbl = self._create_simple_table(
            ['时段', '总桌数', '平均占用桌数', '空桌率(%)'],
            [[item['segment'], item['total_tables'], item['avg_occupied_tables'],
              item['empty_rate']]
             for item in empty_data['items']],
            body_style,
        )
        story.append(empty_table_tbl)
        if empty_data['low_demand_segments']:
            story.append(Paragraph(
                f"低需求时段（空桌率>{empty_data['threshold']}%）：{', '.join(empty_data['low_demand_segments'])}",
                alert_style,
            ))

        story.append(Paragraph('六、客单价分析', h2_style))
        avg_table = self.revenue.get_avg_spend_per_table()
        avg_person = self.revenue.get_avg_spend_per_person()
        min_spend = self.revenue.get_min_spend_achievement()
        rev_data = [
            ['每桌客单价', f"{avg_table['avg_per_table']} 元"],
            ['人均消费', f"{avg_person['avg_per_person']} 元"],
            ['最低消费达成率', f"{min_spend['achievement_rate']}%"],
            ['总营收', f"{avg_table['total_revenue']} 元"],
        ]
        rev_table = self._create_simple_table(['指标', '数值'], rev_data, body_style)
        story.append(rev_table)

        story.append(PageBreak())

        story.append(Paragraph('七、排队与翻台关系洞察', h2_style))
        corr_data = self.queue.get_queue_turnover_correlation()
        story.append(Paragraph(corr_data['negative_correlation_insight'], body_style))
        story.append(Spacer(1, 0.3*cm))
        story.append(Paragraph(
            f"相关系数：{corr_data['correlation']}（负值表示负相关）",
            body_style,
        ))
        story.append(Paragraph(
            f"候餐<={config.QUEUE_THRESHOLD_TABLES}桌时平均翻台率：{corr_data['low_queue_turnover_avg']}%",
            body_style,
        ))
        story.append(Paragraph(
            f"候餐>{config.QUEUE_THRESHOLD_TABLES}桌时平均翻台率：{corr_data['high_queue_turnover_avg']}%",
            body_style,
        ))

        story.append(Paragraph('八、异常告警', h2_style))
        all_alerts = self.alerts.get_all_alerts()
        if all_alerts:
            for alert in all_alerts[:10]:
                story.append(Paragraph(f"⚠ {alert['message']}", alert_style))
                story.append(Spacer(1, 0.2*cm))
        else:
            story.append(Paragraph('暂无异常告警，所有门店运营正常。', body_style))

        story.append(Paragraph('九、改进建议', h2_style))
        suggestions = self.compare.generate_suggestions()
        if suggestions:
            story.append(ListFlowable(
                [ListItem(Paragraph(s, body_style)) for s in suggestions[:15]],
                bulletType='bullet',
                start='•',
            ))
        else:
            story.append(Paragraph('暂无特别改进建议，整体运营良好。', body_style))

        doc.build(story)

        pdf_bytes = buffer.getvalue()

        with open(output_path, 'wb') as f:
            f.write(pdf_bytes)

        return pdf_bytes

    def _overview_section(self, body_style):
        avg_turnover = self.compare.get_overall_turnover_rate()
        avg_duration = self.meal_duration.get_avg_duration()
        avg_spend = self.revenue.get_avg_spend_per_table()
        alert_count = len(self.alerts.get_all_alerts())

        data = [
            ['整体翻台率', f'{avg_turnover}%'],
            ['平均就餐时长', f"{avg_duration['avg_minutes']} 分钟"],
            ['每桌平均消费', f"{avg_spend['avg_per_table']} 元"],
            ['告警门店数', f'{alert_count} 家'],
        ]

        table = Table(data, colWidths=[6*cm, 6*cm])
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (0, -1), colors.lightblue),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.darkblue),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        return table

    def _create_simple_table(self, headers, rows, body_style):
        data = [headers] + rows
        table = Table(data)
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), CHINESE_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        return table

    def _generate_heatmap(self):
        heatmap_df = self.compare.get_store_heatmap_data()
        if heatmap_df.empty:
            return None

        fig, ax = plt.subplots(figsize=(14, 8))

        data_cols = [c for c in heatmap_df.columns if c != 'store_name']
        data = heatmap_df[data_cols].values
        stores = heatmap_df['store_name'].values

        im = ax.imshow(data, cmap='YlOrRd', aspect='auto')

        ax.set_yticks(range(len(stores)))
        ax.set_yticklabels(stores, fontsize=7)
        ax.set_xticks(range(len(data_cols)))
        ax.set_xticklabels([c[5:] for c in data_cols], fontsize=7, rotation=45, ha='right')

        plt.colorbar(im, ax=ax, label='翻台率(%)')
        ax.set_title('各门店每日翻台率热力图', fontsize=14, fontweight='bold')
        ax.set_xlabel('日期')
        ax.set_ylabel('门店')

        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        plt.close(fig)
        buf.seek(0)
        return buf

    def _generate_store_bar_chart(self):
        store_data = self.compare.calculate_turnover_rate('store')
        if not store_data['items']:
            return None

        items = store_data['items'][:15]
        stores = [item['store_name'] for item in items]
        rates = [item['turnover_rate'] for item in items]
        avg = store_data['overall_avg']

        fig, ax = plt.subplots(figsize=(14, 6))
        bars = ax.bar(range(len(stores)), rates, color='steelblue')

        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.1f}%', ha='center', va='bottom', fontsize=8)

        ax.axhline(y=avg, color='red', linestyle='--', label=f'均值 {avg:.1f}%')
        ax.set_xticks(range(len(stores)))
        ax.set_xticklabels(stores, rotation=45, ha='right', fontsize=8)
        ax.set_ylabel('翻台率 (%)')
        ax.set_title('各门店翻台率排名（Top 15）', fontsize=12, fontweight='bold')
        ax.legend()
        ax.grid(axis='y', alpha=0.3)

        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        plt.close(fig)
        buf.seek(0)
        return buf

    def _generate_segment_bar_chart(self):
        seg_data = self.compare.calculate_turnover_rate('segment')
        if not seg_data['items']:
            return None

        segments = [item['segment'] for item in seg_data['items']]
        rates = [item['turnover_rate'] for item in seg_data['items']]

        fig, ax = plt.subplots(figsize=(10, 5))
        colors_list = ['#ff9999', '#66b3ff', '#99ff99', '#ffcc99']
        bars = ax.bar(segments, rates, color=colors_list[:len(segments)])

        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.1f}%', ha='center', va='bottom')

        ax.set_ylabel('翻台率 (%)')
        ax.set_title('各时段翻台率对比', fontsize=12, fontweight='bold')
        ax.grid(axis='y', alpha=0.3)

        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        plt.close(fig)
        buf.seek(0)
        return buf

    def _generate_weekday_bar_chart(self):
        wd_data = self.compare.calculate_turnover_rate('weekday')
        if not wd_data['items']:
            return None

        weekdays = [item['weekday'] for item in wd_data['items']]
        rates = [item['turnover_rate'] for item in wd_data['items']]
        avg = wd_data['overall_avg']

        fig, ax = plt.subplots(figsize=(10, 5))
        bars = ax.bar(weekdays, rates, color='steelblue')

        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.1f}%', ha='center', va='bottom')

        ax.axhline(y=avg, color='red', linestyle='--', label=f'周均值 {avg:.1f}%')
        ax.set_ylabel('翻台率 (%)')
        ax.set_title('各星期翻台率对比', fontsize=12, fontweight='bold')
        ax.legend()
        ax.grid(axis='y', alpha=0.3)

        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        plt.close(fig)
        buf.seek(0)
        return buf

    def _generate_table_type_bar_chart(self):
        tt_data = self.compare.calculate_turnover_rate('table_type')
        if not tt_data['items']:
            return None

        types = [item['table_type'] for item in tt_data['items']]
        rates = [item['turnover_rate'] for item in tt_data['items']]

        fig, ax = plt.subplots(figsize=(10, 5))
        colors_list = ['#66b3ff', '#99ff99', '#ffcc99', '#ff9999']
        bars = ax.bar(types, rates, color=colors_list[:len(types)])

        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                    f'{height:.1f}%', ha='center', va='bottom')

        ax.set_ylabel('翻台率 (%)')
        ax.set_title('各桌型翻台率对比', fontsize=12, fontweight='bold')
        ax.grid(axis='y', alpha=0.3)

        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        plt.close(fig)
        buf.seek(0)
        return buf
