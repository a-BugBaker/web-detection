

import time
import datetime
from threading import Lock, Thread, Event
from collections import defaultdict, deque
import json
from config import PACKET_CAPTURE_CONFIG


class PacketService:
    """数据包分析服务类"""

    def __init__(self):
        self.lock = Lock()
        
        # 基础协议统计
        self.packet_stats = {
            'TCP': 0,
            'UDP': 0,
            'ICMP': 0,
            'HTTP': 0,
            'HTTPS': 0,
            'DNS': 0,
            'ARP': 0,
            'Other': 0
        }
        
        # 实时包列表
        self.packet_list = deque(maxlen=PACKET_CAPTURE_CONFIG['MAX_PACKETS'])
        
        # 流量统计（按秒）
        self.traffic_history = deque(maxlen=60)  # 最近60秒
        self.current_second_stats = {
            'in_bytes': 0,
            'out_bytes': 0,
            'in_packets': 0,
            'out_packets': 0,
            'timestamp': None
        }
        
        # Top 10 主机统计
        self.host_stats = defaultdict(lambda: {
            'in_bytes': 0, 
            'out_bytes': 0, 
            'in_packets': 0, 
            'out_packets': 0
        })
        
        # Top 10 会话统计（五元组）
        self.session_stats = defaultdict(lambda: {
            'bytes': 0,
            'packets': 0,
            'start_time': None,
            'last_time': None
        })
        
        # 应用层识别
        self.app_stats = defaultdict(lambda: {'bytes': 0, 'packets': 0})
        
        # DNS 查询统计
        self.dns_queries = defaultdict(int)
        
        # HTTP Host 统计
        self.http_hosts = defaultdict(int)
        
        # TLS SNI 统计
        self.tls_sni = defaultdict(int)
        
        # 详细统计
        self.detailed_stats = {
            'total_packets': 0,
            'total_bytes': 0,
            'protocols': defaultdict(int),
            'ports': defaultdict(int),
            'src_ips': defaultdict(int),
            'dst_ips': defaultdict(int)
        }
        
        # 抓包控制
        self.is_capturing = False
        self.capture_thread = None
        self.stop_event = Event()
        self.local_ips = self._get_local_ips()
        
        # 过滤器
        self.current_filter = None

    def _get_local_ips(self):
        """获取本机所有IP地址"""
        local_ips = set(['127.0.0.1'])
        try:
            import socket
            hostname = socket.gethostname()
            local_ips.add(socket.gethostbyname(hostname))
            # 获取所有网络接口的IP
            import psutil
            for interface, addrs in psutil.net_if_addrs().items():
                for addr in addrs:
                    if addr.family == socket.AF_INET:
                        local_ips.add(addr.address)
        except:
            pass
        return local_ips

    def _parse_packet(self, packet):
        """解析单个数据包，返回格式化信息"""
        try:
            from scapy.all import IP, IPv6, TCP, UDP, ICMP, ARP, DNS, Raw, Ether
            
            packet_info = {
                'id': self.detailed_stats['total_packets'],
                'time': datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3],
                'timestamp': time.time(),
                'src_ip': '',
                'dst_ip': '',
                'protocol': 'Other',
                'length': len(packet) if hasattr(packet, '__len__') else 0,
                'info': '',
                'src_port': None,
                'dst_port': None,
                'src_mac': '',
                'dst_mac': ''
            }
            
            # 以太网层
            if packet.haslayer(Ether):
                packet_info['src_mac'] = packet[Ether].src
                packet_info['dst_mac'] = packet[Ether].dst
            
            # IP层
            if packet.haslayer(IP):
                ip_layer = packet[IP]
                packet_info['src_ip'] = ip_layer.src
                packet_info['dst_ip'] = ip_layer.dst
                packet_info['length'] = ip_layer.len
            elif packet.haslayer(IPv6):
                ipv6_layer = packet[IPv6]
                packet_info['src_ip'] = ipv6_layer.src
                packet_info['dst_ip'] = ipv6_layer.dst
            
            # 协议层解析
            if packet.haslayer(TCP):
                tcp = packet[TCP]
                packet_info['protocol'] = 'TCP'
                packet_info['src_port'] = tcp.sport
                packet_info['dst_port'] = tcp.dport
                
                # 检测 HTTP/HTTPS
                if tcp.dport == 80 or tcp.sport == 80:
                    packet_info['protocol'] = 'HTTP'
                    # 尝试提取 HTTP Host
                    # 这是错过了
                    if packet.haslayer(Raw):
                        try:
                            payload = packet[Raw].load.decode('utf-8', errors='ignore')
                            if 'Host:' in payload:
                                host_line = [l for l in payload.split('\r\n') if l.startswith('Host:')]
                                if host_line:
                                    host = host_line[0].split(':', 1)[1].strip()
                                    packet_info['info'] = f'Host: {host}'
                                    self.http_hosts[host] += 1
                            elif payload.startswith(('GET', 'POST', 'PUT', 'DELETE', 'HEAD')):
                                first_line = payload.split('\r\n')[0]
                                packet_info['info'] = first_line[:80]
                        except:
                            pass
                elif tcp.dport == 443 or tcp.sport == 443:
                    packet_info['protocol'] = 'HTTPS'
                    # 尝试提取 TLS SNI
                    if packet.haslayer(Raw):
                        try:
                            sni = self._extract_tls_sni(packet[Raw].load)
                            if sni:
                                packet_info['info'] = f'SNI: {sni}'
                                self.tls_sni[sni] += 1
                        except:
                            pass
                
                # TCP 标志信息
                flags = []
                if tcp.flags.S: flags.append('SYN')
                if tcp.flags.A: flags.append('ACK')
                if tcp.flags.F: flags.append('FIN')
                if tcp.flags.R: flags.append('RST')
                if tcp.flags.P: flags.append('PSH')
                if not packet_info['info']:
                    packet_info['info'] = f'{tcp.sport} → {tcp.dport} [{",".join(flags)}] Seq={tcp.seq}'
                    
            elif packet.haslayer(UDP):
                udp = packet[UDP]
                packet_info['protocol'] = 'UDP'
                packet_info['src_port'] = udp.sport
                packet_info['dst_port'] = udp.dport
                
                # 检测 DNS
                if udp.dport == 53 or udp.sport == 53:
                    packet_info['protocol'] = 'DNS'
                    if packet.haslayer(DNS):
                        dns = packet[DNS]
                        if dns.qr == 0:  # 查询
                            if dns.qd:
                                qname = dns.qd.qname.decode() if isinstance(dns.qd.qname, bytes) else str(dns.qd.qname)
                                qname = qname.rstrip('.')
                                packet_info['info'] = f'Query: {qname}'
                                self.dns_queries[qname] += 1
                        else:  # 响应
                            packet_info['info'] = f'Response (answers: {dns.ancount})'
                else:
                    packet_info['info'] = f'{udp.sport} → {udp.dport} Len={udp.len}'
                    
            elif packet.haslayer(ICMP):
                icmp = packet[ICMP]
                packet_info['protocol'] = 'ICMP'
                icmp_types = {0: 'Echo Reply', 8: 'Echo Request', 3: 'Dest Unreachable', 11: 'Time Exceeded'}
                packet_info['info'] = icmp_types.get(icmp.type, f'Type={icmp.type}')
                
            elif packet.haslayer(ARP):
                arp = packet[ARP]
                packet_info['protocol'] = 'ARP'
                packet_info['src_ip'] = arp.psrc
                packet_info['dst_ip'] = arp.pdst
                if arp.op == 1:
                    packet_info['info'] = f'Who has {arp.pdst}? Tell {arp.psrc}'
                else:
                    packet_info['info'] = f'{arp.psrc} is at {arp.hwsrc}'
            
            return packet_info
            
        except Exception as e:
            print(f"解析数据包错误: {e}")
            return None

    # def _extract_tls_sni(self, data):
    #     """从 TLS ClientHello 中提取 SNI"""
    #     try:
    #         if len(data) < 5:
    #             return None
    #         # TLS Record Header
    #         if data[0] != 0x16:  # Handshake
    #             return None
    #         if data[5] != 0x01:  # ClientHello
    #             return None
            
    #         pos = data.find(b'\x00\x00')  # SNI extension type
    #         if pos > 0:
    #             # 查找 SNI 数据
    #             sni_start = pos + 7
    #             sni_len = data[pos + 5] << 8 | data[pos + 6]
    #             if sni_start + sni_len <= len(data):
    #                 return data[sni_start:sni_start + sni_len].decode('utf-8', errors='ignore')
    #     except:
    #         pass
    #     return None
    # def _extract_tls_sni(self, data):
    #     """
    #     从 TLS ClientHello 中通过结构化解析提取 SNI
    #     避免使用 find() 和硬编码偏移量，防止读取到长度字节或乱码
    #     """
    #     try:
    #         # 1. 基础长度检查
    #         if len(data) < 43: # 最小头部长度估算
    #             return None
            
    #         # 2. 验证 TLS Record Layer
    #         # Content Type: Handshake (22 -> 0x16)
    #         if data[0] != 0x16: 
    #             return None
            
    #         # 跳过 Record Header (5 bytes: Type(1) + Ver(2) + Len(2))
    #         # 指针 p 指向 Handshake Header
    #         p = 5 
            
    #         # 3. 验证 Handshake Protocol
    #         # Msg Type: Client Hello (1 -> 0x01)
    #         if data[p] != 0x01:
    #             return None
            
    #         # 跳过 Handshake Header (4 bytes: Type(1) + Len(3))
    #         # 跳过 Client Version (2 bytes)
    #         # 跳过 Random (32 bytes)
    #         # 5(rec) + 4(hs) + 2(ver) + 32(rand) = 43
    #         p += 38 

    #         # 4. 跳过 Session ID (变长)
    #         if p >= len(data): return None
    #         session_id_len = data[p]
    #         p += 1 + session_id_len # 1 byte len + data
            
    #         # 5. 跳过 Cipher Suites (变长)
    #         if p + 2 > len(data): return None
    #         # cipher suites length 是 2 字节
    #         cipher_suites_len = int.from_bytes(data[p:p+2], 'big')
    #         p += 2 + cipher_suites_len
            
    #         # 6. 跳过 Compression Methods (变长)
    #         if p >= len(data): return None
    #         # compression methods length 是 1 字节
    #         comp_methods_len = data[p]
    #         p += 1 + comp_methods_len
            
    #         # --- 现在 p 应该正好指向 Extensions 区域 ---
            
    #         if p + 2 > len(data): return None
    #         # 读取 Extensions 总长度
    #         extensions_len = int.from_bytes(data[p:p+2], 'big')
    #         p += 2
            
    #         extensions_end = p + extensions_len
    #         if extensions_end > len(data): 
    #             return None # 数据包被截断
            
    #         # 7. 遍历所有扩展，寻找 SNI (Type 0x0000)
    #         while p < extensions_end:
    #             if p + 4 > extensions_end: break
                
    #             # 读取扩展类型 (2 bytes) 和 长度 (2 bytes)
    #             ext_type = int.from_bytes(data[p:p+2], 'big')
    #             ext_len = int.from_bytes(data[p+2:p+4], 'big')
    #             p += 4 # 移动到扩展数据部分
                
    #             # 检查是否为 SNI 扩展 (Type 0)
    #             if ext_type == 0x0000:
    #                 # SNI 扩展结构:
    #                 # List Length (2 bytes)
    #                 # Name Type (1 byte) -> 0x00 代表 host_name
    #                 # Name Length (2 bytes)
    #                 # Name String (bytes)
                    
    #                 if p + 5 > extensions_end: break
                    
    #                 # 跳过 List Length (2 bytes)
    #                 # 检查 Name Type (1 byte), 应该是 0x00
    #                 name_type = data[p+2]
    #                 if name_type == 0x00:
    #                     name_len = int.from_bytes(data[p+3:p+5], 'big')
    #                     if p + 5 + name_len <= extensions_end:
    #                         # 提取纯净的域名字符串
    #                         return data[p+5 : p+5+name_len].decode('utf-8', errors='ignore')
                
    #             # 如果不是 SNI，或者处理完了，跳过当前扩展的数据部分
    #             # 注意：如果是 SNI 且成功提取，上面已经 return 了
    #             # 这里主要处理没找到的情况，继续循环
    #             p += ext_len
                
    #     except Exception:
    #         # 解析异常（如索引越界）忽略
    #         pass
            
    #     return None

    def _extract_tls_sni(self, data):
        """
        从 TLS ClientHello 中提取 SNI
        data: 已重组的 TCP payload（至少包含完整 ClientHello）
        """
        try:
            # TLS Record Header 至少 5 字节
            if len(data) < 5:
                return None

            # TLS Handshake Record
            if data[0] != 0x16:  # Handshake
                return None

            record_len = (data[3] << 8) | data[4]
            if len(data) < 5 + record_len:
                return None

            # Handshake Message
            if data[5] != 0x01:  # ClientHello
                return None

            # 跳过 Handshake Header
            pos = 5 + 4  # record header (5) + handshake header (4)

            # 跳过：Version(2) + Random(32)
            pos += 2 + 32

            # Session ID
            session_id_len = data[pos]
            pos += 1 + session_id_len

            # Cipher Suites
            cipher_len = (data[pos] << 8) | data[pos + 1]
            pos += 2 + cipher_len

            # Compression Methods
            comp_len = data[pos]
            pos += 1 + comp_len

            # Extensions
            ext_total_len = (data[pos] << 8) | data[pos + 1]
            pos += 2
            ext_end = pos + ext_total_len

            while pos + 4 <= ext_end:
                ext_type = (data[pos] << 8) | data[pos + 1]
                ext_len = (data[pos + 2] << 8) | data[pos + 3]
                pos += 4

                if ext_type == 0x0000:  # SNI
                    # Server Name Indication
                    list_len = (data[pos] << 8) | data[pos + 1]
                    p = pos + 2
                    while p + 3 <= pos + list_len:
                        name_type = data[p]
                        name_len = (data[p + 1] << 8) | data[p + 2]
                        p += 3
                        if name_type == 0x00:  # host_name
                            return data[p:p + name_len].decode('utf-8', errors='ignore')
                        p += name_len
                    return None

                pos += ext_len

        except Exception:
            return None

        return None


    def _update_stats(self, packet_info, packet):
        """更新各种统计数据"""
        with self.lock:
            # 更新总计数
            self.detailed_stats['total_packets'] += 1
            self.detailed_stats['total_bytes'] += packet_info['length']
            
            # 更新协议统计
            protocol = packet_info['protocol']
            self.packet_stats[protocol] = self.packet_stats.get(protocol, 0) + 1
            self.detailed_stats['protocols'][protocol] += 1
            
            # 更新端口统计
            if packet_info['src_port']:
                self.detailed_stats['ports'][packet_info['src_port']] += 1
            if packet_info['dst_port']:
                self.detailed_stats['ports'][packet_info['dst_port']] += 1
            
            # 更新IP统计
            if packet_info['src_ip']:
                self.detailed_stats['src_ips'][packet_info['src_ip']] += 1
            if packet_info['dst_ip']:
                self.detailed_stats['dst_ips'][packet_info['dst_ip']] += 1
            
            # 更新流量统计（入/出方向）
            current_ts = int(time.time())
            if self.current_second_stats['timestamp'] != current_ts:
                # 保存上一秒的数据
                if self.current_second_stats['timestamp'] is not None:
                    self.traffic_history.append({
                        'timestamp': datetime.datetime.fromtimestamp(
                            self.current_second_stats['timestamp']
                        ).strftime('%H:%M:%S'),
                        'in_bytes': self.current_second_stats['in_bytes'],
                        'out_bytes': self.current_second_stats['out_bytes'],
                        'in_packets': self.current_second_stats['in_packets'],
                        'out_packets': self.current_second_stats['out_packets'],
                        'in_bps': self.current_second_stats['in_bytes'] * 8,
                        'out_bps': self.current_second_stats['out_bytes'] * 8
                    })
                # 重置当前秒统计
                self.current_second_stats = {
                    'in_bytes': 0,
                    'out_bytes': 0,
                    'in_packets': 0,
                    'out_packets': 0,
                    'timestamp': current_ts
                }
            
            # 判断入/出方向
            is_incoming = packet_info['dst_ip'] in self.local_ips
            is_outgoing = packet_info['src_ip'] in self.local_ips
            
            if is_incoming:
                self.current_second_stats['in_bytes'] += packet_info['length']
                self.current_second_stats['in_packets'] += 1
            if is_outgoing:
                self.current_second_stats['out_bytes'] += packet_info['length']
                self.current_second_stats['out_packets'] += 1
            
            # 更新主机统计
            src_ip = packet_info['src_ip']
            dst_ip = packet_info['dst_ip']
            if src_ip:
                self.host_stats[src_ip]['out_bytes'] += packet_info['length']
                self.host_stats[src_ip]['out_packets'] += 1
            if dst_ip:
                self.host_stats[dst_ip]['in_bytes'] += packet_info['length']
                self.host_stats[dst_ip]['in_packets'] += 1
            
            # 更新会话统计（五元组）
            if packet_info['src_port'] and packet_info['dst_port']:
                # 规范化会话键（确保双向流量合并）
                session_tuple = tuple(sorted([
                    (packet_info['src_ip'], packet_info['src_port']),
                    (packet_info['dst_ip'], packet_info['dst_port'])
                ]))
                session_key = f"{session_tuple[0][0]}:{session_tuple[0][1]} ↔ {session_tuple[1][0]}:{session_tuple[1][1]} ({packet_info['protocol']})"
                
                self.session_stats[session_key]['bytes'] += packet_info['length']
                self.session_stats[session_key]['packets'] += 1
                if not self.session_stats[session_key]['start_time']:
                    self.session_stats[session_key]['start_time'] = packet_info['time']
                self.session_stats[session_key]['last_time'] = packet_info['time']
            
            # 更新应用层统计
            app_name = self._identify_app(packet_info)
            self.app_stats[app_name]['bytes'] += packet_info['length']
            self.app_stats[app_name]['packets'] += 1

    def _identify_app(self, packet_info):
        """识别应用层协议"""
        protocol = packet_info['protocol']
        dst_port = packet_info['dst_port']
        src_port = packet_info['src_port']
        
        # 常见端口到应用的映射
        port_app_map = {
            80: 'HTTP',
            443: 'HTTPS',
            53: 'DNS',
            22: 'SSH',
            21: 'FTP',
            25: 'SMTP',
            110: 'POP3',
            143: 'IMAP',
            3306: 'MySQL',
            5432: 'PostgreSQL',
            6379: 'Redis',
            27017: 'MongoDB',
            8080: 'HTTP-Alt',
            8443: 'HTTPS-Alt',
            3389: 'RDP',
            5900: 'VNC',
            1433: 'MSSQL',
            1521: 'Oracle',
        }
        
        for port in [dst_port, src_port]:
            if port in port_app_map:
                return port_app_map[port]
        
        if protocol in ['HTTP', 'HTTPS', 'DNS']:
            return protocol
        
        return f'{protocol}-Other'

    def start_capture(self, filter_str=None, count=0):
        """开始抓包"""
        
        if self.is_capturing:
            print("[PacketService] 抓包已在运行中")
            return {'status': 'already_running', 'message': '抓包已在进行中'}
        
        print("[PacketService] 开始初始化抓包...")
        self.stop_event.clear()
        self.is_capturing = True
        self.current_filter = filter_str
        
        def capture_thread():
            try:
                from scapy.all import sniff, conf
                from scapy.error import Scapy_Exception
                
                # 设置过滤器抓取特定类型的包
                bpf_filter = filter_str if filter_str else None
                print(f"[PacketService] BPF 过滤器: '{bpf_filter}'")
                

                # 抓包回调函数
                def packet_handler(packet):
                    if self.stop_event.is_set():
                        return
                    
                    packet_info = self._parse_packet(packet)
                    if packet_info:
                        with self.lock:
                            self.packet_list.append(packet_info)
                        self._update_stats(packet_info, packet)
                
                try:
                    sniff(
                        prn=packet_handler,
                        filter=bpf_filter,
                        count=count if count > 0 else 0,
                        store=False,
                        stop_filter=lambda x: self.stop_event.is_set()
                    )
    
                except Scapy_Exception as bpf_error:
                    # BPF语法错误会抛出 Scapy_Exception
                    print(f"[PacketService] BPF过滤器错误: {bpf_error}")
                    print(f"[PacketService] 请检查过滤器语法，常见格式: 'tcp', 'udp port 53', 'host 192.168.1.1'")
                    # 不重新抓包，直接结束
                except Exception as sniff_error:
                    print(f"[PacketService] 抓包过程错误: {sniff_error}")
                    import traceback
                    traceback.print_exc()

                
            except ImportError as e:
                print(f"[PacketService] 错误: scapy未安装 - {e}")
            except PermissionError as e:
                print(f"[PacketService] 权限错误: 需要管理员权限 - {e}")
            except Exception as e:
                print(f"[PacketService] 抓包线程初始化错误: {e}")
                import traceback
                traceback.print_exc()
            finally:
                print("[PacketService] 抓包线程结束")
                self.is_capturing = False
        
        # print("[PacketService] 启动抓包线程...")
        self.capture_thread = Thread(target=capture_thread, daemon=True)
        self.capture_thread.start()
        # print("[PacketService] 返回成功状态")
        return {'status': 'started', 'message': '抓包已开始'}

    def stop_capture(self):
        """停止抓包"""
        if not self.is_capturing:
            return {'status': 'not_running', 'message': '没有正在进行的抓包'}
        
        self.stop_event.set()
        self.is_capturing = False
        return {'status': 'stopped', 'message': '抓包已停止'}

    def get_capture_status(self):
        """获取抓包状态"""
        return {
            'is_running': self.is_capturing,
            'is_capturing': self.is_capturing,
            'packet_count': self.detailed_stats['total_packets'],
            'total_packets': self.detailed_stats['total_packets'],
            'total_bytes': self.detailed_stats['total_bytes'],
            'filter': self.current_filter
        }

    def get_packet_list(self, start=0, limit=PACKET_CAPTURE_CONFIG['MAX_PACKETS']):
        """获取实时包列表"""
        with self.lock:
            packets = list(self.packet_list)
            return {
                'total': len(packets),
                'packets': packets[start:start + limit] if start < len(packets) else []
            }

    def get_stats(self):
        """获取协议统计"""
        with self.lock:
            return self.packet_stats.copy()

    def get_protocol_distribution(self):
        """获取协议分布（用于饼图）"""
        with self.lock:
            total = sum(self.packet_stats.values())
            if total == 0:
                return []
            
            distribution = []
            colors = {
                'TCP': '#3b82f6',
                'UDP': '#10b981',
                'ICMP': '#f59e0b',
                'HTTP': '#ef4444',
                'HTTPS': '#8b5cf6',
                'DNS': '#ec4899',
                'ARP': '#06b6d4',
                'Other': '#6b7280'
            }
            
            for protocol, count in self.packet_stats.items():
                if count > 0:
                    distribution.append({
                        'protocol': protocol,
                        'name': protocol,
                        'value': count,
                        'count': count,
                        'percent': round(count / total * 100, 2),
                        'color': colors.get(protocol, '#6b7280')
                    })
            
            return sorted(distribution, key=lambda x: x['value'], reverse=True)

    def get_top_hosts(self, limit=10, sort_by='total'):
        """获取 Top 10 主机"""
        with self.lock:
            hosts = []
            for ip, stats in self.host_stats.items():
                total_bytes = stats['in_bytes'] + stats['out_bytes']
                total_packets = stats['in_packets'] + stats['out_packets']
                hosts.append({
                    'ip': ip,
                    'bytes_in': stats['in_bytes'],  # 前端用这个字段
                    'bytes_out': stats['out_bytes'],  # 前端用这个字段
                    'in_bytes': stats['in_bytes'],
                    'out_bytes': stats['out_bytes'],
                    'total_bytes': total_bytes,
                    'in_packets': stats['in_packets'],
                    'out_packets': stats['out_packets'],
                    'total_packets': total_packets,
                    'packet_count': total_packets,  # 前端用这个字段
                    'in_bytes_formatted': self._format_bytes(stats['in_bytes']),
                    'out_bytes_formatted': self._format_bytes(stats['out_bytes']),
                    'total_bytes_formatted': self._format_bytes(total_bytes)
                })
            
            # 排序
            if sort_by == 'in':
                hosts.sort(key=lambda x: x['in_bytes'], reverse=True)
            elif sort_by == 'out':
                hosts.sort(key=lambda x: x['out_bytes'], reverse=True)
            else:
                hosts.sort(key=lambda x: x['total_bytes'], reverse=True)
            
            return hosts[:limit]

    def get_top_sessions(self, limit=10):
        """获取 Top 10 会话"""
        with self.lock:
            sessions = []
            for session_key, stats in self.session_stats.items():
                # 解析session_key: "IP1:Port1 ↔ IP2:Port2 (Protocol)"
                try:
                    parts = session_key.split(' ↔ ')
                    if len(parts) == 2:
                        src_part = parts[0].strip()
                        dst_part_proto = parts[1].strip()
                        
                        # 分离目标和协议
                        if '(' in dst_part_proto:
                            dst_part, protocol = dst_part_proto.rsplit(' (', 1)
                            protocol = protocol.rstrip(')')
                        else:
                            dst_part = dst_part_proto
                            protocol = 'Unknown'
                        
                        # 分离IP和端口
                        src_ip, src_port = src_part.rsplit(':', 1) if ':' in src_part else (src_part, '')
                        dst_ip, dst_port = dst_part.rsplit(':', 1) if ':' in dst_part else (dst_part, '')
                    else:
                        src_ip = dst_ip = 'Unknown'
                        src_port = dst_port = ''
                        protocol = 'Unknown'
                except:
                    src_ip = dst_ip = 'Unknown'
                    src_port = dst_port = ''
                    protocol = 'Unknown'
                
                sessions.append({
                    'session': session_key,
                    'src_ip': src_ip,
                    'src_port': src_port,
                    'dst_ip': dst_ip,
                    'dst_port': dst_port,
                    'protocol': protocol,
                    'bytes': stats['bytes'],
                    'packets': stats['packets'],
                    'bytes_formatted': self._format_bytes(stats['bytes']),
                    'start_time': stats['start_time'],
                    'last_time': stats['last_time']
                })
            
            sessions.sort(key=lambda x: x['bytes'], reverse=True)
            return sessions[:limit]

    def get_app_distribution(self):
        """获取应用层分布"""
        with self.lock:
            apps = []
            total_bytes = sum(s['bytes'] for s in self.app_stats.values())
            
            # 应用颜色映射 - 扩展版
            app_colors = {
                'HTTP': '#ef4444',
                'HTTPS': '#06b6d4',
                'DNS': '#a855f7',
                'SSH': '#6366f1',
                'FTP': '#ec4899',
                'SMTP': '#14b8a6',
                'MySQL': '#f97316',
                'Redis': '#dc2626',
                'MongoDB': '#22c55e',
                'PostgreSQL': '#0ea5e9',
                'RDP': '#8b5cf6',
                'HTTP-Alt': '#f87171',
                'HTTPS-Alt': '#22d3ee',
                'POP3': '#fb923c',
                'IMAP': '#a3e635',
                'VNC': '#c084fc',
                'MSSQL': '#fbbf24',
                'Oracle': '#f472b6',
                'TCP-Other': '#3b82f6',
                'UDP-Other': '#10b981',
                'ICMP-Other': '#f59e0b',
                'ARP-Other': '#84cc16',
                'Other-Other': '#6b7280',
            }
            
            for app_name, stats in self.app_stats.items():
                if stats['bytes'] > 0:
                    apps.append({
                        'app': app_name,
                        'name': app_name,
                        'bytes': stats['bytes'],
                        'packets': stats['packets'],
                        'count': stats['packets'],
                        'value': stats['packets'],
                        'bytes_formatted': self._format_bytes(stats['bytes']),
                        'percent': round(stats['bytes'] / total_bytes * 100, 2) if total_bytes > 0 else 0,
                        'color': app_colors.get(app_name, '#6b7280')  # 默认灰色
                    })
            
            apps.sort(key=lambda x: x['bytes'], reverse=True)
            return apps[:20]

    def get_dns_queries(self, limit=20):
        """获取 DNS 查询统计"""
        with self.lock:
            queries = [
                {'domain': domain, 'count': count}
                for domain, count in self.dns_queries.items()
            ]
            queries.sort(key=lambda x: x['count'], reverse=True)
            return queries[:limit]

    def get_http_hosts(self, limit=20):
        """获取 HTTP Host 统计"""
        with self.lock:
            hosts = [
                {'host': host, 'count': count}
                for host, count in self.http_hosts.items()
            ]
            hosts.sort(key=lambda x: x['count'], reverse=True)
            return hosts[:limit]

    def get_tls_sni(self, limit=20):
        """获取 TLS SNI 统计"""
        with self.lock:
            snis = [
                {'sni': sni, 'count': count}
                for sni, count in self.tls_sni.items()
            ]
            snis.sort(key=lambda x: x['count'], reverse=True)
            return snis[:limit]

    def get_detailed_stats(self):
        """获取详细统计信息"""
        with self.lock:
            return {
                'total_packets': self.detailed_stats['total_packets'],
                'total_bytes': self.detailed_stats['total_bytes'],
                'total_bytes_formatted': self._format_bytes(self.detailed_stats['total_bytes']),
                'protocols': dict(self.detailed_stats['protocols']),
                'top_ports': dict(sorted(
                    self.detailed_stats['ports'].items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:10]),
                'top_src_ips': dict(sorted(
                    self.detailed_stats['src_ips'].items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:10]),
                'top_dst_ips': dict(sorted(
                    self.detailed_stats['dst_ips'].items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:10])
            }

    def get_all_analysis(self):
        """获取所有分析数据"""
        return {
            'capture_status': self.get_capture_status(),
            'packet_list': self.get_packet_list(start=0, limit=PACKET_CAPTURE_CONFIG['MAX_PACKETS']),
            'protocol_distribution': {'protocols': self.get_protocol_distribution()},
            'top_hosts': {'hosts': self.get_top_hosts()},
            'top_sessions': {'sessions': self.get_top_sessions()},
            'app_distribution': {'apps': self.get_app_distribution()},
            'dns_queries': {'queries': self.get_dns_queries()},
            'detailed_stats': self.get_detailed_stats()
        }

    def reset_stats(self):
        """重置所有统计数据"""
        with self.lock:
            self.packet_stats = {
                'TCP': 0, 'UDP': 0, 'ICMP': 0, 'HTTP': 0,
                'HTTPS': 0, 'DNS': 0, 'ARP': 0, 'Other': 0
            }
            self.packet_list.clear()
            self.traffic_history.clear()
            self.current_second_stats = {
                'in_bytes': 0, 'out_bytes': 0,
                'in_packets': 0, 'out_packets': 0,
                'timestamp': None
            }
            self.host_stats.clear()
            self.session_stats.clear()
            self.app_stats.clear()
            self.dns_queries.clear()
            self.http_hosts.clear()
            self.tls_sni.clear()
            self.detailed_stats = {
                'total_packets': 0,
                'total_bytes': 0,
                'protocols': defaultdict(int),
                'ports': defaultdict(int),
                'src_ips': defaultdict(int),
                'dst_ips': defaultdict(int)
            }

    def _format_bytes(self, bytes_val):
        """格式化字节数"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if bytes_val < 1024:
                return f"{bytes_val:.2f} {unit}"
            bytes_val /= 1024
        return f"{bytes_val:.2f} PB"


# 全局服务实例
packet_service = PacketService()
