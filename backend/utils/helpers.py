"""
通用工具函数
"""

import subprocess
import platform
import re
import statistics
import datetime
import csv
import io
import json


def get_timestamp():
    """获取当前时间戳字符串"""
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def get_time_only():
    """获取当前时间（仅时分秒）"""
    return datetime.datetime.now().strftime('%H:%M:%S')


def ping_host(host, count=4):
    """
    Ping指定主机
    参数:
        host: 目标IP或域名
        count: ping次数
    返回: {
        'success': bool,
        'host': str,
        'packets_sent': int,
        'packets_received': int,
        'packet_loss': float,
        'min_rtt': float,
        'max_rtt': float,
        'avg_rtt': float,
        'rtts': list
    }
    """
    system = platform.system()

    # 根据系统构建命令
    if system == 'Windows':
        cmd = ['ping', '-n', str(count), host]
        pattern = r'时间[=<]\s*(\d+)\s*ms'
        loss_pattern = r'丢失\s*=\s*(\d+)'
    else:
        cmd = ['ping', '-c', str(count), host]
        pattern = r'time=(\d+\. ?\d*)\s*ms'
        loss_pattern = r'(\d+)%\s*packet loss'

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        output, error = proc.communicate(timeout=30)

        # 解析RTT
        rtts = [float(x) for x in re.findall(pattern, output)]

        # 解析丢包
        loss_match = re.search(loss_pattern, output)

        if rtts:
            return {
                'success': True,
                'host': host,
                'packets_sent': count,
                'packets_received': len(rtts),
                'packet_loss': round((count - len(rtts)) / count * 100, 2),
                'min_rtt': round(min(rtts), 2),
                'max_rtt': round(max(rtts), 2),
                'avg_rtt': round(statistics.mean(rtts), 2),
                'rtts': rtts
            }
        else:
            return {
                'success': False,
                'host': host,
                'error': '目标主机不可达',
                'packets_sent': count,
                'packets_received': 0,
                'packet_loss': 100
            }

    except subprocess.TimeoutExpired:
        return {
            'success': False,
            'host': host,
            'error': '请求超时'
        }
    except Exception as e:
        return {
            'success': False,
            'host': host,
            'error': str(e)
        }


def export_to_csv(data, fields):
    """
    将数据导出为CSV格式
    参数:
        data: 数据列表（字典列表）
        fields: 字段名列表
    返回: CSV字符串
    """
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerows(data)
    return output.getvalue()


def export_to_json(data):
    """
    将数据导出为JSON格式
    参数: data - 数据对象
    返回: JSON字符串
    """
    return json.dumps(data, ensure_ascii=False, indent=2)