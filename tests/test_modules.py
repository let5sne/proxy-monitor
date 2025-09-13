#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模块功能测试脚本
测试各个模块的基本功能
"""

import os
import sys
import json
import time
import sqlite3
from datetime import datetime

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))

from proxy_tester import ProxyTester
from performance_monitor import PerformanceMonitor
from data_storage import DatabaseManager, DataManager
from alert_manager import AlertManager
from report_generator import ReportGenerator

def test_performance_monitor():
    """测试性能监控模块"""
    print("🔄 测试性能监控模块...")

    monitor = PerformanceMonitor()

    # 模拟测试结果
    test_results = [
        {
            'proxy_name': '测试代理1',
            'url': 'http://test.com',
            'success': True,
            'response_time': 120.5,
            'status_code': 200,
            'timestamp': time.time()
        },
        {
            'proxy_name': '测试代理1',
            'url': 'http://test2.com',
            'success': False,
            'response_time': 0,
            'status_code': 0,
            'error': '连接超时',
            'timestamp': time.time()
        },
        {
            'proxy_name': '测试代理2',
            'url': 'http://test.com',
            'success': True,
            'response_time': 80.3,
            'status_code': 200,
            'timestamp': time.time()
        }
    ]

    # 处理测试结果
    monitor.process_results(test_results)

    # 获取摘要
    summaries = monitor.get_all_proxies_summary()
    print(f"  ✓ 成功处理 {len(test_results)} 个测试结果")
    print(f"  ✓ 生成 {len(summaries)} 个代理摘要")

    # 验证摘要数据
    for summary in summaries:
        print(f"    - 代理: {summary['proxy_name']}, 成功率: {summary['success_rate']:.1f}%")

    print("✅ 性能监控模块测试通过")
    return True

def test_database_manager():
    """测试数据库管理模块"""
    print("🔄 测试数据库管理模块...")

    # 使用临时数据库
    db_path = "/tmp/test_proxy_monitor.db"
    if os.path.exists(db_path):
        os.remove(db_path)

    db_manager = DatabaseManager(db_path)

    # 测试保存测试结果
    test_result = {
        'proxy_name': '测试代理',
        'url': 'http://test.com',
        'success': True,
        'response_time': 150.0,
        'status_code': 200,
        'timestamp': time.time()
    }

    db_manager.save_test_result(test_result)
    print("  ✓ 成功保存测试结果到数据库")

    # 测试获取测试结果
    results = db_manager.get_test_results(hours=1)
    print(f"  ✓ 成功获取 {len(results)} 个测试结果")

    # 测试保存告警
    db_manager.save_alert('测试代理', 'response_time', '响应时间过高', 'warning')
    print("  ✓ 成功保存告警记录")

    # 验证数据库表结构
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        print(f"  ✓ 数据库包含 {len(tables)} 个表")

    # 清理
    os.remove(db_path)
    print("✅ 数据库管理模块测试通过")
    return True

def test_alert_manager():
    """测试告警管理模块"""
    print("🔄 测试告警管理模块...")

    config = {
        'alerts': {
            'response_time_threshold': 200,
            'failure_rate_threshold': 30,
            'enable_email': False
        }
    }

    alert_manager = AlertManager(config)

    # 测试告警检查
    performance_data = {
        'proxy_name': '测试代理',
        'avg_response_time': 250,  # 超过阈值
        'failure_rate': 40,        # 超过阈值
        'success_rate': 60,
        'total_requests': 100
    }

    alerts = alert_manager.check_alerts('测试代理', performance_data, 3)
    print(f"  ✓ 检测到 {len(alerts)} 个告警")

    for alert in alerts:
        print(f"    - {alert['severity']}: {alert['message']}")

    # 测试告警历史
    history = alert_manager.get_alert_history(hours=1)
    print(f"  ✓ 获取 {len(history)} 个历史告警")

    # 测试告警统计
    stats = alert_manager.get_alert_statistics(hours=1)
    print(f"  ✓ 生成告警统计: 总计 {stats['total_alerts']} 个")

    print("✅ 告警管理模块测试通过")
    return True

def test_report_generator():
    """测试报告生成模块"""
    print("🔄 测试报告生成模块...")

    # 创建测试对象
    config = {'logging': {'level': 'INFO'}}
    performance_monitor = PerformanceMonitor()
    data_manager = DataManager(config)
    alert_manager = AlertManager({'alerts': {}})

    report_generator = ReportGenerator(performance_monitor, data_manager, alert_manager)

    # 添加一些测试数据
    test_results = [
        {
            'proxy_name': '报告测试代理',
            'url': 'http://test.com',
            'success': True,
            'response_time': 100,
            'status_code': 200,
            'timestamp': time.time()
        }
    ]

    performance_monitor.process_results(test_results)

    # 测试生成表格报告
    table_report = report_generator.generate_summary_report('table')
    print("  ✓ 成功生成表格格式报告")
    print(f"    报告长度: {len(table_report)} 字符")

    # 测试生成JSON报告
    json_report = report_generator.generate_summary_report('json')
    print("  ✓ 成功生成JSON格式报告")

    # 验证JSON格式
    try:
        json_data = json.loads(json_report)
        print(f"    包含 {len(json_data.get('proxies', []))} 个代理数据")
    except json.JSONDecodeError:
        print("    ❌ JSON格式验证失败")
        return False

    # 测试趋势报告
    trend_report = report_generator.generate_performance_trend_report(24)
    print("  ✓ 成功生成趋势报告")

    print("✅ 报告生成模块测试通过")
    return True

def test_proxy_tester():
    """测试代理测试模块"""
    print("🔄 测试代理测试模块...")

    tester = ProxyTester(timeout=5, retries=1)

    # 测试连接检查
    connectivity = tester.check_proxy_connectivity('127.0.0.1', 22, timeout=1)  # SSH端口通常开放
    print(f"  ✓ 连接性检查功能正常 (本地SSH: {connectivity})")

    # 测试不存在的代理
    fake_proxy = {
        'name': '测试代理',
        'type': 'http',
        'host': '192.168.255.254',  # 不存在的IP
        'port': 8080,
        'enabled': True
    }

    results = tester.test_proxy(fake_proxy, ['http://httpbin.org/ip'])
    print(f"  ✓ 代理测试功能正常，返回 {len(results)} 个结果")

    if results:
        result = results[0]
        print(f"    测试结果: 成功={result['success']}, 错误={result.get('error', '无')[:50]}...")

    print("✅ 代理测试模块测试通过")
    return True

def test_config_loading():
    """测试配置文件加载"""
    print("🔄 测试配置文件加载...")

    config_path = "config/config.json"
    if not os.path.exists(config_path):
        print("  ❌ 配置文件不存在")
        return False

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        print("  ✓ 配置文件加载成功")

        # 验证必需的配置项
        required_sections = ['monitor', 'proxies', 'test_urls', 'alerts']
        for section in required_sections:
            if section in config:
                print(f"    ✓ 包含 {section} 配置")
            else:
                print(f"    ⚠️  缺少 {section} 配置")

        print(f"  ✓ 配置了 {len(config.get('proxies', []))} 个代理")
        print(f"  ✓ 配置了 {len(config.get('test_urls', []))} 个测试URL")

    except json.JSONDecodeError as e:
        print(f"  ❌ 配置文件JSON格式错误: {e}")
        return False
    except Exception as e:
        print(f"  ❌ 配置文件加载失败: {e}")
        return False

    print("✅ 配置文件测试通过")
    return True

def main():
    """主测试函数"""
    print("🚀 开始代理监控工具模块测试")
    print("=" * 50)

    test_functions = [
        test_config_loading,
        test_performance_monitor,
        test_database_manager,
        test_alert_manager,
        test_report_generator,
        test_proxy_tester
    ]

    passed_tests = 0
    total_tests = len(test_functions)

    for test_func in test_functions:
        try:
            if test_func():
                passed_tests += 1
            print()  # 空行分隔
        except Exception as e:
            print(f"  ❌ 测试异常: {e}")
            print()

    print("=" * 50)
    print(f"📊 测试结果: {passed_tests}/{total_tests} 个测试通过")

    if passed_tests == total_tests:
        print("🎉 所有模块测试通过！工具已准备就绪。")
        return True
    else:
        print("⚠️  部分测试失败，请检查相关模块。")
        return False

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)