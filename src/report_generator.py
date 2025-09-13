#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
报告生成模块
生成监控报告和统计信息
"""

import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from tabulate import tabulate
import logging


class ReportGenerator:
    """报告生成器"""

    def __init__(self, performance_monitor, data_manager, alert_manager):
        self.performance_monitor = performance_monitor
        self.data_manager = data_manager
        self.alert_manager = alert_manager
        self.logger = logging.getLogger(__name__)

    def generate_summary_report(self, format: str = 'table') -> str:
        """生成摘要报告"""
        summaries = self.performance_monitor.get_all_proxies_summary()

        if format == 'json':
            return self._generate_json_report(summaries)
        elif format == 'table':
            return self._generate_table_report(summaries)
        else:
            raise ValueError(f"不支持的报告格式: {format}")

    def _generate_table_report(self, summaries: List[Dict]) -> str:
        """生成表格格式报告"""
        if not summaries:
            return "暂无监控数据"

        # 准备表格数据
        headers = [
            '代理名称', '总请求', '成功率(%)', '失败率(%)',
            '平均响应时间(ms)', 'P95响应时间(ms)', '最后检查时间'
        ]

        rows = []
        for summary in summaries:
            last_check = summary.get('last_check_time')
            if last_check:
                last_check_str = datetime.fromtimestamp(last_check).strftime('%H:%M:%S')
            else:
                last_check_str = '未知'

            row = [
                summary.get('proxy_name', ''),
                summary.get('total_requests', 0),
                f"{summary.get('success_rate', 0):.1f}",
                f"{summary.get('failure_rate', 0):.1f}",
                f"{summary.get('avg_response_time', 0):.0f}",
                f"{summary.get('p95_response_time', 0):.0f}",
                last_check_str
            ]
            rows.append(row)

        table = tabulate(rows, headers=headers, tablefmt='grid')

        # 添加统计摘要
        total_requests = sum(s.get('total_requests', 0) for s in summaries)
        avg_success_rate = sum(s.get('success_rate', 0) for s in summaries) / len(summaries) if summaries else 0

        report = f"""
代理服务器监控报告
{'=' * 50}
生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
监控代理数量: {len(summaries)}
总请求次数: {total_requests}
平均成功率: {avg_success_rate:.1f}%

详细信息:
{table}
        """

        # 添加告警信息
        active_alerts = self.alert_manager.get_active_alerts()
        if active_alerts:
            report += f"\n\n活跃告警 ({len(active_alerts)} 个):\n"
            report += "=" * 30 + "\n"
            for alert in active_alerts:
                severity_symbol = {
                    'info': 'ℹ️',
                    'warning': '⚠️',
                    'critical': '🚨'
                }.get(alert['severity'], '❓')

                report += f"{severity_symbol} {alert['proxy_name']}: {alert['message']}\n"

        return report.strip()

    def _generate_json_report(self, summaries: List[Dict]) -> str:
        """生成JSON格式报告"""
        report_data = {
            'timestamp': time.time(),
            'generated_at': datetime.now().isoformat(),
            'summary': {
                'total_proxies': len(summaries),
                'total_requests': sum(s.get('total_requests', 0) for s in summaries),
                'average_success_rate': sum(s.get('success_rate', 0) for s in summaries) / len(summaries) if summaries else 0
            },
            'proxies': summaries,
            'active_alerts': self.alert_manager.get_active_alerts()
        }

        return json.dumps(report_data, ensure_ascii=False, indent=2, default=str)

    def generate_detailed_report(self, proxy_name: str, hours: int = 24) -> str:
        """生成详细报告"""
        summary = self.performance_monitor.get_proxy_summary(proxy_name)
        if not summary:
            return f"未找到代理 {proxy_name} 的监控数据"

        # 获取历史数据
        history = self.performance_monitor.get_recent_history(proxy_name, hours * 60)
        test_results = self.data_manager.get_test_results(proxy_name, hours)

        report = f"""
代理服务器详细报告: {proxy_name}
{'=' * 60}
生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
统计时间范围: 最近 {hours} 小时

