#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代理监控命令行界面
提供完整的命令行操作界面
"""

import os
import sys
import json
import argparse
import time
from datetime import datetime
from pathlib import Path

# 添加src目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

from proxy_monitor import ProxyMonitorService
from colorama import init, Fore, Back, Style
from tabulate import tabulate

# 初始化colorama
init(autoreset=True)

class ProxyMonitorCLI:
    """代理监控命令行界面"""

    def __init__(self, config_path: str = "config/config.json"):
        self.config_path = config_path
        self.service = None

    def init_service(self):
        """初始化监控服务"""
        if not self.service:
            try:
                self.service = ProxyMonitorService(self.config_path)
                return True
            except Exception as e:
                print(f"{Fore.RED}初始化服务失败: {e}")
                return False
        return True

    def start_monitor(self, args):
        """启动监控服务"""
        if not self.init_service():
            return

        print(f"{Fore.GREEN}正在启动代理监控服务...")
        self.service.start_monitoring()

        print(f"{Fore.CYAN}监控服务已启动")
        print(f"{Fore.YELLOW}按 Ctrl+C 停止监控")

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}正在停止监控服务...")
            self.service.stop_monitoring()
            print(f"{Fore.GREEN}监控服务已停止")

    def stop_monitor(self, args):
        """停止监控服务"""
        if self.service:
            self.service.stop_monitoring()
            print(f"{Fore.GREEN}监控服务已停止")
        else:
            print(f"{Fore.YELLOW}监控服务未运行")

    def show_status(self, args):
        """显示监控状态"""
        if not self.init_service():
            return

        status = self.service.get_status()

        print(f"\n{Fore.CYAN}{'='*50}")
        print(f"{Fore.CYAN}代理监控服务状态")
        print(f"{Fore.CYAN}{'='*50}")

        # 服务状态
        running_status = f"{Fore.GREEN}运行中" if status['running'] else f"{Fore.RED}已停止"
        print(f"服务状态: {running_status}")
        print(f"配置的代理数量: {status['total_proxies']}")
        print(f"启用的代理数量: {status['enabled_proxies']}")
        print(f"正在监控的代理: {status['monitored_proxies']}")
        print(f"活跃告警数量: {status['active_alerts']}")

        if status['last_check'] > 0:
            last_check = datetime.fromtimestamp(status['last_check']).strftime('%Y-%m-%d %H:%M:%S')
            print(f"最后检查时间: {last_check}")
        else:
            print(f"最后检查时间: {Fore.YELLOW}无数据")

        # 显示代理详细状态
        summaries = self.service.performance_monitor.get_all_proxies_summary()
        if summaries:
            print(f"\n{Fore.CYAN}代理详细状态:")
            self._display_proxy_table(summaries)

        # 显示活跃告警
        active_alerts = self.service.alert_manager.get_active_alerts()
        if active_alerts:
            print(f"\n{Fore.RED}活跃告警:")
            for alert in active_alerts[:5]:  # 显示前5个告警
                severity_color = {
                    'info': Fore.BLUE,
                    'warning': Fore.YELLOW,
                    'critical': Fore.RED
                }.get(alert['severity'], Fore.WHITE)
                print(f"  {severity_color}• {alert['proxy_name']}: {alert['message']}")

    def _display_proxy_table(self, summaries):
        """显示代理状态表格"""
        headers = ['代理名称', '总请求', '成功率(%)', '平均响应时间(ms)', '状态']
        rows = []

        for summary in summaries:
            success_rate = summary.get('success_rate', 0)
            avg_time = summary.get('avg_response_time', 0)

            # 状态指示器
            if success_rate >= 95 and avg_time < 2000:
                status = f"{Fore.GREEN}🟢 良好"
            elif success_rate >= 80 and avg_time < 5000:
                status = f"{Fore.YELLOW}🟡 警告"
            else:
                status = f"{Fore.RED}🔴 异常"

            row = [
                summary.get('proxy_name', ''),
                summary.get('total_requests', 0),
                f"{success_rate:.1f}",
                f"{avg_time:.0f}",
                status
            ]
            rows.append(row)

        print(tabulate(rows, headers=headers, tablefmt='grid'))

    def test_proxy(self, args):
        """测试指定代理"""
        if not self.init_service():
            return

        proxy_name = args.proxy_name
        print(f"{Fore.CYAN}正在测试代理: {proxy_name}")

        result = self.service.test_proxy(proxy_name)

        if 'error' in result:
            print(f"{Fore.RED}测试失败: {result['error']}")
            return

        test_results = result.get('results', [])
        if not test_results:
            print(f"{Fore.YELLOW}没有测试结果")
            return

        print(f"\n{Fore.GREEN}测试结果:")
        headers = ['URL', '状态', '响应时间(ms)', '状态码', '错误']
        rows = []

        for test_result in test_results:
            status = f"{Fore.GREEN}成功" if test_result.get('success') else f"{Fore.RED}失败"
            row = [
                test_result.get('url', ''),
                status,
                f"{test_result.get('response_time', 0):.0f}" if test_result.get('success') else '-',
                test_result.get('status_code', '') or '-',
                test_result.get('error', '') or '-'
            ]
            rows.append(row)

        print(tabulate(rows, headers=headers, tablefmt='grid'))

    def list_proxies(self, args):
        """列出所有代理"""
        if not self.init_service():
            return

        proxies = self.service.config.get('proxies', [])
        if not proxies:
            print(f"{Fore.YELLOW}没有配置代理")
            return

        print(f"\n{Fore.CYAN}配置的代理列表:")
        headers = ['名称', '类型', '地址', '端口', '状态']
        rows = []

        for proxy in proxies:
            status = f"{Fore.GREEN}启用" if proxy.get('enabled', True) else f"{Fore.RED}禁用"
            row = [
                proxy.get('name', ''),
                proxy.get('type', ''),
                proxy.get('host', ''),
                proxy.get('port', ''),
                status
            ]
            rows.append(row)

        print(tabulate(rows, headers=headers, tablefmt='grid'))

    def add_proxy(self, args):
        """添加新代理"""
        if not self.init_service():
            return

        proxy_config = {
            'name': args.name,
            'type': args.type,
            'host': args.host,
            'port': int(args.port),
            'username': args.username or '',
            'password': args.password or '',
            'enabled': True
        }

        if self.service.add_proxy(proxy_config):
            print(f"{Fore.GREEN}成功添加代理: {args.name}")
        else:
            print(f"{Fore.RED}添加代理失败")

    def remove_proxy(self, args):
        """移除代理"""
        if not self.init_service():
            return

        if self.service.remove_proxy(args.name):
            print(f"{Fore.GREEN}成功移除代理: {args.name}")
        else:
            print(f"{Fore.RED}移除代理失败")

    def show_report(self, args):
        """显示监控报告"""
        if not self.init_service():
            return

        report_type = args.type
        proxy_name = getattr(args, 'proxy_name', None)
        hours = getattr(args, 'hours', 24)

        try:
            if report_type == 'summary':
                report = self.service.report_generator.generate_summary_report('table')
            elif report_type == 'detailed' and proxy_name:
                report = self.service.report_generator.generate_detailed_report(proxy_name, hours)
            elif report_type == 'trend':
                report = self.service.report_generator.generate_performance_trend_report(hours)
            elif report_type == 'alert':
                report = self.service.report_generator.generate_alert_summary_report(hours)
            else:
                print(f"{Fore.RED}无效的报告类型或缺少参数")
                return

            print(report)

        except Exception as e:
            print(f"{Fore.RED}生成报告失败: {e}")

    def export_data(self, args):
        """导出数据"""
        if not self.init_service():
            return

        output_path = args.output
        proxy_name = getattr(args, 'proxy_name', None)
        hours = getattr(args, 'hours', 24)

        try:
            if args.format == 'report':
                self.service.report_generator.export_report(
                    output_path, args.report_type, proxy_name, 'table', hours
                )
            elif args.format == 'csv':
                self.service.data_manager.export_data(output_path, proxy_name, hours)
            else:
                print(f"{Fore.RED}不支持的导出格式: {args.format}")
                return

            print(f"{Fore.GREEN}数据已导出到: {output_path}")

        except Exception as e:
            print(f"{Fore.RED}导出数据失败: {e}")

    def show_alerts(self, args):
        """显示告警信息"""
        if not self.init_service():
            return

        hours = getattr(args, 'hours', 24)
        active_only = getattr(args, 'active', False)

        if active_only:
            alerts = self.service.alert_manager.get_active_alerts()
            print(f"\n{Fore.CYAN}活跃告警:")
        else:
            alerts = self.service.alert_manager.get_alert_history(hours=hours)
            print(f"\n{Fore.CYAN}最近 {hours} 小时的告警:")

        if not alerts:
            print(f"{Fore.GREEN}没有告警")
            return

        for alert in alerts[:20]:  # 显示前20个告警
            timestamp = datetime.fromtimestamp(alert['timestamp']).strftime('%m-%d %H:%M:%S')
            severity_color = {
                'info': Fore.BLUE,
                'warning': Fore.YELLOW,
                'critical': Fore.RED
            }.get(alert['severity'], Fore.WHITE)

            severity_symbol = {
                'info': 'ℹ️',
                'warning': '⚠️',
                'critical': '🚨'
            }.get(alert['severity'], '❓')

            print(f"{timestamp} {severity_color}{severity_symbol} {alert['proxy_name']}: {alert['message']}")

def create_parser():
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(description='代理监控工具', prog='proxy-monitor')

    parser.add_argument('--config', '-c', default='config/config.json',
                       help='配置文件路径 (默认: config/config.json)')

    subparsers = parser.add_subparsers(dest='command', help='可用命令')

    # start 命令
    start_parser = subparsers.add_parser('start', help='启动监控服务')

    # stop 命令
    stop_parser = subparsers.add_parser('stop', help='停止监控服务')

    # status 命令
    status_parser = subparsers.add_parser('status', help='显示监控状态')

    # test 命令
    test_parser = subparsers.add_parser('test', help='测试指定代理')
    test_parser.add_argument('proxy_name', help='代理名称')

    # list 命令
    list_parser = subparsers.add_parser('list', help='列出所有代理')

    # add 命令
    add_parser = subparsers.add_parser('add', help='添加新代理')
    add_parser.add_argument('name', help='代理名称')
    add_parser.add_argument('type', choices=['http', 'https', 'socks4', 'socks5'], help='代理类型')
    add_parser.add_argument('host', help='代理主机地址')
    add_parser.add_argument('port', help='代理端口')
    add_parser.add_argument('--username', help='用户名')
    add_parser.add_argument('--password', help='密码')

    # remove 命令
    remove_parser = subparsers.add_parser('remove', help='移除代理')
    remove_parser.add_argument('name', help='代理名称')

    # report 命令
    report_parser = subparsers.add_parser('report', help='显示监控报告')
    report_parser.add_argument('type', choices=['summary', 'detailed', 'trend', 'alert'],
                              help='报告类型')
    report_parser.add_argument('--proxy-name', help='代理名称 (详细报告需要)')
    report_parser.add_argument('--hours', type=int, default=24, help='时间范围(小时)')

    # export 命令
    export_parser = subparsers.add_parser('export', help='导出数据')
    export_parser.add_argument('format', choices=['csv', 'report'], help='导出格式')
    export_parser.add_argument('output', help='输出文件路径')
    export_parser.add_argument('--proxy-name', help='代理名称')
    export_parser.add_argument('--hours', type=int, default=24, help='时间范围(小时)')
    export_parser.add_argument('--report-type', default='summary',
                              choices=['summary', 'detailed', 'trend', 'alert'],
                              help='报告类型 (format=report时使用)')

    # alerts 命令
    alerts_parser = subparsers.add_parser('alerts', help='显示告警信息')
    alerts_parser.add_argument('--hours', type=int, default=24, help='时间范围(小时)')
    alerts_parser.add_argument('--active', action='store_true', help='只显示活跃告警')

    return parser

def main():
    """主函数"""
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    cli = ProxyMonitorCLI(args.config)

    # 执行对应的命令
    command_map = {
        'start': cli.start_monitor,
        'stop': cli.stop_monitor,
        'status': cli.show_status,
        'test': cli.test_proxy,
        'list': cli.list_proxies,
        'add': cli.add_proxy,
        'remove': cli.remove_proxy,
        'report': cli.show_report,
        'export': cli.export_data,
        'alerts': cli.show_alerts
    }

    if args.command in command_map:
        try:
            command_map[args.command](args)
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}操作已取消")
        except Exception as e:
            print(f"{Fore.RED}执行命令失败: {e}")
    else:
        parser.print_help()

if __name__ == '__main__':
    main()