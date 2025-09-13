#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代理服务器连接测试模块
支持HTTP/HTTPS/SOCKS代理的连接性和性能测试
"""

import time
import requests
import urllib3
from urllib.parse import urlparse
import socket
import socks
from typing import Dict, List, Optional, Tuple
import concurrent.futures
import logging

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class ProxyTester:
    """代理服务器测试类"""

    def __init__(self, timeout: int = 10, retries: int = 3):
        self.timeout = timeout
        self.retries = retries
        self.logger = logging.getLogger(__name__)

    def test_http_proxy(self, proxy_config: Dict, test_url: str) -> Dict:
        """测试HTTP/HTTPS代理"""
        proxy_url = self._build_proxy_url(proxy_config)
        proxies = {
            'http': proxy_url,
            'https': proxy_url
        }

        return self._perform_test(proxies, test_url, proxy_config['name'])

    def test_socks_proxy(self, proxy_config: Dict, test_url: str) -> Dict:
        """测试SOCKS代理"""
        proxy_url = self._build_socks_proxy_url(proxy_config)
        proxies = {
            'http': proxy_url,
            'https': proxy_url
        }

        return self._perform_test(proxies, test_url, proxy_config['name'])

    def _build_proxy_url(self, proxy_config: Dict) -> str:
        """构建HTTP代理URL"""
        host = proxy_config['host']
        port = proxy_config['port']
        username = proxy_config.get('username', '')
        password = proxy_config.get('password', '')

        if username and password:
            return f"http://{username}:{password}@{host}:{port}"
        else:
            return f"http://{host}:{port}"

    def _build_socks_proxy_url(self, proxy_config: Dict) -> str:
        """构建SOCKS代理URL"""
        host = proxy_config['host']
        port = proxy_config['port']
        proxy_type = proxy_config.get('type', 'socks5')

        if proxy_type.lower() == 'socks4':
            return f"socks4://{host}:{port}"
        else:
            return f"socks5://{host}:{port}"

    def _perform_test(self, proxies: Dict, test_url: str, proxy_name: str) -> Dict:
        """执行代理测试"""
        result = {
            'proxy_name': proxy_name,
            'url': test_url,
            'success': False,
            'response_time': 0,
            'status_code': 0,
            'error': None,
            'timestamp': time.time()
        }

        for attempt in range(self.retries):
            try:
                start_time = time.time()

                response = requests.get(
                    test_url,
                    proxies=proxies,
                    timeout=self.timeout,
                    verify=False,
                    headers={'User-Agent': 'ProxyMonitor/1.0'}
                )

                end_time = time.time()

                result.update({
                    'success': True,
                    'response_time': round((end_time - start_time) * 1000, 2),
                    'status_code': response.status_code,
                    'response_size': len(response.content)
                })

                self.logger.debug(f"代理 {proxy_name} 测试成功: {test_url}")
                break

            except requests.exceptions.ProxyError as e:
                result['error'] = f"代理连接错误: {str(e)}"
                self.logger.warning(f"代理 {proxy_name} 连接失败 (尝试 {attempt + 1}/{self.retries}): {e}")

            except requests.exceptions.Timeout as e:
                result['error'] = f"请求超时: {str(e)}"
                self.logger.warning(f"代理 {proxy_name} 超时 (尝试 {attempt + 1}/{self.retries}): {e}")

            except requests.exceptions.ConnectionError as e:
                result['error'] = f"连接错误: {str(e)}"
                self.logger.warning(f"代理 {proxy_name} 连接错误 (尝试 {attempt + 1}/{self.retries}): {e}")

            except Exception as e:
                result['error'] = f"未知错误: {str(e)}"
                self.logger.error(f"代理 {proxy_name} 未知错误 (尝试 {attempt + 1}/{self.retries}): {e}")

            if attempt < self.retries - 1:
                time.sleep(1)  # 重试前等待1秒

        return result

    def test_proxy(self, proxy_config: Dict, test_urls: List[str]) -> List[Dict]:
        """测试单个代理的多个URL"""
        if not proxy_config.get('enabled', True):
            return []

        results = []
        proxy_type = proxy_config.get('type', 'http').lower()

        for url in test_urls:
            if proxy_type in ['http', 'https']:
                result = self.test_http_proxy(proxy_config, url)
            elif proxy_type in ['socks4', 'socks5']:
                result = self.test_socks_proxy(proxy_config, url)
            else:
                result = {
                    'proxy_name': proxy_config['name'],
                    'url': url,
                    'success': False,
                    'response_time': 0,
                    'status_code': 0,
                    'error': f'不支持的代理类型: {proxy_type}',
                    'timestamp': time.time()
                }

            results.append(result)

        return results

    def test_proxies_concurrent(self, proxy_configs: List[Dict],
                               test_urls: List[str],
                               max_workers: int = 5) -> List[Dict]:
        """并发测试多个代理服务器"""
        all_results = []

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = []

            for proxy_config in proxy_configs:
                if proxy_config.get('enabled', True):
                    future = executor.submit(self.test_proxy, proxy_config, test_urls)
                    futures.append(future)

            for future in concurrent.futures.as_completed(futures):
                try:
                    results = future.result()
                    all_results.extend(results)
                except Exception as e:
                    self.logger.error(f"并发测试异常: {e}")

        return all_results

    def check_proxy_connectivity(self, host: str, port: int, timeout: int = 5) -> bool:
        """检查代理服务器基础连接性"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except Exception:
            return False