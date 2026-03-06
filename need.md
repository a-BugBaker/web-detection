# 网络监测系统 - 课程设计报告

---

## 一、系统描述

### 1.1 项目概述

本项目是一个基于 **B/S 架构** 的网络监测系统，旨在为用户提供全面的网络状态监控、流量分析和数据包捕获功能。系统采用 **Flask** 作为后端框架，**React** 作为前端框架，结合 **SQL Server** 数据库实现数据持久化存储。

### 1.2 系统需求分析

#### 1.2.1 功能需求

| 功能模块 | 功能描述 |
|---------|---------|
| 用户认证 | 用户注册、登录、JWT Token 认证 |
| 实时流量监控 | 监控网络上传/下载速度，实时更新 |
| 网速测试 | 多线程并发测速，测量下载/上传速度、延迟和抖动 |
| 设备状态监控 | 监控网络接口负载状态 |
| 数据包捕获分析 | 实时抓包、协议分析、会话统计 |
| 预警系统 | 基于阈值的网络异常预警 |
| 历史数据查询 | 查询历史流量记录，生成统计报告 |
| 网络工具 | Ping 测试、数据导出 |

#### 1.2.2 非功能需求

- **性能要求**：实时数据更新间隔 5 秒，支持并发用户访问
- **安全性**：密码加密存储（bcrypt），JWT Token 认证
- **可用性**：直观的 Web 界面，响应式设计
- **可扩展性**：模块化设计，便于功能扩展

### 1.3 技术架构

```
┌─────────────────────────────────────────────────────────────┐
│                        前端 (React)                          │
│  ├── NetworkMonitor.jsx (主监控组件)                         │
│  ├── PacketCapture.jsx (抓包分析组件)                        │
│  └── CSS 样式文件                                            │
├─────────────────────────────────────────────────────────────┤
│                     HTTP/REST API                            │
├─────────────────────────────────────────────────────────────┤
│                      后端 (Flask)                            │
│  ├── routes/ (路由层)                                        │
│  │   ├── auth.py (认证路由)                                  │
│  │   ├── monitor.py (监控路由)                               │
│  │   ├── settings.py (设置路由)                              │
│  │   └── tools.py (工具路由)                                 │
│  ├── services/ (服务层)                                      │
│  │   ├── network_service.py (网络监控服务)                   │
│  │   └── packet_service.py (数据包服务)                      │
│  └── utils/ (工具层)                                         │
├─────────────────────────────────────────────────────────────┤
│                   SQL Server 数据库                          │
│  ├── Users (用户表)                                          │
│  └── TrafficHistory (流量历史表)                              │
└─────────────────────────────────────────────────────────────┘
```

### 1.4 开发环境

| 组件 | 技术/版本 |
|-----|---------|
| 后端语言 | Python 3.x |
| 后端框架 | Flask |
| 前端框架 | React 18 |
| 数据库 | SQL Server |
| 图表库 | Recharts |
| 抓包库 | Scapy |
| 系统监控 | psutil |

---

## 二、功能模块结构

### 2.1 系统整体架构图

```mermaid
graph TB
    subgraph 前端层
        A[React 应用] --> B[NetworkMonitor 组件]
        A --> C[PacketCapture 组件]
    end
    
    subgraph API层
        D[Flask 路由层]
        B --> D
        C --> D
    end
    
    subgraph 服务层
        D --> E[network_service]
        D --> F[packet_service]
        D --> G[auth_utils]
    end
    
    subgraph 数据层
        E --> H[(SQL Server)]
        F --> I[内存数据结构]
        H --> J[Users表]
        H --> K[TrafficHistory表]
    end
```

### 2.2 功能模块划分

