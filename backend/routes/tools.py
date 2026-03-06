"""
工具相关路由 - Ping测试和数据导出
"""

from flask import Blueprint, request, jsonify, Response
from utils.auth_utils import token_required
from utils.helpers import ping_host, export_to_csv, export_to_json
from services.network_service import network_service
from services.packet_service import packet_service
import datetime

tools_bp = Blueprint('tools', __name__)


@tools_bp.route('/ping', methods=['POST'])
@token_required
def ping_test(current_user, user_id):
    """
    网络连通性测试（Ping）
    请求: {"host": "8.8.8.8", "count": 4}
    返回: {
        'success': true,
        'host': '8.8.8. 8',
        'packets_sent': 4,
        'packets_received': 4,
        'packet_loss': 0,
        'min_rtt': 10. 5,
        'max_rtt': 15.2,
        'avg_rtt': 12.3
    }
    """
    data = request.get_json()
    host = data.get('host', '8.8.8.8')
    count = data.get('count', 4)

    # 验证参数
    if not host:
        return jsonify({'message': '请提供目标主机地址'}), 400

    # 限制ping次数（防止滥用）
    if count < 1:
        count = 1
    elif count > 10:
        count = 10

    # 执行ping测试
    result = ping_host(host, count)

    return jsonify(result)


@tools_bp.route('/export', methods=['POST'])
@token_required
def export_data(current_user, user_id):
    """
    数据导出功能
    请求: {
        "type": "traffic" | "packets" | "devices" | "alerts" | "all",
        "format": "json" | "csv",
        "hours": 24  (仅对traffic有效)
    }
    返回: 导出的数据文件
    """
    data = request.get_json()
    export_type = data.get('type', 'all')
    export_format = data.get('format', 'json')
    hours = data.get('hours', 24)

    # 收集数据
    export_data = {}

    if export_type in ['traffic', 'all']:
        export_data['traffic'] = {
            'current': network_service.get_current_traffic(),
            'history': network_service.get_traffic_history(user_id, hours),
            'realtime_history': list(network_service.traffic_history)
        }

    if export_type in ['packets', 'all']:
        export_data['packets'] = packet_service.get_stats()

    if export_type in ['devices', 'all']:
        export_data['devices'] = network_service.scan_network_devices()

    if export_type in ['alerts', 'all']:
        export_data['alerts'] = network_service.alert_list

    # 添加元数据
    export_data['metadata'] = {
        'exported_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'exported_by': current_user,
        'export_type': export_type,
        'hours_range': hours if export_type in ['traffic', 'all'] else None
    }

    # 根据格式导出
    if export_format == 'csv':
        # CSV格式只支持单一类型导出
        if export_type == 'traffic' and export_data.get('traffic', {}).get('history'):
            csv_data = export_to_csv(
                export_data['traffic']['history'],
                ['timestamp', 'download', 'upload']
            )
            return Response(
                csv_data,
                mimetype='text/csv',
                headers={
                    'Content-Disposition': f'attachment; filename=traffic_export_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
                }
            )
        elif export_type == 'devices' and export_data.get('devices'):
            csv_data = export_to_csv(
                export_data['devices'],
                ['id', 'name', 'ip', 'status', 'load']
            )
            return Response(
                csv_data,
                mimetype='text/csv',
                headers={
                    'Content-Disposition': f'attachment; filename=devices_export_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
                }
            )
        else:
            # 其他类型或all使用JSON
            export_format = 'json'

    # JSON格式
    json_data = export_to_json(export_data)
    return Response(
        json_data,
        mimetype='application/json',
        headers={
            'Content-Disposition': f'attachment; filename=network_export_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        }
    )


@tools_bp.route('/export/report', methods=['GET'])
@token_required
def generate_report(current_user, user_id):
    """
    生成综合报告（JSON格式）
    返回完整的网络监控报告
    """
    # 获取历史数据
    history = network_service.get_traffic_history(user_id, 24)

    # 计算统计
    if history:
        downloads = [h['download'] for h in history]
        uploads = [h['upload'] for h in history]

        stats = {
            'download': {
                'avg': round(sum(downloads) / len(downloads), 2),
                'max': round(max(downloads), 2),
                'min': round(min(downloads), 2)
            },
            'upload': {
                'avg': round(sum(uploads) / len(uploads), 2),
                'max': round(max(uploads), 2),
                'min': round(min(uploads), 2)
            }
        }
    else:
        stats = {'download': {}, 'upload': {}}

    report = {
        'report_title': '网络监控报告',
        'generated_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'generated_by': current_user,
        'summary': {
            'total_records': len(history),
            'time_range': '最近24小时',
            'devices_online': len([d for d in network_service.scan_network_devices() if d['status'] == 'online']),
            'active_alerts': len(network_service.alert_list),
            'current_threshold': network_service.get_threshold()
        },
        'traffic_statistics': stats,
        'packet_distribution': packet_service.get_stats(),
        'alerts': network_service.alert_list
    }

    return jsonify(report)