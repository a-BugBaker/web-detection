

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



class NetworkService:
    """网络监控服务类"""

    def __init__(self):
        self.traffic_history = deque(maxlen=MONITOR_CONFIG['traffic_history_size'])
        self.alert_list = []
        self.threshold = MONITOR_CONFIG['default_threshold']  # 网卡吞吐量占比阈值
        self.download_ratio_threshold = MONITOR_CONFIG['download_ratio_threshold']  # 下行流量占峰值比例阈值
        self.upload_ratio_threshold = MONITOR_CONFIG['upload_ratio_threshold']  # 上行流量占峰值比例阈值
        
        # 峰值网速记录（一小时内）
        self.peak_download_speed = None  # 峰值下载速度 (Mbps)
        self.peak_upload_speed = None    # 峰值上传速度 (Mbps)
        self.peak_speed_time = None      # 峰值测速时间
        

        self.speedtest_server = {
            'name': 'Tele2 (Europe/Global)',
            'host': 'speedtest.tele2.net',
            'download_path': SPEEDTEST_CONFIG['DOC'],
            'upload_path': '/upload.php'
        }

        # 测试配置参数
        self.test_chunk_size = SPEEDTEST_CONFIG['CHUNK_SIZE']  # 512KB per chunk
        self.test_download_target_size =  SPEEDTEST_CONFIG['DOWNLOAD_TARGET_SIZE'] 
        self.test_upload_target_size = SPEEDTEST_CONFIG['UPLOAD_TARGET_SIZE']  
        self.test_download_timeout = SPEEDTEST_CONFIG['DOWNLOAD_TIMEOUT']  # 下载超时 120s
        self.test_upload_timeout = SPEEDTEST_CONFIG['UPLOAD_TIMEOUT']  # 上传超时 120s


# ===流量计算===
    def get_current_traffic(self):
        """
        实时流量监控
        """
        net_io_1 = psutil.net_io_counters()
        time.sleep(1)
        net_io_2 = psutil.net_io_counters()

        bytes_recv = net_io_2.bytes_recv - net_io_1.bytes_recv
        bytes_sent = net_io_2.bytes_sent - net_io_1.bytes_sent

        download_speed = round(bytes_recv * 8 / 1_000_000, 2)
        upload_speed = round(bytes_sent * 8 / 1_000_000, 2)

        return {
            'download': download_speed,
            'upload': upload_speed,
            'timestamp': datetime. datetime.now().strftime('%H:%M:%S')
        }


# === 延迟和抖动计算
    def _calculate_rfc3550_jitter(self, rtts):
        """
        基于 RFC 3550 ，一个传输协议的官方文档，计算抖动
        """
        jitter = 0.0
        for i in range(1, len(rtts)):
            delay_delta = abs(rtts[i] - rtts[i-1])
            # RFC 3550 抖动平滑公式: J_i = J_{i-1} + (|D_i| - J_{i-1}) / 16
            jitter = jitter + (delay_delta - jitter) / 16.0
            
        return jitter


    def measure_ping_jitter(self, target='8.8.8.8', count=10):
        """
        测量延迟和抖动
        """
        system = platform.system()
        rtts = []
        
        if system == 'Windows':
            # Windows: '时间=15ms' 或 '时间<1ms'
            cmd = ['ping', target, '-n', str(count)]
            pattern = r'时间[=<]\s*(\d+)\s*ms'
            # 兼容 <1ms 的情况
            
        else:
            # Unix/Linux/Mac: 'time=15.342 ms'
            cmd = ['ping', target, '-c', str(count)]
            pattern = r'time=(\d+\.?\d*)\s*ms' 

        try:
            # 读取子进程的输出
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, 
                text=True
            )
            output, _ = proc.communicate(timeout=30)

            # 提取 RTT 值
            matches = re.findall(pattern, output)

            for match in matches:
                try:
                    rtts.append(float(match))
                except ValueError:
                    continue

            if not rtts:
                return {'ping': None, 'jitter': None}

            # 4. 计算延迟
            latency = statistics.mean(rtts)

            # 5. 计算抖动 (Jitter) - 使用 RFC 3550 算法
            if len(rtts) < 2:
                 jitter = 0.0
            else:
                 jitter = self._calculate_rfc3550_jitter(rtts)

            return {
                'ping': round(latency, 2),
                'jitter': round(jitter, 2)
            }
        except Exception as e:
            print(f"Ping/Jitter 测量失败: {e}")
            return {'ping': None, 'jitter': None}
   