```mermaid
graph LR
    A[网络监测系统] --> B[用户认证模块]
    A --> C[流量监控模块]
    A --> D[网速测试模块]
    A --> E[设备监控模块]
    A --> F[数据包捕获模块]
    A --> G[预警系统模块]
    A --> H[历史报告模块]
    A --> I[网络工具模块]
    
    B --> B1[登录]
    B --> B2[注册]
    B --> B3[Token验证]
    
    C --> C1[实时速度]
    C --> C2[流量图表]
    
    D --> D1[下载测速]
    D --> D2[上传测速]
    D --> D3[延迟抖动测试]
    
    E --> E1[网卡状态]
    E --> E2[负载统计]
    
    F --> F1[实时抓包]
    F --> F2[协议分析]
    F --> F3[会话统计]
    F --> F4[DNS统计]
    
    G --> G1[阈值设置]
    G --> G2[预警通知]
    
    H --> H1[数据查询]
    H --> H2[统计报告]
    
    I --> I1[Ping测试]
    I --> I2[数据导出]
```

### 2.3 各模块详细结构与流程

#### 2.3.1 用户认证模块

**模块结构图：**
```mermaid
graph TB
    subgraph 用户认证模块
        A[登录接口 /api/login] --> B{验证用户名密码}
        B -->|成功| C[生成JWT Token]
        B -->|失败| D[返回错误]
        C --> E[更新登录时间]
        E --> F[返回Token]
        
        G[注册接口 /api/register] --> H{检查用户名}
        H -->|已存在| I[返回错误]
        H -->|可用| J[密码加密]
        J --> K[插入数据库]
        K --> L[返回成功]
    end
```

**功能描述：**
- **登录功能**：接收用户名和密码，通过 bcrypt 验证密码，成功后生成 JWT Token（有效期24小时）
- **注册功能**：检查用户名唯一性，使用 bcrypt 加密密码后存储
- **Token 验证**：使用装饰器 `@token_required` 保护需要认证的 API

#### 2.3.2 流量监控模块

**流程图：**
```mermaid
flowchart TD
    A[后台监控线程启动] --> B[每5秒执行一次]
    B --> C[调用 psutil 获取网络IO]
    C --> D[计算下载/上传速度]
    D --> E[保存到内存队列]
    D --> F[保存到数据库]
    E --> G[前端轮询获取数据]
    G --> H[更新流量图表]
    
    subgraph 速度计算
        C --> C1[获取 bytes_recv]
        C --> C2[获取 bytes_sent]
        C1 --> C3[间隔1秒再次获取]
        C2 --> C3
        C3 --> C4[计算差值得速度]
    end
```

**功能描述：**
- 后台线程每 5 秒采集一次网络流量数据
- 使用 `psutil.net_io_counters()` 获取系统网络 I/O 统计
- 计算公式：`速度(Mbps) = (字节差 * 8) / 1,000,000`
- 数据同时保存到内存（用于实时显示）和数据库（用于历史查询）

#### 2.3.3 网速测试模块

**流程图：**
```mermaid
flowchart TD
    A[开始测速] --> B[选择最低延迟服务器]
    B --> C[多线程下载测试]
    C --> D[SSE推送下载进度]
    D --> E[下载完成]
    E --> F[多线程上传测试]
    F --> G[SSE推送上传进度]
    G --> H[上传完成]
    H --> I[Ping/Jitter测试]
    I --> J[返回完整结果]
    
    subgraph 下载测试
        C --> C1[分割目标文件大小]
        C1 --> C2[N个线程并发下载]
        C2 --> C3[Range请求分块下载]
        C3 --> C4[汇总计算速度]
    end
    
    subgraph 上传测试
        F --> F1[生成测试数据]
        F1 --> F2[M个线程并发上传]
        F2 --> F3[POST请求上传]
        F3 --> F4[汇总计算速度]
    end
```

**功能描述：**
- **服务器选择**：测试多个测速服务器，选择延迟最低的
- **下载测速**：50个线程并发下载256MB文件，使用HTTP Range请求
- **上传测速**：25个线程并发上传10MB数据
- **延迟测试**：基于 RFC 3550 标准计算抖动
- **进度推送**：使用 Server-Sent Events (SSE) 实时推送进度

