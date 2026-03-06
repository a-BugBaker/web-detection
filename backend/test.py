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


hostname_list =[
    "http://zgb-speedtest-1.tele2.net/",
    "http://ada345-speedtest-1.tele2.net/",
    "http://bks4-speedtest-1.tele2.net/",
    "http://vln038-speedtest-1.tele2.net/",
    "http://bck-speedtest-1.tele2.net/",
    "http://stb-speedtest-1.tele2.net/"
]

def get_min_latency_host(hostnames):
    """
    测试一组主机名，返回延迟最低的主机名及其延迟
    """
    latencies = {}

    def ping_host(hostname):
        parsed_url = urlparse(hostname)
        host = parsed_url.netloc
        param = '-n' if platform.system().lower() == 'windows' else '-c'
        command = ['ping', param, '1', host]
        try:
            output = subprocess.check_output(command, universal_newlines=True)
            # 提取延迟时间
            if platform.system().lower() == 'windows':
                match = re.search(r'平均 = (\d+)ms', output)
            else:
                match = re.search(r'time=(\d+\.\d+) ms', output)
            if match:
                latency = float(match.group(1))
                latencies[hostname] = latency
        except subprocess.CalledProcessError:
            pass  # 忽略无法ping通的主机

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        executor.map(ping_host, hostnames)

    if not latencies:
        return None, None

    best_host = min(latencies, key=latencies.get)
    return best_host, latencies[best_host]

# 1. 打印所有 Scapy 识别的网卡信息
def _resolve_hostname(hostname, retries=3):
    """
    尝试 DNS 解析主机名，带重试机制
    """
    for attempt in range(retries):
        try:
            ip = socket.gethostbyname(hostname)
            print(f"✅ DNS 解析成功: {hostname} -> {ip}")
            return ip
        except socket.gaierror as e:
            print(f"⚠️  DNS 解析失败 (尝试 {attempt + 1}/{retries}): {hostname}")
            if attempt < retries - 1:
                time.sleep(2 ** attempt)  # 指数退避
    return None

if __name__ == "__main__":
    best_host, latency = get_min_latency_host(hostname_list)
    if best_host:
        print(f"最佳主机: {best_host}，延迟: {latency} ms")
        _resolve_hostname(urlparse(best_host).netloc)
    else:
        print("未找到可用主机")