# ===网速测试===

    def get_min_latency_host(self, hostnames=SPEEDTEST_CONFIG['hostname_list']):
        """
        测试一组主机名，最短延迟主机
        """
        latencies = {}

        def ping_host(hostname):
            parsed_url = urlparse(hostname)
            host = parsed_url.netloc  # 提取纯主机名
            param = '-n' if platform.system().lower() == 'windows' else '-c'
            command = ['ping', param, '2', host]
            try:
                output = subprocess.check_output(command, universal_newlines=True)
                # 提取延迟时间
                if platform.system().lower() == 'windows':
                    match = re.search(r'平均 = (\d+)ms', output)
                else:
                    match = re.search(r'time=(\d+\.\d+) ms', output)
                if match:
                    latency = float(match.group(1))
                    latencies[host] = latency  # 用纯主机名作为键
            except subprocess.CalledProcessError:
                pass  

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            executor.map(ping_host, hostnames)

        if not latencies:
            raise ValueError("No valid hosts found for latency testing. All hosts may be unreachable.")
        
        min_latency_hostname = min(latencies, key=latencies.get)
       
        self.speedtest_server['host'] = min_latency_hostname

    def _resolve_hostname(self, hostname, retries=3):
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

    def _primary_download_url(self):
        return f"http://{self.speedtest_server['host']}{self.speedtest_server['download_path']}"

    def _primary_upload_url(self):
        return f"http://{self.speedtest_server['host']}{self.speedtest_server['upload_path']}"


    def stream_download_speed(self, chunk_size=None, target_size=None):
        """
        多线程并发方式提供下载进度，榨干带宽，方便 SSE 实时推送
        """
        if chunk_size is None:
            chunk_size = self.test_chunk_size  # 单个线程内的读取缓冲大小
        if target_size is None:
            target_size = self.test_download_target_size  # 总下载目标大小

        # 1. 验证 DNS 和 基础连接
        host = self.speedtest_server['host']
        if not self._resolve_hostname(host, retries=2):
            yield {
                'stage': 'download_error',
                'error': f'无法解析主机: {host}',
                'server': self.speedtest_server['name'],
                'progress': 0.0
            }
            return

        download_url = self._primary_download_url()
        
        yield {
            'stage': 'download_start',
            'server': self.speedtest_server['name'],
            'progress': 0.0
        }

        # 3. 准备多线程参数
        THREAD_COUNT = SPEEDTEST_CONFIG['DOWNLOAD_THREAD_COUNT'] 
        part_size = target_size // THREAD_COUNT
        
        thread_progress = [0] * THREAD_COUNT 
        errors = []

        def download_worker(thread_index, start_byte, end_byte):
            """子线程工作函数：下载指定范围的数据"""
            try:
                # 构造 Range 头
                headers = {'Range': f'bytes={start_byte}-{end_byte}'}
                req = urllib.request.Request(download_url, headers=headers)
                
                with urllib.request.urlopen(req, timeout=self.test_download_timeout) as response:
                    total_read_in_thread = 0
                    range_len = end_byte - start_byte + 1
                    
                    while total_read_in_thread < range_len:
                        # 计算本次读取量
                        bytes_to_read = min(chunk_size, range_len - total_read_in_thread)
                        chunk = response.read(bytes_to_read)
                        if not chunk:
                            break
                        
                        length = len(chunk)
                        total_read_in_thread += length
                        
                        # 更新该线程的进度记录
                        thread_progress[thread_index] = total_read_in_thread
                        
            except Exception as exc:
                errors.append(str(exc))

        # 4. 启动线程池
        start_time = time.time()
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=THREAD_COUNT)
        futures = []

        # 分配任务
        for i in range(THREAD_COUNT):
            start = i * part_size
            # 最后一个线程负责读完剩下的所有字节
            if i == THREAD_COUNT - 1:
                end = target_size - 1
            else:
                end = start + part_size - 1
            
            futures.append(executor.submit(download_worker, i, start, end))

        # 5. 主循环：监控进度并 Yield
        # 只要有线程还在跑，或者下载未完成
        downloaded_bytes = 0
        while downloaded_bytes < target_size:
            # 检查是否有错误发生
            if errors:
                executor.shutdown(wait=False)
                yield {
                    'stage': 'download_error',
                    'error': errors[0],
                    'server': self.speedtest_server['name']
                }
                return

            # 检查任务是否全部结束
            all_done = all(f.done() for f in futures)
            
            # 汇总当前进度
            downloaded_bytes = sum(thread_progress)
            
            # 计算速度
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

            if all_done:
                break
                
            time.sleep(0.1)  # 控制推送频率

        # 确保线程池关闭
        executor.shutdown(wait=True)

        # 6. 完成统计
        total_time = time.time() - start_time
        final_speed = 0
        if total_time > 0:
            final_speed = (downloaded_bytes * 8) / (total_time * 1_000_000)

        yield {
            'stage': 'download_complete',
            'progress': 100.0,
            'download': round(final_speed, 2),
            'download_time': round(total_time, 2),
            'server': self.speedtest_server['name']
        }


    def _stream_upload_to_url(self, upload_url, label, chunk_size, total_size):
        """
        多线程并发上传方式提供进度，榨干上行带宽。
        原理：开启多个 HTTP 连接同时 POST 数据。
        """
        parsed = urlparse(upload_url)
        if not parsed.scheme or not parsed.netloc:
            yield {
                'stage': 'upload_warning',
                'error': '无效的上传地址',
                'server': label,
                'progress': 0.0
            }
            return

        # 1. 验证 DNS
        if not self._resolve_hostname(parsed.netloc, retries=2):
            yield {
                'stage': 'upload_warning',
                'error': f'无法解析主机: {parsed.netloc}',
                'server': label,
                'progress': 0.0
            }
            return

        yield {
            'stage': 'upload_start',
            'server': label,
            'progress': 0.0
        }

        
        THREAD_COUNT = SPEEDTEST_CONFIG['UPLOAD_THREAD_COUNT']  
        part_size = total_size // THREAD_COUNT
        
        # 共享进度条 [线程0已传, 线程1已传, ...]
        thread_progress = [0] * THREAD_COUNT
        errors = []
        
        # 优化内存：不要创建巨大的 b'0' * total_size，而是复用小块内存
        # 确保 chunk_size 不大于 part_size，防止逻辑错误
        safe_chunk_size = min(chunk_size, part_size)
        reusable_chunk = b'0' * safe_chunk_size

        def upload_worker(thread_index, upload_amount):
            """子线程：建立一个独立的连接并上传指定大小的数据"""
            conn = None
            try:
                connection_cls = http.client.HTTPSConnection if parsed.scheme == 'https' else http.client.HTTPConnection
                conn = connection_cls(parsed.netloc, timeout=self.test_upload_timeout)
                
                path = parsed.path or '/'
                # 发起 POST 请求
                conn.putrequest('POST', path)
                conn.putheader('Content-Type', 'application/octet-stream')
                conn.putheader('Content-Length', str(upload_amount))
                conn.endheaders()

                sent_in_thread = 0
                while sent_in_thread < upload_amount:
                    # 计算本次发送量
                    bytes_to_send = min(safe_chunk_size, upload_amount - sent_in_thread)
                    
                    # 最后一块，切片；否则直接用复用的块
                    if bytes_to_send == safe_chunk_size:
                        data_to_send = reusable_chunk
                    else:
                        data_to_send = reusable_chunk[:bytes_to_send]

                    conn.send(data_to_send)
                    sent_in_thread += len(data_to_send)
                    
                    # 更新进度
                    thread_progress[thread_index] = sent_in_thread
                
                # 读取响应，确保服务器接收完成
                response = conn.getresponse()
                response.read() # 读取并丢弃响应体
                # thread_progress[thread_index] = sent_in_thread

            except Exception as exc:
                errors.append(f"Thread {thread_index}: {str(exc)}")
            finally:
                if conn:
                    conn.close()

        # 3. 启动线程池
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=THREAD_COUNT)
        futures = []
        start_time = time.time()

        for i in range(THREAD_COUNT):
            current_target = part_size
            if i == THREAD_COUNT - 1:
                current_target = total_size - (part_size * (THREAD_COUNT - 1))
            
            futures.append(executor.submit(upload_worker, i, current_target))

        # 4. 主循环：监控进度并 Yield
        uploaded_bytes = 0
        while uploaded_bytes < total_size:
            # 检查是否有错误
            if errors:
                executor.shutdown(wait=False)
                yield {
                    'stage': 'upload_warning',
                    'error': str(errors[0]), # 返回第一个错误
                    'server': label
                }
                return

            # 检查是否全部完成
            all_done = all(f.done() for f in futures)

            # 汇总进度
            uploaded_bytes = sum(thread_progress)
            
            # 计算速度
            elapsed = time.time() - start_time
            percent = min(uploaded_bytes / total_size * 100, 100)
            
            instant_speed = 0
            if elapsed > 0:
                instant_speed = (uploaded_bytes * 8) / (elapsed * 1_000_000)

            yield {
                'stage': 'upload_progress',
                'progress': round(percent, 2),
                'instant_speed': round(instant_speed, 2),
                'uploaded_bytes': uploaded_bytes,
                'elapsed': round(elapsed, 2),
                'server': label
            }

            if all_done:
                break
            
            time.sleep(0.1) # 控制推送频率

        executor.shutdown(wait=True)

        # 5. 完成统计
        upload_time = time.time() - start_time
        upload_speed = 0
        if upload_time > 0:
            upload_speed = (uploaded_bytes * 8) / (upload_time * 1_000_000)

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
            total_size = self.test_upload_target_size

        for event in self._stream_upload_to_url(self._primary_upload_url(), self.speedtest_server['name'], chunk_size, total_size):
            yield event
            if event['stage'] == 'upload_complete':
                return
            if event['stage'] == 'upload_warning':
                break 

        # 如果循环结束还没有 complete，说明出问题了
        yield {
            'stage': 'upload_error',
            'error': '上传测试未完成或所有节点失败',
            'server': 'N/A'
        }