#### 2.3.4 设备监控模块

**流程图：**
```mermaid
flowchart TD
    A[扫描网络设备] --> B[获取所有网络接口]
    B --> C[第一次采样获取流量]
    C --> D[等待采样间隔]
    D --> E[第二次采样获取流量]
    E --> F[计算各网卡吞吐量]
    F --> G[计算吞吐量占比]
    G --> H[检查是否超过阈值]
    H -->|超过| I[生成预警]
    H -->|未超过| J[正常显示]
    I --> K[返回设备列表]
    J --> K
```

**功能描述：**
- 遍历所有网络接口，获取 IP 地址和状态
- 计算每个网卡的吞吐量占总吞吐量的比例
- 支持设置预警阈值，超过阈值时生成预警通知

#### 2.3.5 数据包捕获模块

**结构图：**
```mermaid
graph TB
    subgraph 数据包捕获模块
        A[抓包控制] --> A1[开始抓包]
        A --> A2[停止抓包]
        A --> A3[重置统计]
        
        B[数据包解析] --> B1[以太网层解析]
        B --> B2[IP层解析]
        B --> B3[传输层解析]
        B --> B4[应用层解析]
        
        C[统计分析] --> C1[协议分布]
        C --> C2[Top主机]
        C --> C3[Top会话]
        C --> C4[DNS统计]
        C --> C5[应用层识别]
    end
```

**流程图：**
```mermaid
flowchart TD
    A[开始抓包] --> B{是否设置过滤器}
    B -->|是| C[应用BPF过滤器]
    B -->|否| D[抓取所有包]
    C --> E[Scapy sniff函数]
    D --> E
    E --> F[数据包回调函数]
    F --> G[解析数据包]
    G --> H[更新统计数据]
    H --> I[添加到包列表]
    I --> J{是否停止}
    J -->|否| E
    J -->|是| K[结束抓包]
```

**功能描述：**
- **抓包引擎**：基于 Scapy 库实现，支持 BPF 过滤器
- **协议解析**：支持 TCP、UDP、ICMP、ARP、DNS、HTTP、HTTPS 等协议
- **TLS SNI 提取**：从 ClientHello 消息中提取服务器名称指示
- **统计功能**：
  - 协议分布统计
  - Top 10 主机（按流量排序）
  - Top 10 会话（五元组）
  - DNS 查询统计
  - 应用层协议识别

#### 2.3.6 预警系统模块

**流程图：**
```mermaid
flowchart TD
    A[预警检查] --> B[网卡吞吐量检查]
    A --> C[流量比例检查]
    
    B --> B1{吞吐量 > 阈值?}
    B1 -->|是| B2[生成网卡预警]
    B1 -->|否| B3[正常]
    
    C --> C1{有峰值记录?}
    C1 -->|否| C2[跳过检查]
    C1 -->|是| C3{下行比例 > 阈值?}
    C3 -->|是| C4[生成下行预警]
    C3 -->|否| C5{上行比例 > 阈值?}
    C5 -->|是| C6[生成上行预警]
    C5 -->|否| C7[正常]
```

**功能描述：**
- **三种预警类型**：
  1. 网卡吞吐量占比超阈值
  2. 下行流量占峰值比例超阈值
  3. 上行流量占峰值比例超阈值
- 预警列表最多保留10条，采用滚动窗口
- 支持用户自定义各项阈值

#### 2.3.7 历史报告模块

**功能描述：**
- 支持查询最近1小时到7天的历史数据
- 计算统计指标：平均下载/上传速度、峰值下载/上传速度
- 使用面积图可视化展示历史趋势
- 自动清理7天前的旧数据

#### 2.3.8 网络工具模块

