#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代理监控主程序
整合所有模块，提供统一的监控服务
"""

import os
import sys
import json
import time
import signal
import schedule
from threading import Thread, Event
from typing import Dict, List, Optional
import logging

# 添加src目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from proxy_tester import ProxyTester
from performance_monitor import PerformanceMonitor
from data_storage import DataManager
from alert_manager import AlertManager
from report_generator import ReportGenerator


class ProxyMonitorService:
    """代理监控服务"""

    def __init__(self, config_path: str = "config/config.json"):
        self.config_path = config_path
        self.config = self._load_config()

        # 初始化各个模块
        self.proxy_tester = ProxyTester(
            timeout=self.config['monitor'].get('timeout', 10),
            retries=self.config['monitor'].get('retries', 3)
        )

        self.performance_monitor = PerformanceMonitor()
        self.data_manager = DataManager(self.config)
        self.alert_manager = AlertManager(self.config)
        self.report_generator = ReportGenerator(
            self.performance_monitor,
            self.data_manager,
            self.alert_manager
        )

        # 控制变量
        self.running = False
        self.stop_event = Event()
        self.monitor_thread = None

        # 设置日志
        self.logger = logging.getLogger(__name__)

    def _load_config(self) -> Dict:
        """加载配置文件"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            return config
        except FileNotFoundError:
            print(f"配置文件未找到: {self.config_path}")
            sys.exit(1)
        except json.JSONDecodeError as e:
            print(f"配置文件格式错误: {e}")
            sys.exit(1)

    def start_monitoring(self):
        """开始监控"""
        if self.running:
            self.logger.warning("监控服务已经在运行中")
            return

        self.running = True
        self.stop_event.clear()

        # 启动监控线程
        self.monitor_thread = Thread(target=self._monitoring_loop, daemon=True)
        self.monitor_thread.start()

        # 设置定时任务
        self._setup_scheduled_tasks()

        self.logger.info("代理监控服务已启动")

    def stop_monitoring(self):
        """停止监控"""
        if not self.running:
            return

        self.running = False
        self.stop_event.set()

        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5)

        self.logger.info("代理监控服务已停止")

    def _monitoring_loop(self):
        """监控循环"""
        interval = self.config['monitor'].get('interval', 30)
        max_workers = self.config['monitor'].get('concurrent_checks', 5)

        while self.running and not self.stop_event.is_set():
            try:
                start_time = time.time()

                # 执行监控检查
                self._perform_monitoring_check(max_workers)

                # 计算睡眠时间
                elapsed = time.time() - start_time
                sleep_time = max(0, interval - elapsed)

                if sleep_time > 0:
                    self.stop_event.wait(sleep_time)

            except Exception as e:
                self.logger.error(f"监控循环异常: {e}")
                self.stop_event.wait(10)  # 出错后等待10秒再继续

    def _perform_monitoring_check(self, max_workers: int):
        """执行一次监控检查"""
        proxies = [p for p in self.config.get('proxies', []) if p.get('enabled', True)]
        test_urls = self.config.get('test_urls', [])

        if not proxies:
            self.logger.warning("没有启用的代理服务器")
            return

        if not test_urls:
            self.logger.warning("没有配置测试URL")
            return

        # 执行代理测试
        results = self.proxy_tester.test_proxies_concurrent(
            proxies, test_urls, max_workers
        )

        if not results:
            self.logger.warning("没有获取到测试结果")
            return

        # 更新性能监控数据
        self.performance_monitor.process_results(results)

        # 保存测试结果
        self.data_manager.save_test_results(results)

        # 检查告警
        self._check_alerts(results)

        self.logger.info(f"完成一轮监控检查，共 {len(results)} 个测试结果")

    def _check_alerts(self, results: List[Dict]):
        """检查并处理告警"""
        # 按代理分组结果
        proxy_results = {}
        for result in results:
            proxy_name = result.get('proxy_name')
            if proxy_name not in proxy_results:
                proxy_results[proxy_name] = []
            proxy_results[proxy_name].append(result)

        # 检查每个代理的告警
        for proxy_name, proxy_test_results in proxy_results.items():
            # 获取性能摘要
            summary = self.performance_monitor.get_proxy_summary(proxy_name)
            if not summary:
                continue

            # 检查连续失败次数
            recent_failures = self.performance_monitor._check_recent_failures(proxy_name, 10)

            # 生成告警
            alerts = self.alert_manager.check_alerts(proxy_name, summary, recent_failures)

            # 处理告警
            for alert in alerts:
                # 保存告警到数据库
                self.data_manager.save_alert(
                    alert['proxy_name'],
                    alert['alert_type'],
                    alert['message'],
                    alert['severity']
                )

                # 发送邮件告警
                if self.config.get('alerts', {}).get('enable_email', False):
                    self.alert_manager.send_email_alert(alert)

    def _setup_scheduled_tasks(self):
        """设置定时任务"""
        # 每小时生成性能摘要
        schedule.every().hour.do(self._hourly_summary)

        # 每天清理旧数据
        schedule.every().day.at("02:00").do(self._daily_cleanup)

        # 每天生成报告
        schedule.every().day.at("08:00").do(self._daily_report)

        # 启动定时任务调度线程
        schedule_thread = Thread(target=self._run_scheduled_tasks, daemon=True)
        schedule_thread.start()

    def _run_scheduled_tasks(self):
        """运行定时任务"""
        while self.running:
            schedule.run_pending()
            time.sleep(60)  # 每分钟检查一次

    def _hourly_summary(self):
        """每小时性能摘要"""
        try:
            summaries = self.performance_monitor.get_all_proxies_summary()
            for summary in summaries:
                self.data_manager.save_performance_data(
                    summary['proxy_name'], summary
                )
            self.logger.info("已保存每小时性能摘要")
        except Exception as e:
            self.logger.error(f"生成每小时摘要失败: {e}")

    def _daily_cleanup(self):
        """每日数据清理"""
        try:
            self.data_manager.cleanup_old_data(30)  # 清理30天前的数据
            self.logger.info("已完成每日数据清理")
        except Exception as e:
            self.logger.error(f"每日数据清理失败: {e}")

    def _daily_report(self):
        """每日报告生成"""
        try:
            self.report_generator.schedule_daily_report()
            self.logger.info("已生成每日报告")
        except Exception as e:
            self.logger.error(f"生成每日报告失败: {e}")

    def get_status(self) -> Dict:
        """获取监控服务状态"""
        summaries = self.performance_monitor.get_all_proxies_summary()
        active_alerts = self.alert_manager.get_active_alerts()

        return {
            'running': self.running,
            'total_proxies': len(self.config.get('proxies', [])),
            'enabled_proxies': len([p for p in self.config.get('proxies', [])
                                  if p.get('enabled', True)]),
            'active_alerts': len(active_alerts),
            'monitored_proxies': len(summaries),
            'last_check': max([s.get('last_check_time', 0) for s in summaries] + [0])
        }

    def test_proxy(self, proxy_name: str) -> Dict:
        """手动测试指定代理"""
        proxy_config = None
        for proxy in self.config.get('proxies', []):
            if proxy.get('name') == proxy_name:
                proxy_config = proxy
                break

        if not proxy_config:
            return {'error': f'未找到代理: {proxy_name}'}

        test_urls = self.config.get('test_urls', [])
        if not test_urls:
            return {'error': '没有配置测试URL'}

        results = self.proxy_tester.test_proxy(proxy_config, test_urls)
        return {'results': results}

    def add_proxy(self, proxy_config: Dict) -> bool:
        """添加新代理"""
        try:
            # 验证代理配置
            required_fields = ['name', 'type', 'host', 'port']
            for field in required_fields:
                if field not in proxy_config:
                    raise ValueError(f'缺少必需字段: {field}')

            # 检查名称是否重复
            for proxy in self.config.get('proxies', []):
                if proxy.get('name') == proxy_config['name']:
                    raise ValueError(f'代理名称已存在: {proxy_config["name"]}')

            # 添加到配置
            self.config.setdefault('proxies', []).append(proxy_config)

            # 保存配置文件
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)

            self.logger.info(f"已添加新代理: {proxy_config['name']}")
            return True

        except Exception as e:
            self.logger.error(f"添加代理失败: {e}")
            return False

    def remove_proxy(self, proxy_name: str) -> bool:
        """移除代理"""
        try:
            proxies = self.config.get('proxies', [])
            original_count = len(proxies)

            # 过滤掉指定的代理
            self.config['proxies'] = [p for p in proxies if p.get('name') != proxy_name]

            if len(self.config['proxies']) == original_count:
                raise ValueError(f'未找到代理: {proxy_name}')

            # 保存配置文件
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)

            self.logger.info(f"已移除代理: {proxy_name}")
            return True

        except Exception as e:
            self.logger.error(f"移除代理失败: {e}")
            return False

    def reload_config(self):
        """重新加载配置"""
        try:
            self.config = self._load_config()
            self.logger.info("配置已重新加载")
            return True
        except Exception as e:
            self.logger.error(f"重新加载配置失败: {e}")
            return False


def signal_handler(signum, frame):
    """信号处理器"""
    print("\n接收到停止信号，正在关闭服务...")
    if hasattr(signal_handler, 'service'):
        signal_handler.service.stop_monitoring()
    sys.exit(0)


def main():
    """主函数"""
    # 设置信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # 创建监控服务
    service = ProxyMonitorService()
    signal_handler.service = service

    print("启动代理监控服务...")
    service.start_monitoring()

    try:
        # 保持主线程运行
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n正在关闭服务...")
        service.stop_monitoring()


if __name__ == '__main__':
    main()