基本统计信息:
{'-' * 30}
总请求次数: {summary.get('total_requests', 0)}
成功次数: {summary.get('success_count', 0)}
失败次数: {summary.get('failure_count', 0)}
成功率: {summary.get('success_rate', 0):.2f}%
失败率: {summary.get('failure_rate', 0):.2f}%

响应时间统计:
{'-' * 30}
平均响应时间: {summary.get('avg_response_time', 0):.2f} ms
中位数响应时间: {summary.get('median_response_time', 0):.2f} ms
最小响应时间: {summary.get('min_response_time', 0):.2f} ms
最大响应时间: {summary.get('max_response_time', 0):.2f} ms
P95响应时间: {summary.get('p95_response_time', 0):.2f} ms
        """

        # 状态码统计
        status_codes = summary.get('status_codes', {})
        if status_codes:
            report += f"\n状态码分布:\n{'-' * 30}\n"
            for code, count in sorted(status_codes.items()):
                percentage = (count / summary.get('success_count', 1)) * 100
                report += f"HTTP {code}: {count} 次 ({percentage:.1f}%)\n"

        # 错误统计
        errors = summary.get('common_errors', {})
        if errors:
            report += f"\n常见错误:\n{'-' * 30}\n"
            sorted_errors = sorted(errors.items(), key=lambda x: x[1], reverse=True)
            for error, count in sorted_errors[:5]:  # 显示前5个最常见错误
                percentage = (count / summary.get('failure_count', 1)) * 100
                report += f"{error}: {count} 次 ({percentage:.1f}%)\n"

        # 性能问题检测
        issues = self.performance_monitor.detect_performance_issues(proxy_name)
        if issues:
            report += f"\n检测到的性能问题:\n{'-' * 30}\n"
            for i, issue in enumerate(issues, 1):
                report += f"{i}. {issue}\n"

        # 最近告警
        recent_alerts = self.alert_manager.get_alert_history(proxy_name, hours)
        if recent_alerts:
            report += f"\n最近告警 ({len(recent_alerts)} 个):\n{'-' * 30}\n"
            for alert in recent_alerts[:10]:  # 显示最近10个告警
                alert_time = datetime.fromtimestamp(alert['timestamp']).strftime('%H:%M:%S')
                severity_symbol = {
                    'info': 'ℹ️',
                    'warning': '⚠️',
                    'critical': '🚨'
                }.get(alert['severity'], '❓')
                report += f"{alert_time} {severity_symbol} {alert['message']}\n"

        return report

    def generate_performance_trend_report(self, hours: int = 24) -> str:
        """生成性能趋势报告"""
        summaries = self.performance_monitor.get_all_proxies_summary()

        report = f"""
性能趋势报告
{'=' * 40}
生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
分析时间范围: 最近 {hours} 小时

性能排名 (按成功率和响应时间综合评分):
{'-' * 50}
        """

        # 获取性能最佳的代理
        top_proxies = self.performance_monitor.get_top_performing_proxies(10)

        for i, proxy in enumerate(top_proxies, 1):
            score = proxy.get('success_rate', 0) - (proxy.get('avg_response_time', 0) / 100)
            status = "🟢" if proxy.get('success_rate', 0) > 95 else "🟡" if proxy.get('success_rate', 0) > 80 else "🔴"

            report += f"{i:2d}. {status} {proxy.get('proxy_name', ''):<20} "
            report += f"成功率: {proxy.get('success_rate', 0):5.1f}% "
            report += f"响应时间: {proxy.get('avg_response_time', 0):6.0f}ms "
            report += f"评分: {score:6.1f}\n"

        # 添加总体趋势分析
        if summaries:
            total_requests = sum(s.get('total_requests', 0) for s in summaries)
            avg_success_rate = sum(s.get('success_rate', 0) for s in summaries) / len(summaries)
            avg_response_time = sum(s.get('avg_response_time', 0) for s in summaries) / len(summaries)

            report += f"\n总体统计:\n{'-' * 30}\n"
            report += f"监控代理总数: {len(summaries)}\n"
            report += f"总请求次数: {total_requests:,}\n"
            report += f"平均成功率: {avg_success_rate:.2f}%\n"
            report += f"平均响应时间: {avg_response_time:.0f}ms\n"

            # 健康状态分析
            healthy_count = sum(1 for s in summaries if s.get('success_rate', 0) > 95)
            warning_count = sum(1 for s in summaries
                              if 80 <= s.get('success_rate', 0) <= 95)
            critical_count = len(summaries) - healthy_count - warning_count

            report += f"\n健康状态分布:\n{'-' * 30}\n"
            report += f"🟢 健康 (成功率 > 95%): {healthy_count} 个代理\n"
            report += f"🟡 警告 (成功率 80-95%): {warning_count} 个代理\n"
            report += f"🔴 严重 (成功率 < 80%): {critical_count} 个代理\n"

        return report

    def generate_alert_summary_report(self, hours: int = 24) -> str:
        """生成告警摘要报告"""
        alert_stats = self.alert_manager.get_alert_statistics(hours)
        active_alerts = self.alert_manager.get_active_alerts()

        report = f"""