**Ping 测试流程：**
```mermaid
flowchart TD
    A[输入目标主机] --> B[执行系统ping命令]
    B --> C[解析输出结果]
    C --> D[提取RTT值]
    D --> E[计算统计数据]
    E --> F[返回结果]
    
    subgraph 统计计算
        E --> E1[最小延迟]
        E --> E2[最大延迟]
        E --> E3[平均延迟]
        E --> E4[丢包率]
    end
```

**数据导出功能：**
- 支持 JSON 和 CSV 格式导出
- 可导出流量数据、设备数据、数据包统计、预警信息
- 支持生成综合网络监控报告

### 2.4 前端组件结构

```mermaid
graph TB
    A[App.js] --> B[NetworkMonitor.jsx]
    
    B --> C[登录界面]
    B --> D[主界面]
    
    D --> E[顶部导航]
    D --> F[Tab导航]
    
    F --> G[仪表板Tab]
    F --> H[抓包分析Tab]
    F --> I[历史报告Tab]
    F --> J[网络工具Tab]
    F --> K[设置Tab]
    
    G --> G1[指标卡片]
    G --> G2[网络负载]
    G --> G3[实时流量图]
    G --> G4[设备负载图]
    G --> G5[设备列表]
    G --> G6[预警列表]
    
    H --> L[PacketCapture.jsx]
    L --> L1[控制栏]
    L --> L2[实时包列表]
    L --> L3[协议分布]
    L --> L4[Top主机]
    L --> L5[Top会话]
    L --> L6[DNS统计]
```

### 2.5 后端路由结构

```mermaid
graph TD
    A[Flask App] --> B["/api"]
    
    B --> C["auth_bp<br/>认证蓝图"]
    B --> D["monitor_bp<br/>监控蓝图"]
    B --> E["settings_bp<br/>设置蓝图"]
    B --> F["tools_bp<br/>工具蓝图"]
    
    C --> C1["POST /login"]
    C --> C2["POST /register"]
    
    D --> D1["GET /traffic"]
    D --> D2["GET /devices"]
    D --> D3["GET /alerts"]
    D --> D4["GET /speedtest"]
    D --> D5["GET /history"]
    D --> D6["GET /traffic-ratio"]
    D --> D7["/capture/*<br/>抓包相关"]
    
    E --> E1["GET /threshold"]
    E --> E2["POST /threshold"]
    
    F --> F1["POST /ping"]
    F --> F2["POST /export"]
    F --> F3["GET /export/report"]
```

---

## 三、主要模块的算法说明

### 3.1 网络流量计算算法

```python
def get_current_traffic(self):
    """
    实时流量监控算法
    原理：通过两次采样间隔内的字节数差值计算速度
    """
    # 第一次采样：获取系统网络IO计数器
    net_io_1 = psutil.net_io_counters()
    
    # 等待1秒
    time.sleep(1)
    
    # 第二次采样
    net_io_2 = psutil.net_io_counters()
    
    # 计算接收和发送的字节差
    bytes_recv = net_io_2.bytes_recv - net_io_1.bytes_recv
    bytes_sent = net_io_2.bytes_sent - net_io_1.bytes_sent
    
    # 转换为 Mbps (兆比特每秒)
    # 公式: 速度(Mbps) = 字节数 * 8(转为比特) / 1,000,000(转为兆)
    download_speed = round(bytes_recv * 8 / 1_000_000, 2)
    upload_speed = round(bytes_sent * 8 / 1_000_000, 2)
    
    return {'download': download_speed, 'upload': upload_speed}
```

### 3.2 RFC 3550 抖动计算算法

```python
def _calculate_rfc3550_jitter(self, rtts):
    """
    基于 RFC 3550 标准计算网络抖动
    
    算法原理：
    RFC 3550 定义了一种平滑的抖动计算方法，用于减少瞬时波动的影响
    
    公式: J(i) = J(i-1) + (|D(i)| - J(i-1)) / 16
    其中:
    - J(i) 是第i次计算后的抖动值
    - D(i) 是相邻两次RTT的差值
    - 1/16 是平滑因子，使抖动值不会剧烈变化
    """
    jitter = 0.0
    for i in range(1, len(rtts)):
        # 计算相邻RTT的绝对差值
        delay_delta = abs(rtts[i] - rtts[i-1])
        
        # RFC 3550 抖动平滑公式
        jitter = jitter + (delay_delta - jitter) / 16.0
        
    return jitter
```

