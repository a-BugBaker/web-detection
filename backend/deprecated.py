
import psutil  # process and system utilities
import time
import datetime
import statistics
import subprocess
import re
import platform
import urllib.request
import concurrent.futures
import io
import socket
import http.client
from urllib.parse import urlparse
from collections import deque
from config import MONITOR_CONFIG, SPEEDTEST_CONFIG
from database import get_db_connection




def stream_download_speed(self, chunk_size=None, target_size=None):
    """迭代方式提供下载进度，方便 SSE 实时推送"""
    if chunk_size is None:
        chunk_size = self.test_chunk_size
    if target_size is None:
        target_size = self.test_download_target_size
        
    downloaded_bytes = 0
    
    download_url = self._primary_download_url()

    # 先验证 DNS 可达性
    host = self.speedtest_server['host']
    if not self._resolve_hostname(host, retries=2):
        yield {
            'stage': 'download_error',
            'error': f'无法解析主机: {host}',
            'server': self.speedtest_server['name'],
            'progress': 0.0
        }
        return

    yield {
        'stage': 'download_start',
        'server': self.speedtest_server['name'],
        'progress': 0.0
    }


    start_time = time.time()
    try:
        with urllib.request.urlopen(download_url, timeout=self.test_download_timeout) as response:
            while downloaded_bytes < target_size:
                bytes_to_read = min(chunk_size, target_size - downloaded_bytes)
                chunk = response.read(bytes_to_read)
                if not chunk:
                    break

                downloaded_bytes += len(chunk)
                elapsed = time.time() - start_time
                percent = min(downloaded_bytes / target_size * 100, 100)
                instant_speed = 0
                if elapsed > 0:
                    instant_speed = (downloaded_bytes * 8) / (elapsed * 1_000_000)

                yield {
                    'stage': 'download_progress',
                    'progress': round(percent, 2),
                    'instant_speed': round(instant_speed, 2),
                    'downloaded_bytes': downloaded_bytes,
                    'elapsed': round(elapsed, 2),
                    'server': self.speedtest_server['name']
                }
    except Exception as exc:
        print(f"下载速度测试失败: {exc}")
        yield {
            'stage': 'download_error',
            'error': str(exc),
            'server': self.speedtest_server['name']
        }
        return

    download_time = time.time() - start_time
    download_speed = 0
    if download_time > 0:
        download_speed = (downloaded_bytes * 8) / (download_time * 1_000_000)

    yield {
        'stage': 'download_complete',
        'progress': 100.0,
        'download': round(download_speed, 2),
        'download_time': round(download_time, 2),
        'server': self.speedtest_server['name']
    }



def _stream_upload_to_url(self, upload_url, label, chunk_size, total_size):
    """使用 http.client 逐块上传，便于推送实时进度"""
    parsed = urlparse(upload_url)
    if not parsed.scheme or not parsed.netloc:
        yield {
            'stage': 'upload_warning',
            'error': '无效的上传地址',
            'server': label,
            'progress': 0.0
        }
        return

    # 验证 DNS
    if not self._resolve_hostname(parsed.netloc, retries=2):
        yield {
            'stage': 'upload_warning',
            'error': f'无法解析主机: {parsed.netloc}',
            'server': label,
            'progress': 0.0
        }
        return

    connection_cls = http.client.HTTPSConnection if parsed.scheme == 'https' else http.client.HTTPConnection
    conn = None
    test_data = b'0' * total_size

    yield {
        'stage': 'upload_start',
        'server': label,
        'progress': 0.0
    }

    try:
        conn = connection_cls(parsed.netloc, timeout=self.test_upload_timeout)
        path = parsed.path or '/'
        conn.putrequest('POST', path)
        conn.putheader('Content-Type', 'application/octet-stream')
        conn.putheader('Content-Length', str(total_size))
        conn.endheaders()

        sent_bytes = 0
        start_time = time.time()

        while sent_bytes < total_size:
            chunk = test_data[sent_bytes:sent_bytes + chunk_size]
            if not chunk:
                break

            conn.send(chunk)
            sent_bytes += len(chunk)
            elapsed = time.time() - start_time
            percent = min(sent_bytes / total_size * 100, 100)
            instant_speed = 0
            if elapsed > 0:
                instant_speed = (sent_bytes * 8) / (elapsed * 1_000_000)

            yield {
                'stage': 'upload_progress',
                'progress': round(percent, 2),
                'instant_speed': round(instant_speed, 2),
                'uploaded_bytes': sent_bytes,
                'elapsed': round(elapsed, 2),
                'server': label
            }

        response = conn.getresponse()
        response.read()
    except Exception as exc:
        print(f"上传速度测试失败({label}): {exc}")
        yield {
            'stage': 'upload_warning',
            'error': str(exc),
            'server': label
        }
        if conn:
            conn.close()
        return

    upload_time = time.time() - start_time
    upload_speed = 0
    if upload_time > 0:
        upload_speed = (total_size * 8) / (upload_time * 1_000_000)

    if conn:
        conn.close()

    yield {
        'stage': 'upload_complete',
        'progress': 100.0,
        'upload': round(upload_speed, 2),
        'upload_time': round(upload_time, 2),
        'server': label
    }

def stream_upload_speed(self, chunk_size=None, total_size=None):
    if chunk_size is None:
        chunk_size = self.test_chunk_size
    if total_size is None:
        total_size = self.test_target_size

    for event in self._stream_upload_to_url(self._primary_upload_url(), self.speedtest_server['name'], chunk_size, total_size):
        yield event
        if event['stage'] == 'upload_complete':
            return
        if event['stage'] == 'upload_warning':
            break

    yield {
        'stage': 'upload_error',
        'error': '所有上传节点均不可用',
        'server': 'N/A'
    }
