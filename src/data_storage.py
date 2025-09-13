#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据存储和日志管理模块
负责监控数据的持久化存储和日志记录
"""

import os
import json
import sqlite3
import logging
import logging.handlers
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import csv
from pathlib import Path


class DatabaseManager:
    """数据库管理器"""

    def __init__(self, db_path: str = "data/proxy_monitor.db"):
        self.db_path = db_path
        self.ensure_directory()
        self.init_database()

    def ensure_directory(self):
        """确保数据库目录存在"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

    def init_database(self):
        """初始化数据库表结构"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # 创建测试结果表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS test_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    proxy_name TEXT NOT NULL,
                    url TEXT NOT NULL,
                    success BOOLEAN NOT NULL,
                    response_time REAL,
                    status_code INTEGER,
                    response_size INTEGER,
                    error TEXT,
                    timestamp REAL NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 创建代理配置表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS proxy_configs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    type TEXT NOT NULL,
                    host TEXT NOT NULL,
                    port INTEGER NOT NULL,
                    username TEXT,
                    password TEXT,
                    enabled BOOLEAN DEFAULT TRUE,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 创建性能摘要表（每小时汇总）
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS performance_summary (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    proxy_name TEXT NOT NULL,
                    hour_timestamp TEXT NOT NULL,
                    total_requests INTEGER,
                    success_count INTEGER,
                    failure_count INTEGER,
                    avg_response_time REAL,
                    min_response_time REAL,
                    max_response_time REAL,
                    p95_response_time REAL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(proxy_name, hour_timestamp)
                )
            ''')

            # 创建告警记录表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    proxy_name TEXT NOT NULL,
                    alert_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    severity TEXT DEFAULT 'warning',
                    resolved BOOLEAN DEFAULT FALSE,
                    timestamp REAL NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 创建索引
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_test_results_proxy_time ON test_results(proxy_name, timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_test_results_timestamp ON test_results(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_proxy_time ON alerts(proxy_name, timestamp)')

            conn.commit()

    def save_test_result(self, result: Dict):
        """保存单个测试结果"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO test_results
                (proxy_name, url, success, response_time, status_code, response_size, error, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                result.get('proxy_name'),
                result.get('url'),
                result.get('success', False),
                result.get('response_time'),
                result.get('status_code'),
                result.get('response_size'),
                result.get('error'),
                result.get('timestamp')
            ))
            conn.commit()

    def save_test_results_batch(self, results: List[Dict]):
        """批量保存测试结果"""
        if not results:
            return

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            data = []
            for result in results:
                data.append((
                    result.get('proxy_name'),
                    result.get('url'),
                    result.get('success', False),
                    result.get('response_time'),
                    result.get('status_code'),
                    result.get('response_size'),
                    result.get('error'),
                    result.get('timestamp')
                ))

            cursor.executemany('''
                INSERT INTO test_results
                (proxy_name, url, success, response_time, status_code, response_size, error, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', data)
            conn.commit()

    def get_test_results(self, proxy_name: str = None, hours: int = 24) -> List[Dict]:
        """获取测试结果"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cutoff_time = datetime.now().timestamp() - (hours * 3600)

            if proxy_name:
                cursor.execute('''
                    SELECT * FROM test_results
                    WHERE proxy_name = ? AND timestamp > ?
                    ORDER BY timestamp DESC
                ''', (proxy_name, cutoff_time))
            else:
                cursor.execute('''
                    SELECT * FROM test_results
                    WHERE timestamp > ?
                    ORDER BY timestamp DESC
                ''', (cutoff_time,))

            columns = ['id', 'proxy_name', 'url', 'success', 'response_time',
                      'status_code', 'response_size', 'error', 'timestamp', 'created_at']

            results = []
            for row in cursor.fetchall():
                result = dict(zip(columns, row))
                results.append(result)

            return results

    def save_performance_summary(self, proxy_name: str, summary_data: Dict):
        """保存性能摘要数据"""
        hour_timestamp = datetime.now().strftime('%Y-%m-%d %H:00:00')

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO performance_summary
                (proxy_name, hour_timestamp, total_requests, success_count, failure_count,
                 avg_response_time, min_response_time, max_response_time, p95_response_time)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                proxy_name,
                hour_timestamp,
                summary_data.get('total_requests', 0),
                summary_data.get('success_count', 0),
                summary_data.get('failure_count', 0),
                summary_data.get('avg_response_time', 0),
                summary_data.get('min_response_time', 0),
                summary_data.get('max_response_time', 0),
                summary_data.get('p95_response_time', 0)
            ))
            conn.commit()

    def save_alert(self, proxy_name: str, alert_type: str, message: str, severity: str = 'warning'):
        """保存告警记录"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO alerts (proxy_name, alert_type, message, severity, timestamp)
                VALUES (?, ?, ?, ?, ?)
            ''', (proxy_name, alert_type, message, severity, datetime.now().timestamp()))
            conn.commit()

    def cleanup_old_data(self, days: int = 30):
        """清理旧数据"""
        cutoff_time = datetime.now().timestamp() - (days * 24 * 3600)

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # 清理旧的测试结果
            cursor.execute('DELETE FROM test_results WHERE timestamp < ?', (cutoff_time,))

            # 清理旧的告警记录
            cursor.execute('DELETE FROM alerts WHERE timestamp < ?', (cutoff_time,))

            conn.commit()

    def export_to_csv(self, output_path: str, proxy_name: str = None, hours: int = 24):
        """导出数据到CSV文件"""
        results = self.get_test_results(proxy_name, hours)

        with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
            if results:
                fieldnames = results[0].keys()
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(results)