### 3.3 多线程并发下载测速算法

```python
def stream_download_speed(self, chunk_size, target_size):
    """
    多线程并发下载测速算法
    
    设计思路：
    1. 将目标文件大小分割给N个线程
    2. 每个线程使用HTTP Range请求下载指定范围
    3. 主线程汇总所有线程的进度计算总速度
    """
    THREAD_COUNT = 50  # 并发线程数
    part_size = target_size // THREAD_COUNT  # 每个线程负责的大小
    thread_progress = [0] * THREAD_COUNT  # 各线程进度
    
    def download_worker(thread_index, start_byte, end_byte):
        """子线程工作函数"""
        # 构造Range请求头，实现分段下载
        headers = {'Range': f'bytes={start_byte}-{end_byte}'}
        req = urllib.request.Request(download_url, headers=headers)
        
        with urllib.request.urlopen(req) as response:
            total_read = 0
            while total_read < (end_byte - start_byte + 1):
                chunk = response.read(chunk_size)
                if not chunk:
                    break
                total_read += len(chunk)
                thread_progress[thread_index] = total_read
    
    # 创建线程池并分配任务
    executor = ThreadPoolExecutor(max_workers=THREAD_COUNT)
    for i in range(THREAD_COUNT):
        start = i * part_size
        end = start + part_size - 1 if i < THREAD_COUNT-1 else target_size-1
        executor.submit(download_worker, i, start, end)
    
    # 主循环：监控进度并计算速度
    start_time = time.time()
    while not all_done:
        downloaded = sum(thread_progress)
        elapsed = time.time() - start_time
        speed = (downloaded * 8) / (elapsed * 1_000_000)  # Mbps
        yield {'progress': downloaded/target_size*100, 'speed': speed}
```

### 3.4 TLS SNI 提取算法

```python
def _extract_tls_sni(self, data):
    """
    从 TLS ClientHello 中提取 SNI (Server Name Indication)
    
    TLS握手结构解析：
    1. Record Layer: 类型(1) + 版本(2) + 长度(2) = 5字节
    2. Handshake Header: 类型(1) + 长度(3) = 4字节
    3. ClientHello: 版本(2) + Random(32) + SessionID(变长) + ...
    4. Extensions: 在ClientHello末尾，包含SNI扩展
    """
    # 验证 TLS Record Layer
    if data[0] != 0x16:  # 0x16 = Handshake
        return None
    
    # 验证 Handshake 类型
    if data[5] != 0x01:  # 0x01 = ClientHello
        return None
    
    # 跳过固定字段到达 Extensions 区域
    pos = 5 + 4 + 2 + 32  # Record + Handshake + Version + Random
    
    # 跳过变长字段
    session_id_len = data[pos]
    pos += 1 + session_id_len
    
    cipher_len = (data[pos] << 8) | data[pos + 1]
    pos += 2 + cipher_len
    
    comp_len = data[pos]
    pos += 1 + comp_len
    
    # 解析 Extensions
    ext_total_len = (data[pos] << 8) | data[pos + 1]
    pos += 2
    
    # 遍历找到 SNI 扩展 (type = 0x0000)
    while pos < ext_end:
        ext_type = (data[pos] << 8) | data[pos + 1]
        ext_len = (data[pos + 2] << 8) | data[pos + 3]
        pos += 4
        
        if ext_type == 0x0000:  # SNI Extension
            # 提取域名
            name_len = (data[pos + 3] << 8) | data[pos + 4]
            return data[pos + 5:pos + 5 + name_len].decode('utf-8')
        
        pos += ext_len
    
    return None
```

