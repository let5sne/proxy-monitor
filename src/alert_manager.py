#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
告警管理模块
负责监控告警的生成、通知和管理
"""

import smtplib
import time
import json
from datetime import datetime, timedelta
try:
    from email.mime.text import MimeText
    from email.mime.multipart import MimeMultipart
except ImportError:
    try:
        from email.MIMEText import MIMEText as MimeText
        from email.MIMEMultipart import MIMEMultipart as MimeMultipart
    except ImportError:
        # 如果都无法导入，创建简单的替代类
        class MimeText:
            def __init__(self, text, subtype, charset):
                self.text = text

        class MimeMultipart:
            def __init__(self):
                pass
            def attach(self, part):
                pass
from typing import Dict, List, Optional, Set
import logging
from collections import defaultdict


class AlertRule:
    """告警规则类"""

    def __init__(self, name: str, condition: str, threshold: float,
                 severity: str = 'warning', enabled: bool = True):
        self.name = name
        self.condition = condition  # 'response_time', 'failure_rate', 'consecutive_failures'
        self.threshold = threshold
        self.severity = severity  # 'info', 'warning', 'critical'
        self.enabled = enabled

    def check(self, data: Dict) -> bool:
        """检查是否触发告警规则"""
        if not self.enabled:
            return False

        if self.condition == 'response_time':
            return data.get('avg_response_time', 0) > self.threshold
        elif self.condition == 'failure_rate':
            return data.get('failure_rate', 0) > self.threshold
        elif self.condition == 'consecutive_failures':
            return data.get('consecutive_failures', 0) >= self.threshold
        elif self.condition == 'success_rate':
            return data.get('success_rate', 100) < self.threshold
        else:
            return False


class AlertManager:
    """告警管理器"""

    def __init__(self, config: Dict):
        self.config = config
        self.alert_config = config.get('alerts', {})
        self.logger = logging.getLogger(__name__)

        # 告警规则
        self.rules = self._load_default_rules()

        # 告警状态跟踪
        self.active_alerts = defaultdict(set)  # proxy_name -> set of alert types
        self.alert_history = defaultdict(list)  # proxy_name -> list of alerts
        self.last_alert_time = defaultdict(dict)  # proxy_name -> {alert_type -> timestamp}

        # 告警抑制时间（秒）
        self.alert_cooldown = 300  # 5分钟

    def _load_default_rules(self) -> List[AlertRule]:
        """加载默认告警规则"""
        rules = []

        # 响应时间告警
        response_time_threshold = self.alert_config.get('response_time_threshold', 5000)
        rules.append(AlertRule(
            name='响应时间过高',
            condition='response_time',
            threshold=response_time_threshold,
            severity='warning'
        ))

        # 失败率告警
        failure_rate_threshold = self.alert_config.get('failure_rate_threshold', 20)
        rules.append(AlertRule(
            name='失败率过高',
            condition='failure_rate',
            threshold=failure_rate_threshold,
            severity='warning'
        ))

        # 连续失败告警
        rules.append(AlertRule(
            name='连续失败',
            condition='consecutive_failures',
            threshold=5,
            severity='critical'
        ))

        # 成功率过低告警
        rules.append(AlertRule(
            name='成功率过低',
            condition='success_rate',
            threshold=50,
            severity='critical'
        ))

        return rules

    def check_alerts(self, proxy_name: str, performance_data: Dict,
                    recent_failures: int = 0) -> List[Dict]:
        """检查并生成告警"""
        alerts = []
        current_time = time.time()

        # 添加连续失败次数到数据中
        performance_data['consecutive_failures'] = recent_failures

        for rule in self.rules:
            if rule.check(performance_data):
                alert_type = rule.condition

                # 检查告警抑制时间
                if self._should_suppress_alert(proxy_name, alert_type, current_time):
                    continue

                alert = {
                    'proxy_name': proxy_name,
                    'alert_type': alert_type,
                    'rule_name': rule.name,
                    'severity': rule.severity,
                    'message': self._generate_alert_message(rule, performance_data),
                    'timestamp': current_time,
                    'data': performance_data.copy()
                }

                alerts.append(alert)
                self.active_alerts[proxy_name].add(alert_type)
                self.alert_history[proxy_name].append(alert)
                self.last_alert_time[proxy_name][alert_type] = current_time

        return alerts

    def _should_suppress_alert(self, proxy_name: str, alert_type: str, current_time: float) -> bool:
        """检查是否应该抑制告警"""
        last_time = self.last_alert_time.get(proxy_name, {}).get(alert_type, 0)
        return (current_time - last_time) < self.alert_cooldown

    def _generate_alert_message(self, rule: AlertRule, data: Dict) -> str:
        """生成告警消息"""
        proxy_name = data.get('proxy_name', 'Unknown')

        if rule.condition == 'response_time':
            avg_time = data.get('avg_response_time', 0)
            return f"代理 {proxy_name} 平均响应时间 {avg_time:.2f}ms 超过阈值 {rule.threshold}ms"

        elif rule.condition == 'failure_rate':
            failure_rate = data.get('failure_rate', 0)
            return f"代理 {proxy_name} 失败率 {failure_rate:.2f}% 超过阈值 {rule.threshold}%"

        elif rule.condition == 'consecutive_failures':
            failures = data.get('consecutive_failures', 0)
            return f"代理 {proxy_name} 连续失败 {failures} 次，超过阈值 {rule.threshold} 次"

        elif rule.condition == 'success_rate':
            success_rate = data.get('success_rate', 0)
            return f"代理 {proxy_name} 成功率 {success_rate:.2f}% 低于阈值 {rule.threshold}%"

        else:
            return f"代理 {proxy_name} 触发告警规则: {rule.name}"

    def resolve_alert(self, proxy_name: str, alert_type: str):
        """解决告警"""
        if proxy_name in self.active_alerts:
            self.active_alerts[proxy_name].discard(alert_type)

        self.logger.info(f"告警已解决: 代理 {proxy_name} - {alert_type}")

    def get_active_alerts(self, proxy_name: str = None) -> List[Dict]:
        """获取活跃告警"""
        if proxy_name:
            active_types = self.active_alerts.get(proxy_name, set())
            alerts = []
            for alert in self.alert_history.get(proxy_name, []):
                if alert['alert_type'] in active_types:
                    alerts.append(alert)
            return alerts
        else:
            all_alerts = []
            for proxy in self.active_alerts:
                all_alerts.extend(self.get_active_alerts(proxy))
            return all_alerts

    def get_alert_history(self, proxy_name: str = None, hours: int = 24) -> List[Dict]:
        """获取告警历史"""
        cutoff_time = time.time() - (hours * 3600)

        if proxy_name:
            alerts = self.alert_history.get(proxy_name, [])
        else:
            alerts = []
            for proxy_alerts in self.alert_history.values():
                alerts.extend(proxy_alerts)

        # 过滤时间范围
        recent_alerts = [alert for alert in alerts if alert['timestamp'] > cutoff_time]
        return sorted(recent_alerts, key=lambda x: x['timestamp'], reverse=True)

    def send_email_alert(self, alert: Dict) -> bool:
        """发送邮件告警"""
        if not self.alert_config.get('enable_email', False):
            return False

        try:
            # 邮件配置
            smtp_server = self.alert_config.get('smtp_server', 'localhost')
            smtp_port = self.alert_config.get('smtp_port', 587)
            smtp_username = self.alert_config.get('smtp_username', '')
            smtp_password = self.alert_config.get('smtp_password', '')
            sender_email = self.alert_config.get('sender_email', smtp_username)
            recipients = self.alert_config.get('email_recipients', [])

            if not recipients:
                self.logger.warning("未配置邮件接收者")
                return False

            # 创建邮件
            msg = MimeMultipart()
            msg['From'] = sender_email
            msg['To'] = ', '.join(recipients)
            msg['Subject'] = f"代理监控告警: {alert['proxy_name']} - {alert['rule_name']}"

            # 邮件正文
            body = self._generate_email_body(alert)
            msg.attach(MimeText(body, 'html', 'utf-8'))

            # 发送邮件
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            if smtp_username and smtp_password:
                server.login(smtp_username, smtp_password)

            server.send_message(msg)
            server.quit()

            self.logger.info(f"告警邮件已发送: {alert['proxy_name']} - {alert['rule_name']}")
            return True

        except Exception as e:
            self.logger.error(f"发送告警邮件失败: {e}")
            return False

    def _generate_email_body(self, alert: Dict) -> str:
        """生成邮件正文"""
        severity_colors = {
            'info': '#17a2b8',
            'warning': '#ffc107',
            'critical': '#dc3545'
        }

        color = severity_colors.get(alert['severity'], '#6c757d')
        timestamp = datetime.fromtimestamp(alert['timestamp']).strftime('%Y-%m-%d %H:%M:%S')

        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>代理监控告警</title>
        </head>
        <body style="font-family: Arial, sans-serif; margin: 20px;">
            <div style="border-left: 4px solid {color}; padding-left: 20px;">
                <h2 style="color: {color}; margin-top: 0;">
                    🚨 代理监控告警
                </h2>

                <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
                    <tr>
                        <td style="padding: 8px; border: 1px solid #ddd; background-color: #f8f9fa; font-weight: bold;">代理名称</td>
                        <td style="padding: 8px; border: 1px solid #ddd;">{alert['proxy_name']}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px; border: 1px solid #ddd; background-color: #f8f9fa; font-weight: bold;">告警类型</td>
                        <td style="padding: 8px; border: 1px solid #ddd;">{alert['rule_name']}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px; border: 1px solid #ddd; background-color: #f8f9fa; font-weight: bold;">严重程度</td>
                        <td style="padding: 8px; border: 1px solid #ddd; color: {color}; font-weight: bold;">{alert['severity'].upper()}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px; border: 1px solid #ddd; background-color: #f8f9fa; font-weight: bold;">告警时间</td>
                        <td style="padding: 8px; border: 1px solid #ddd;">{timestamp}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px; border: 1px solid #ddd; background-color: #f8f9fa; font-weight: bold;">详细信息</td>
                        <td style="padding: 8px; border: 1px solid #ddd;">{alert['message']}</td>
                    </tr>
                </table>

                <h3>性能数据详情</h3>
                <table style="width: 100%; border-collapse: collapse;">
        """

        data = alert.get('data', {})
        for key, value in data.items():
            if key not in ['proxy_name', 'consecutive_failures']:
                if isinstance(value, float):
                    value = f"{value:.2f}"
                html_body += f"""
                    <tr>
                        <td style="padding: 8px; border: 1px solid #ddd; background-color: #f8f9fa;">{key}</td>
                        <td style="padding: 8px; border: 1px solid #ddd;">{value}</td>
                    </tr>
                """

        html_body += """
                </table>

                <p style="margin-top: 20px; color: #6c757d; font-size: 12px;">
                    此邮件由代理监控系统自动发送，请勿直接回复。
                </p>
            </div>
        </body>
        </html>
        """

        return html_body

    def add_custom_rule(self, rule: AlertRule):
        """添加自定义告警规则"""
        self.rules.append(rule)
        self.logger.info(f"已添加自定义告警规则: {rule.name}")

    def export_alerts(self, output_path: str, hours: int = 24):
        """导出告警数据"""
        alerts = self.get_alert_history(hours=hours)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(alerts, f, ensure_ascii=False, indent=2, default=str)

        self.logger.info(f"告警数据已导出到: {output_path}")

    def get_alert_statistics(self, hours: int = 24) -> Dict:
        """获取告警统计信息"""
        alerts = self.get_alert_history(hours=hours)

        stats = {
            'total_alerts': len(alerts),
            'by_severity': defaultdict(int),
            'by_proxy': defaultdict(int),
            'by_type': defaultdict(int),
            'active_alerts': len(self.get_active_alerts())
        }

        for alert in alerts:
            stats['by_severity'][alert['severity']] += 1
            stats['by_proxy'][alert['proxy_name']] += 1
            stats['by_type'][alert['alert_type']] += 1

        return dict(stats)