# ===负载处理===
  
    def scan_network_devices(self):
        """
        扫描网络设备，计算每个网卡吞吐量占总吞吐量的比例
        """
        devices = []
        sample_interval = MONITOR_CONFIG.get('interface_sample_interval', 1)
        
        # 第一次采样：获取每个网卡的初始流量
        net_io_1 = psutil.net_io_counters(pernic=True)
        time.sleep(sample_interval)
        # 第二次采样：获取每个网卡的当前流量
        net_io_2 = psutil.net_io_counters(pernic=True)
        
        # 计算每个网卡的吞吐量（字节/秒）
        interface_throughput = {}
        total_throughput = 0
        
        for interface in net_io_2:
            if interface in net_io_1:
                # 计算这段时间内的吞吐量（入站 + 出站）
                bytes_recv = net_io_2[interface].bytes_recv - net_io_1[interface].bytes_recv
                bytes_sent = net_io_2[interface].bytes_sent - net_io_1[interface].bytes_sent
                throughput = (bytes_recv + bytes_sent) / sample_interval  # 字节/秒
                interface_throughput[interface] = {
                    'throughput': throughput,
                    'bytes_recv': bytes_recv / sample_interval,
                    'bytes_sent': bytes_sent / sample_interval
                }
                total_throughput += throughput
        
        # 遍历所有网络接口和其地址
        for interface, addrs in psutil.net_if_addrs().items():
            for addr in addrs:
                if addr.family == 2 : 
                    # 计算该网卡吞吐量占总吞吐量的比例
                    if interface in interface_throughput and total_throughput > 0:
                        load = round((interface_throughput[interface]['throughput'] / total_throughput) * 100, 2)
                        throughput_mbps = round(interface_throughput[interface]['throughput'] * 8 / 1_000_000, 2)
                    else:
                        load = 0
                        throughput_mbps = 0
                    
                    devices.append({
                        'id': len(devices) + 1,
                        'name': interface,
                        'ip': addr.address,
                        'status': 'online',
                        'load': load,  # 吞吐量占比（%）
                        'throughput_mbps': throughput_mbps  # 吞吐量（Mbps）
                    })

        self.check_device_alerts(devices)
        return devices

    def get_traffic_ratio(self):
        """
        获取当前流量与峰值网速的比例
        如果一小时内没有测速记录，返回None提示需要测速
        返回: {
            'download_ratio': float,  # 下行流量占峰值比例(%)
            'upload_ratio': float,    # 上行流量占峰值比例(%)
            'current_download': float,
            'current_upload': float,
            'peak_download': float,
            'peak_upload': float,
            'need_speedtest': bool    # 是否需要测速
        }
        """
        # 检查峰值记录是否在一小时内
        if self.peak_speed_time is None or \
           (datetime.datetime.now() - self.peak_speed_time).total_seconds() > 3600:
            return {
                'download_ratio': None,
                'upload_ratio': None,
                'current_download': None,
                'current_upload': None,
                'peak_download': None,
                'peak_upload': None,
                'need_speedtest': True,
                'message': '没有测速记录，请先进行测速'
            }
        
        # 获取当前流量
        current_traffic = self.get_current_traffic()
        
        # 计算比例
        download_ratio = 0
        upload_ratio = 0
        
        if self.peak_download_speed and self.peak_download_speed > 0:
            download_ratio = round((current_traffic['download'] / self.peak_download_speed) * 100, 2)
        
        if self.peak_upload_speed and self.peak_upload_speed > 0:
            upload_ratio = round((current_traffic['upload'] / self.peak_upload_speed) * 100, 2)
        
        return {
            'download_ratio': download_ratio,
            'upload_ratio': upload_ratio,
            'current_download': current_traffic['download'],
            'current_upload': current_traffic['upload'],
            'peak_download': self.peak_download_speed,
            'peak_upload': self.peak_upload_speed,
            'peak_time': self.peak_speed_time.strftime('%Y-%m-%d %H:%M:%S') if self.peak_speed_time else None,
            'need_speedtest': False
        }

    def update_peak_speed(self, download_speed, upload_speed):
        """
        更新峰值网速（在测速过程中调用）
        取测速时间内的最大流量作为峰值
        """
        now = datetime.datetime.now()
        
        # 如果没有峰值记录重置峰值
        if self.peak_speed_time is None :
            self.peak_download_speed = download_speed
            self.peak_upload_speed = upload_speed
            self.peak_speed_time = now
        else:
            # 取最大值作为峰值
            if download_speed > (self.peak_download_speed or 0):
                self.peak_download_speed = download_speed
            if upload_speed > (self.peak_upload_speed or 0):
                self.peak_upload_speed = upload_speed
            self.peak_speed_time = now
        
        print(f"[NetworkService] 更新峰值网速 - 下载: {self.peak_download_speed} Mbps, 上传: {self.peak_upload_speed} Mbps")

    def check_device_alerts(self, devices):
        """
        检查设备预警（基于网卡吞吐量占比）
        """
        for device in devices:
            if device['load'] > self.threshold:
                alert = {
                    'id': len(self.alert_list) + 1,
                    'type': 'warning',
                    'device': device['name'],
                    'message': f"网卡吞吐量占比超过{self.threshold}%阈值，当前{device['load']}%",
                    'time': datetime.datetime.now().strftime('%H:%M:%S')
                }

                if not any(a['device'] == device['name'] and a['type'] == 'warning' for a in self.alert_list):
                    self.alert_list.append(alert)
                    self.alert_list = self.alert_list[-MONITOR_CONFIG['alert_max_count']:]

    def check_traffic_ratio_alerts(self):
        """
        检查流量比例预警
        """
        ratio_data = self.get_traffic_ratio()
        
        if ratio_data['need_speedtest']:
            return  # 没有峰值数据，不检查
        
        # 检查下行流量比例
        if ratio_data['download_ratio'] and ratio_data['download_ratio'] > self.download_ratio_threshold:
            alert = {
                'id': len(self.alert_list) + 1,
                'type': 'download_warning',
                'device': '下行流量',
                'message': f"下行流量占峰值比例超过{self.download_ratio_threshold}%阈值，当前{ratio_data['download_ratio']}%",
                'time': datetime.datetime.now().strftime('%H:%M:%S')
            }
            if not any(a['type'] == 'download_warning' for a in self.alert_list[-5:]):
                self.alert_list.append(alert)
                self.alert_list = self.alert_list[-MONITOR_CONFIG['alert_max_count']:]
        
        # 检查上行流量比例
        if ratio_data['upload_ratio'] and ratio_data['upload_ratio'] > self.upload_ratio_threshold:
            alert = {
                'id': len(self.alert_list) + 1,
                'type': 'upload_warning',
                'device': '上行流量',
                'message': f"上行流量占峰值比例超过{self.upload_ratio_threshold}%阈值，当前{ratio_data['upload_ratio']}%",
                'time': datetime.datetime.now().strftime('%H:%M:%S')
            }
            if not any(a['type'] == 'upload_warning' for a in self.alert_list[-5:]):
                self.alert_list.append(alert)
                self.alert_list = self.alert_list[-MONITOR_CONFIG['alert_max_count']:]

    def set_threshold(self, new_threshold):
        """设置网卡吞吐量占比预警阈值"""
        if 0 <= new_threshold <= 100:
            self.threshold = new_threshold
            return True
        return False

    def set_download_ratio_threshold(self, new_threshold):
        """设置下行流量占峰值比例阈值"""
        if 0 <= new_threshold <= 100:
            self.download_ratio_threshold = new_threshold
            return True
        return False

    def set_upload_ratio_threshold(self, new_threshold):
        """设置上行流量占峰值比例阈值"""
        if 0 <= new_threshold <= 100:
            self.upload_ratio_threshold = new_threshold
            return True
        return False

    def get_threshold(self):
        """获取当前网卡吞吐量占比阈值"""
        return self.threshold

    def get_all_thresholds(self):
        """获取所有阈值"""
        return {
            'interface_threshold': self.threshold,           # 网卡吞吐量占比阈值
            'download_ratio_threshold': self.download_ratio_threshold,  # 下行流量占峰值比例阈值
            'upload_ratio_threshold': self.upload_ratio_threshold       # 上行流量占峰值比例阈值
        }