### 3.5 网卡吞吐量占比计算算法

```python
def scan_network_devices(self):
    """
    计算各网卡吞吐量占总吞吐量的比例
    
    算法思路：
    1. 两次采样获取各网卡的流量数据
    2. 计算采样间隔内的吞吐量
    3. 计算每个网卡占总吞吐量的百分比
    """
    # 第一次采样 - 获取每个网卡的数据
    net_io_1 = psutil.net_io_counters(pernic=True)
    time.sleep(sample_interval)
    # 第二次采样
    net_io_2 = psutil.net_io_counters(pernic=True)
    
    # 计算每个网卡的吞吐量
    interface_throughput = {}
    total_throughput = 0
    
    for interface in net_io_2:
        bytes_recv = net_io_2[interface].bytes_recv - net_io_1[interface].bytes_recv
        bytes_sent = net_io_2[interface].bytes_sent - net_io_1[interface].bytes_sent
        throughput = (bytes_recv + bytes_sent) / sample_interval
        interface_throughput[interface] = throughput
        total_throughput += throughput
    
    # 计算占比
    for interface in interface_throughput:
        if total_throughput > 0:
            load = (interface_throughput[interface] / total_throughput) * 100
        else:
            load = 0
```

### 3.6 JWT Token 认证算法

```python
def generate_token(user_id, username):
    """
    生成 JWT Token
    
    Token 结构：
    - Header: 算法和类型 {"alg": "HS256", "typ": "JWT"}
    - Payload: 用户信息和过期时间
    - Signature: 使用密钥对Header和Payload签名
    """
    payload = {
        'user_id': user_id,
        'username': username,
        'exp': datetime.now(timezone.utc) + timedelta(hours=24)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')

def verify_token(token):
    """
    验证 JWT Token
    
    验证流程：
    1. 解码Token
    2. 验证签名是否正确
    3. 检查是否过期
    """
    try:
        data = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        return data
    except jwt.ExpiredSignatureError:
        return None  # Token已过期
    except jwt.InvalidTokenError:
        return None  # Token无效
```

### 3.7 数据包协议识别算法

```python
def _parse_packet(self, packet):
    """
    数据包解析算法
    
    解析层次：
    1. 以太网层 - MAC地址
    2. 网络层 - IP地址
    3. 传输层 - 端口号、协议标识
    4. 应用层 - HTTP/DNS等协议特征
    """
    packet_info = {'protocol': 'Other'}
    
    # 以太网层
    if packet.haslayer(Ether):
        packet_info['src_mac'] = packet[Ether].src
        packet_info['dst_mac'] = packet[Ether].dst
    
    # IP层
    if packet.haslayer(IP):
        packet_info['src_ip'] = packet[IP].src
        packet_info['dst_ip'] = packet[IP].dst
    
    # 传输层 - TCP
    if packet.haslayer(TCP):
        tcp = packet[TCP]
        packet_info['protocol'] = 'TCP'
        packet_info['src_port'] = tcp.sport
        packet_info['dst_port'] = tcp.dport
        
        # 应用层协议识别 - 基于端口号
        if tcp.dport == 80 or tcp.sport == 80:
            packet_info['protocol'] = 'HTTP'
        elif tcp.dport == 443 or tcp.sport == 443:
            packet_info['protocol'] = 'HTTPS'
    
    # 传输层 - UDP
    elif packet.haslayer(UDP):
        udp = packet[UDP]
        packet_info['protocol'] = 'UDP'
        
        # DNS识别
        if udp.dport == 53 or udp.sport == 53:
            packet_info['protocol'] = 'DNS'
    
    return packet_info
```

---

## 四、运行结果

（此部分留空，待实际运行后补充截图和说明）

---

## 五、课程设计总结

### 5.1 遇到的问题及解决过程

#### 问题1：网速测试结果不准确

**问题描述**：最初使用单线程下载测速，测出的网速远低于实际带宽。

