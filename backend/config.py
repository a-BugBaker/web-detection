"""
配置文件 - 集中管理所有配置项
"""

# 数据库配置
DB_CONFIG = {
    'server': 'localhost',
    'database': 'NetworkMonitor',
    'driver': '{ODBC Driver 17 for SQL Server}'
}

# JWT配置
JWT_CONFIG = {
    'secret_key': 'shjhfgh485ynvgb45y6rtfgh56y7u8i9op',
    'algorithm': 'HS256',
    'expiration_hours': 24
}

# 监控配置
MONITOR_CONFIG = {
    'default_threshold': 85,        # 默认网卡吞吐量占比阈值
    'download_ratio_threshold': 80, # 下行流量占峰值比例阈值
    'upload_ratio_threshold': 80,   # 上行流量占峰值比例阈值
    'traffic_history_size': 100,    # 流量历史记录数量
    'alert_max_count': 10,          # 最大预警数量
    'update_interval': 5,           # 更新间隔（秒）
    'interface_sample_interval': 1  # 网卡吞吐量采样间隔（秒）
}

# Flask配置
FLASK_CONFIG = {
    'host': '0.0.0.0',
    'port': 5000,
    'debug': True
}

# 网速测试配置
SPEEDTEST_CONFIG = {
    'DOWNLOAD_THREAD_COUNT': 50 ,
    'UPLOAD_THREAD_COUNT': 25,  # 降低上传线程数，避免服务器拒绝
    'DOWNLOAD_TARGET_SIZE':256*1024*1024,
    'UPLOAD_TARGET_SIZE':10*1024*1024,  # 降低上传数据量到50MB，提高成功率
    'DOC':'/10GB.zip',
    'hostname_list' : [
    "http://zgb-speedtest-1.tele2.net/",
    "http://ada345-speedtest-1.tele2.net/",
    "http://bks4-speedtest-1.tele2.net/",
    "http://vln038-speedtest-1.tele2.net/",
    "http://bck-speedtest-1.tele2.net/",
    "http://stb-speedtest-1.tele2.net/"
    ],
    'CHUNK_SIZE': 512 * 1024,  # 512KB per chunk
    'DOWNLOAD_TIMEOUT': 180,  # 下载超时 120s
    'UPLOAD_TIMEOUT': 180,  # 上传超时 120s
}

# 抓包配置
PACKET_CAPTURE_CONFIG = {
    'MAX_PACKETS': 5000
 } # 最大抓包数量