# ===流量历史数据管理===


    def save_traffic_to_db_system(self, download, upload):
        """
        后台线程保存系统流量数据到数据库
        """
        conn = get_db_connection()
        if not conn:
            return False

        try:
            cursor = conn.cursor()
            # 使用 user_id = 0 表示系统自动采集的数据
            query = """
                INSERT INTO TrafficHistory (user_id, download_speed, upload_speed, recorded_at)
                VALUES (0, ?, ?, GETDATE())
            """
            cursor.execute(query, (download, upload))
            conn.commit()
            return True
        except Exception as e:
            print(f"保存系统流量数据错误: {e}")
            return False
        finally:
            cursor.close()
            conn.close()

    def get_traffic_history(self, user_id=None, hours=24):
        """
        获取历史流量数据
        参数:
            user_id: 用户ID，如果为None则查询所有数据（包括系统数据）
            hours: 查询最近多少小时的数据
        返回: 流量历史列表
        """
        conn = get_db_connection()
        if not conn:
            return []

        try:
            cursor = conn.cursor()

            if user_id is not None:
                # 查询特定用户的数据 + 系统数据(user_id=0)
                query = """
                    SELECT download_speed, upload_speed, recorded_at
                    FROM TrafficHistory
                    WHERE (user_id = ? OR user_id = 0) 
                      AND recorded_at >= DATEADD(hour, ?, GETDATE())
                    ORDER BY recorded_at DESC
                """
                cursor.execute(query, (user_id, -hours))
            else:
                # 查询所有数据
                query = """
                    SELECT download_speed, upload_speed, recorded_at
                    FROM TrafficHistory
                    WHERE recorded_at >= DATEADD(hour, ?, GETDATE())
                    ORDER BY recorded_at DESC
                """
                cursor.execute(query, (-hours,))

            rows = cursor.fetchall()

            return [
                {
                    'download': float(row[0]),
                    'upload': float(row[1]),
                    'timestamp': row[2]. strftime('%Y-%m-%d %H:%M:%S')
                }
                for row in rows
            ]
        except Exception as e:
            print(f"获取历史数据错误: {e}")
            return []
        finally:
            cursor.close()
            conn.close()

    def cleanup_old_data(self, days=7):
        """
        清理旧数据，防止数据库过大
        参数: days - 保留最近多少天的数据
        """
        conn = get_db_connection()
        if not conn:
            return False

        try:
            cursor = conn.cursor()
            query = """
                DELETE FROM TrafficHistory 
                WHERE recorded_at < DATEADD(day, ?, GETDATE())
            """
            cursor.execute(query, (-days,))
            deleted_count = cursor.rowcount
            conn.commit()
            if deleted_count > 0:
                print(f"已清理 {deleted_count} 条旧数据")
            return True
        except Exception as e:
            print(f"清理旧数据错误: {e}")
            return False
        finally:
            cursor.close()
            conn.close()


# 全局服务实例
network_service = NetworkService()