class LogManager:
    """日志管理器"""

    def __init__(self, log_dir: str = "logs", log_level: str = "INFO",
                 max_file_size: str = "10MB", backup_count: int = 5):
        self.log_dir = log_dir
        self.log_level = getattr(logging, log_level.upper(), logging.INFO)
        self.max_file_size = self._parse_file_size(max_file_size)
        self.backup_count = backup_count

        self.ensure_log_directory()
        self.setup_loggers()

    def ensure_log_directory(self):
        """确保日志目录存在"""
        os.makedirs(self.log_dir, exist_ok=True)

    def _parse_file_size(self, size_str: str) -> int:
        """解析文件大小字符串"""
        size_str = size_str.upper()
        if size_str.endswith('MB'):
            return int(size_str[:-2]) * 1024 * 1024
        elif size_str.endswith('KB'):
            return int(size_str[:-2]) * 1024
        else:
            return int(size_str)

    def setup_loggers(self):
        """设置日志记录器"""
        # 主日志记录器
        main_logger = logging.getLogger()
        main_logger.setLevel(self.log_level)

        # 清除现有的处理器
        main_logger.handlers.clear()

        # 文件处理器
        file_handler = logging.handlers.RotatingFileHandler(
            os.path.join(self.log_dir, 'proxy_monitor.log'),
            maxBytes=self.max_file_size,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(file_formatter)
        main_logger.addHandler(file_handler)

        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        main_logger.addHandler(console_handler)

        # 错误日志文件
        error_handler = logging.handlers.RotatingFileHandler(
            os.path.join(self.log_dir, 'errors.log'),
            maxBytes=self.max_file_size,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(file_formatter)
        main_logger.addHandler(error_handler)

        # 性能日志文件
        perf_logger = logging.getLogger('performance')
        perf_handler = logging.handlers.RotatingFileHandler(
            os.path.join(self.log_dir, 'performance.log'),
            maxBytes=self.max_file_size,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        perf_handler.setFormatter(file_formatter)
        perf_logger.addHandler(perf_handler)
        perf_logger.propagate = False

    def log_test_result(self, result: Dict):
        """记录测试结果日志"""
        logger = logging.getLogger('proxy_monitor')
        proxy_name = result.get('proxy_name', 'Unknown')
        url = result.get('url', 'Unknown')
        success = result.get('success', False)
        response_time = result.get('response_time', 0)

        if success:
            logger.info(f"代理 {proxy_name} 测试成功: {url} - 响应时间: {response_time}ms")
        else:
            error = result.get('error', 'Unknown error')
            logger.warning(f"代理 {proxy_name} 测试失败: {url} - 错误: {error}")

    def log_performance_summary(self, proxy_name: str, summary: Dict):
        """记录性能摘要日志"""
        perf_logger = logging.getLogger('performance')
        perf_logger.info(f"代理 {proxy_name} 性能摘要: "
                        f"总请求: {summary.get('total_requests', 0)}, "
                        f"成功率: {summary.get('success_rate', 0)}%, "
                        f"平均响应时间: {summary.get('avg_response_time', 0)}ms")

    def log_alert(self, proxy_name: str, message: str, severity: str = 'warning'):
        """记录告警日志"""
        logger = logging.getLogger('proxy_monitor')
        if severity == 'critical':
            logger.error(f"【严重告警】代理 {proxy_name}: {message}")
        elif severity == 'warning':
            logger.warning(f"【告警】代理 {proxy_name}: {message}")
        else:
            logger.info(f"【通知】代理 {proxy_name}: {message}")


class DataManager:
    """数据管理器 - 统一管理数据库和日志"""

    def __init__(self, config: Dict):
        self.config = config
        self.db_manager = DatabaseManager()

        logging_config = config.get('logging', {})
        self.log_manager = LogManager(
            log_level=logging_config.get('level', 'INFO'),
            max_file_size=logging_config.get('max_file_size', '10MB'),
            backup_count=logging_config.get('backup_count', 5)
        )

        self.logger = logging.getLogger(__name__)

    def save_test_results(self, results: List[Dict]):
        """保存测试结果（数据库 + 日志）"""
        if not results:
            return

        # 保存到数据库
        self.db_manager.save_test_results_batch(results)

        # 记录日志
        for result in results:
            self.log_manager.log_test_result(result)

    def save_performance_data(self, proxy_name: str, summary: Dict):
        """保存性能数据"""
        self.db_manager.save_performance_summary(proxy_name, summary)
        self.log_manager.log_performance_summary(proxy_name, summary)

    def save_alert(self, proxy_name: str, alert_type: str, message: str, severity: str = 'warning'):
        """保存告警"""
        self.db_manager.save_alert(proxy_name, alert_type, message, severity)
        self.log_manager.log_alert(proxy_name, message, severity)

    def export_data(self, output_path: str, proxy_name: str = None, hours: int = 24):
        """导出数据"""
        self.db_manager.export_to_csv(output_path, proxy_name, hours)
        self.logger.info(f"数据已导出到: {output_path}")

    def cleanup_old_data(self, days: int = 30):
        """清理旧数据"""
        self.db_manager.cleanup_old_data(days)
        self.logger.info(f"已清理 {days} 天前的旧数据")

    def get_test_results(self, proxy_name: str = None, hours: int = 24) -> List[Dict]:
        """获取测试结果"""
        return self.db_manager.get_test_results(proxy_name, hours)