**原因分析**：单个HTTP连接受到服务器端限速和网络拥塞控制的影响，无法充分利用带宽。

**解决方案**：
1. 改用多线程并发下载，50个线程同时请求
2. 使用HTTP Range请求实现分段下载
3. 选择延迟最低的测速服务器

**体会**：网络测速的核心在于"榨干"带宽，需要并发连接和大数据量测试。

#### 问题2：实时数据更新导致页面卡顿

**问题描述**：前端频繁更新大量数据导致渲染性能问题。

**原因分析**：每次更新都重新渲染整个组件树，且数据包列表可能有数千条记录。

**解决方案**：
1. 使用 React 的 `useCallback` 和 `useMemo` 优化渲染
2. 数据包列表使用 `deque` 限制最大数量
3. 添加"暂停"功能，允许用户冻结更新

#### 问题3：TLS SNI 提取失败

**问题描述**：初始的SNI提取代码使用 `find()` 方法，经常提取到乱码。

**原因分析**：简单的字符串匹配可能匹配到数据包中的随机字节，而非真正的SNI。

**解决方案**：按照TLS协议规范，逐字节解析ClientHello消息结构，精确定位SNI扩展位置。

#### 问题4：跨域访问被阻止

**问题描述**：前端 (localhost:3000) 访问后端 (localhost:5000) 时被CORS策略阻止。

**解决方案**：在Flask应用中配置 `flask-cors`：
```python
CORS(app)  # 允许所有来源
```

### 5.2 课程设计的收获

1. **全栈开发能力**：通过本项目，掌握了前后端分离的开发模式，理解了 REST API 设计原则。

2. **网络编程知识**：
   - 深入理解了 TCP/IP 协议栈
   - 掌握了数据包捕获和解析技术
   - 学会了使用 psutil 进行系统监控

3. **异步编程**：
   - 理解了前端的异步请求机制
   - 掌握了 SSE (Server-Sent Events) 实现实时推送
   - 学会了 Python 多线程并发编程

4. **安全意识**：
   - 密码不能明文存储，需要加密
   - API 需要认证保护
   - 输入需要验证，防止注入攻击

### 5.3 对程序开发的认识与思考

1. **模块化设计的重要性**：将系统划分为认证、监控、抓包、工具等独立模块，使代码更易维护和扩展。每个模块专注于单一职责，遵循"高内聚、低耦合"原则。

2. **用户体验优先**：
   - 实时进度反馈让用户了解系统状态
   - 错误信息要清晰明确
   - 界面设计要直观易用

3. **性能与资源的平衡**：
   - 数据采集频率要权衡实时性和资源消耗
   - 历史数据需要定期清理，防止数据库膨胀
   - 内存数据结构要设置容量上限

4. **防御性编程**：
   - 对外部输入进行校验
   - 异常情况要妥善处理
   - 日志记录便于问题排查

5. **持续改进**：软件开发是迭代的过程，初版功能基本实现后，还需要根据实际使用情况不断优化和完善。

---

## 六、参考文献

[1] Flask 官方文档. https://flask.palletsprojects.com/

[2] React 官方文档. https://react.dev/

[3] Scapy 官方文档. https://scapy.net/

[4] psutil 文档. https://psutil.readthedocs.io/

[5] RFC 3550 - RTP: A Transport Protocol for Real-Time Applications. https://www.rfc-editor.org/rfc/rfc3550

[6] RFC 6066 - Transport Layer Security (TLS) Extensions. https://www.rfc-editor.org/rfc/rfc6066

[7] Recharts - React 图表库. https://recharts.org/

[8] JWT 官方介绍. https://jwt.io/introduction

[9] bcrypt - 密码哈希算法. https://en.wikipedia.org/wiki/Bcrypt

[10] Server-Sent Events 规范. https://html.spec.whatwg.org/multipage/server-sent-events.html

---

**文档撰写日期**：2026年1月29日

**项目技术栈**：Python Flask + React + SQL Server + Scapy