告警摘要报告
{'=' * 40}
生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
统计时间范围: 最近 {hours} 小时

告警统计:
{'-' * 30}
总告警数量: {alert_stats.get('total_alerts', 0)}
活跃告警数量: {alert_stats.get('active_alerts', 0)}
        """

        # 按严重程度分类
        by_severity = alert_stats.get('by_severity', {})
        if by_severity:
            report += f"\n按严重程度分类:\n{'-' * 30}\n"
            severity_symbols = {'critical': '🚨', 'warning': '⚠️', 'info': 'ℹ️'}
            for severity, count in by_severity.items():
                symbol = severity_symbols.get(severity, '❓')
                report += f"{symbol} {severity.upper()}: {count} 个\n"

        # 按代理分类
        by_proxy = alert_stats.get('by_proxy', {})
        if by_proxy:
            report += f"\n按代理分类 (告警最多的前5个):\n{'-' * 30}\n"
            sorted_proxies = sorted(by_proxy.items(), key=lambda x: x[1], reverse=True)
            for proxy, count in sorted_proxies[:5]:
                report += f"{proxy}: {count} 个告警\n"

        # 按类型分类
        by_type = alert_stats.get('by_type', {})
        if by_type:
            report += f"\n按类型分类:\n{'-' * 30}\n"
            for alert_type, count in by_type.items():
                report += f"{alert_type}: {count} 个\n"

        # 活跃告警详情
        if active_alerts:
            report += f"\n当前活跃告警:\n{'-' * 30}\n"
            for alert in active_alerts[:10]:  # 显示前10个活跃告警
                severity_symbol = {
                    'info': 'ℹ️',
                    'warning': '⚠️',
                    'critical': '🚨'
                }.get(alert['severity'], '❓')
                alert_time = datetime.fromtimestamp(alert['timestamp']).strftime('%H:%M:%S')
                report += f"{alert_time} {severity_symbol} {alert['proxy_name']}: {alert['message']}\n"

        return report

    def export_report(self, output_path: str, report_type: str = 'summary',
                     proxy_name: str = None, format: str = 'table', hours: int = 24):
        """导出报告到文件"""
        try:
            if report_type == 'summary':
                content = self.generate_summary_report(format)
            elif report_type == 'detailed' and proxy_name:
                content = self.generate_detailed_report(proxy_name, hours)
            elif report_type == 'trend':
                content = self.generate_performance_trend_report(hours)
            elif report_type == 'alert':
                content = self.generate_alert_summary_report(hours)
            else:
                raise ValueError(f"不支持的报告类型: {report_type}")

            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(content)

            self.logger.info(f"报告已导出到: {output_path}")
            return True

        except Exception as e:
            self.logger.error(f"导出报告失败: {e}")
            return False

    def schedule_daily_report(self):
        """计划每日报告 (可与定时任务结合使用)"""
        timestamp = datetime.now().strftime('%Y%m%d')

        # 生成每日摘要报告
        summary_path = f"reports/daily_summary_{timestamp}.txt"
        self.export_report(summary_path, 'summary', format='table', hours=24)

        # 生成告警报告
        alert_path = f"reports/daily_alerts_{timestamp}.txt"
        self.export_report(alert_path, 'alert', hours=24)

        self.logger.info(f"每日报告已生成: {summary_path}, {alert_path}")