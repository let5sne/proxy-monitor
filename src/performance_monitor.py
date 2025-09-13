#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
性能监控指标收集模块
收集和分析代理服务器的性能指标
"""

import time
import statistics
from typing import Dict, List, Optional, Tuple
from collections import defaultdict, deque
from datetime import datetime, timedelta
import json
import logging


class PerformanceMetrics:
    """性能指标数据类"""

    def __init__(self):
        self.response_times = []
        self.success_count = 0
        self.failure_count = 0
        self.total_requests = 0
        self.last_check_time = None
        self.status_codes = defaultdict(int)
        self.errors = defaultdict(int)

    def add_result(self, result: Dict):
        """添加测试结果到指标"""
        self.total_requests += 1
        self.last_check_time = result.get('timestamp', time.time())

        if result.get('success', False):
            self.success_count += 1
            self.response_times.append(result.get('response_time', 0))
            status_code = result.get('status_code', 0)
            if status_code:
                self.status_codes[status_code] += 1
        else:
            self.failure_count += 1
            error = result.get('error', 'Unknown error')
            self.errors[error] += 1

    def get_success_rate(self) -> float:
        """获取成功率"""
        if self.total_requests == 0:
            return 0.0
        return (self.success_count / self.total_requests) * 100

    def get_failure_rate(self) -> float:
        """获取失败率"""
        return 100 - self.get_success_rate()

    def get_average_response_time(self) -> float:
        """获取平均响应时间"""
        if not self.response_times:
            return 0.0
        return statistics.mean(self.response_times)

    def get_median_response_time(self) -> float:
        """获取响应时间中位数"""
        if not self.response_times:
            return 0.0
        return statistics.median(self.response_times)

    def get_min_response_time(self) -> float:
        """获取最小响应时间"""
        if not self.response_times:
            return 0.0
        return min(self.response_times)

    def get_max_response_time(self) -> float:
        """获取最大响应时间"""
        if not self.response_times:
            return 0.0
        return max(self.response_times)

    def get_percentile_response_time(self, percentile: float = 95) -> float:
        """获取指定百分位数的响应时间"""
        if not self.response_times:
            return 0.0
        sorted_times = sorted(self.response_times)
        index = int((percentile / 100) * len(sorted_times))
        return sorted_times[min(index, len(sorted_times) - 1)]


class PerformanceMonitor:
    """性能监控器"""

    def __init__(self, history_size: int = 1000):
        self.history_size = history_size
        self.proxy_metrics = defaultdict(lambda: PerformanceMetrics())
        self.historical_data = defaultdict(lambda: deque(maxlen=history_size))
        self.url_metrics = defaultdict(lambda: defaultdict(lambda: PerformanceMetrics()))
        self.logger = logging.getLogger(__name__)

    def process_results(self, results: List[Dict]):
        """处理测试结果并更新指标"""
        for result in results:
            proxy_name = result.get('proxy_name', 'unknown')
            test_url = result.get('url', 'unknown')

            # 更新代理级别的指标
            self.proxy_metrics[proxy_name].add_result(result)

            # 更新URL级别的指标
            self.url_metrics[proxy_name][test_url].add_result(result)

            # 保存到历史数据
            self.historical_data[proxy_name].append({
                'timestamp': result.get('timestamp', time.time()),
                'url': test_url,
                'success': result.get('success', False),
                'response_time': result.get('response_time', 0),
                'status_code': result.get('status_code', 0),
                'error': result.get('error')
            })

    def get_proxy_summary(self, proxy_name: str) -> Dict:
        """获取指定代理的性能摘要"""
        if proxy_name not in self.proxy_metrics:
            return {}

        metrics = self.proxy_metrics[proxy_name]
        return {
            'proxy_name': proxy_name,
            'total_requests': metrics.total_requests,
            'success_count': metrics.success_count,
            'failure_count': metrics.failure_count,
            'success_rate': round(metrics.get_success_rate(), 2),
            'failure_rate': round(metrics.get_failure_rate(), 2),
            'avg_response_time': round(metrics.get_average_response_time(), 2),
            'median_response_time': round(metrics.get_median_response_time(), 2),
            'min_response_time': round(metrics.get_min_response_time(), 2),
            'max_response_time': round(metrics.get_max_response_time(), 2),
            'p95_response_time': round(metrics.get_percentile_response_time(95), 2),
            'last_check_time': metrics.last_check_time,
            'status_codes': dict(metrics.status_codes),
            'common_errors': dict(metrics.errors)
        }

    def get_all_proxies_summary(self) -> List[Dict]:
        """获取所有代理的性能摘要"""
        summaries = []
        for proxy_name in self.proxy_metrics.keys():
            summary = self.get_proxy_summary(proxy_name)
            summaries.append(summary)
        return summaries

    def get_url_performance(self, proxy_name: str, test_url: str) -> Dict:
        """获取指定代理和URL的性能指标"""
        if proxy_name not in self.url_metrics:
            return {}
        if test_url not in self.url_metrics[proxy_name]:
            return {}

        metrics = self.url_metrics[proxy_name][test_url]
        return {
            'proxy_name': proxy_name,
            'url': test_url,
            'total_requests': metrics.total_requests,
            'success_rate': round(metrics.get_success_rate(), 2),
            'avg_response_time': round(metrics.get_average_response_time(), 2),
            'median_response_time': round(metrics.get_median_response_time(), 2),
            'p95_response_time': round(metrics.get_percentile_response_time(95), 2)
        }

    def get_recent_history(self, proxy_name: str, minutes: int = 60) -> List[Dict]:
        """获取指定时间内的历史数据"""
        if proxy_name not in self.historical_data:
            return []

        cutoff_time = time.time() - (minutes * 60)
        recent_data = []

        for record in self.historical_data[proxy_name]:
            if record['timestamp'] >= cutoff_time:
                recent_data.append(record)

        return recent_data

    def detect_performance_issues(self, proxy_name: str,
                                 response_time_threshold: float = 5000,
                                 failure_rate_threshold: float = 20) -> List[str]:
        """检测性能问题"""
        issues = []
        summary = self.get_proxy_summary(proxy_name)

        if not summary:
            return ["无法获取性能数据"]

        # 检查响应时间
        if summary['avg_response_time'] > response_time_threshold:
            issues.append(f"平均响应时间过高: {summary['avg_response_time']}ms "
                         f"(阈值: {response_time_threshold}ms)")

        # 检查失败率
        if summary['failure_rate'] > failure_rate_threshold:
            issues.append(f"失败率过高: {summary['failure_rate']}% "
                         f"(阈值: {failure_rate_threshold}%)")

        # 检查连续失败
        recent_failures = self._check_recent_failures(proxy_name, 10)
        if recent_failures >= 5:
            issues.append(f"最近{recent_failures}次连续失败")

        # 检查响应时间波动
        if summary['max_response_time'] > 0 and summary['min_response_time'] > 0:
            time_variance = summary['max_response_time'] - summary['min_response_time']
            if time_variance > 10000:  # 10秒的波动
                issues.append(f"响应时间波动较大: {time_variance}ms")

        return issues

    def _check_recent_failures(self, proxy_name: str, count: int = 10) -> int:
        """检查最近的连续失败次数"""
        if proxy_name not in self.historical_data:
            return 0

        recent_records = list(self.historical_data[proxy_name])[-count:]
        consecutive_failures = 0

        for record in reversed(recent_records):
            if not record['success']:
                consecutive_failures += 1
            else:
                break

        return consecutive_failures

    def export_metrics(self, proxy_name: str = None) -> Dict:
        """导出性能指标数据"""
        export_data = {
            'timestamp': time.time(),
            'export_time': datetime.now().isoformat(),
            'proxies': {}
        }

        if proxy_name:
            if proxy_name in self.proxy_metrics:
                export_data['proxies'][proxy_name] = self.get_proxy_summary(proxy_name)
        else:
            for name in self.proxy_metrics.keys():
                export_data['proxies'][name] = self.get_proxy_summary(name)

        return export_data

    def clear_metrics(self, proxy_name: str = None):
        """清除指标数据"""
        if proxy_name:
            if proxy_name in self.proxy_metrics:
                del self.proxy_metrics[proxy_name]
            if proxy_name in self.historical_data:
                self.historical_data[proxy_name].clear()
            if proxy_name in self.url_metrics:
                del self.url_metrics[proxy_name]
        else:
            self.proxy_metrics.clear()
            self.historical_data.clear()
            self.url_metrics.clear()

    def get_top_performing_proxies(self, limit: int = 5) -> List[Dict]:
        """获取性能最佳的代理列表"""
        summaries = self.get_all_proxies_summary()

        # 根据成功率和平均响应时间排序
        summaries.sort(key=lambda x: (
            -x.get('success_rate', 0),  # 成功率高的优先
            x.get('avg_response_time', float('inf'))  # 响应时间低的优先
        ))

        return summaries[:limit]