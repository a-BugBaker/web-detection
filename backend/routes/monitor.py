"""
监控相关路由
"""

from flask import Blueprint, request, jsonify, stream_with_context
from utils.auth_utils import token_required
from services.network_service import network_service
from services.packet_service import packet_service

monitor_bp = Blueprint('monitor', __name__)


@monitor_bp.route('/traffic', methods=['GET'])
@token_required
def get_traffic(current_user, user_id):
    """
    获取实时网络流量
    返回: {'current': {... }, 'history': [...]}
    """
    # 获取当前速度（从内存中获取最新的，而不是重新测量）
    if network_service.traffic_history:
        current_speed = network_service.traffic_history[-1]  # 获取最新一条
    else:
        current_speed = network_service.get_current_traffic()

    # 不再在这里保存到数据库，后台线程已经在保存了

    return jsonify({
        'current': current_speed,
        'history': list(network_service.traffic_history)
    })


@monitor_bp.route('/devices', methods=['GET'])
@token_required
def get_devices(current_user, user_id):
    """获取所有网络设备状态"""
    devices = network_service.scan_network_devices()
    return jsonify(devices)


@monitor_bp.route('/alerts', methods=['GET'])
@token_required
def get_alerts(current_user, user_id):
    """获取所有预警信息"""
    return jsonify(network_service.alert_list)


@monitor_bp.route('/speedtest', methods=['GET'])
def speed_test():
    import json
    from flask import Response
    from utils.auth_utils import verify_token
    
    # 从URL参数获取token
    token = request.args.get('token')
    if not token:
        return jsonify({'error': 'Token required'}), 401
    
    # 验证token
    payload = verify_token(token)
    if not payload:
        return jsonify({'error': 'Invalid token'}), 401
    
    def format_event(payload):
        return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

    def map_overall_progress(segment, segment_percent):
        segments = {
            'preparing': (0, 5),
            'download': (5, 50),
            'upload': (55, 40),
            'latency': (95, 5)
        }
        start, span = segments.get(segment, (0, 100))
        return round(start + (segment_percent / 100.0) * span, 2)

    def generate_progress():
        """生成器函数，实时推送下载/上传进度"""
        download_summary = {'download': 0, 'download_time': 0}
        upload_summary = {'upload': 0, 'upload_time': 0}

        yield format_event({
            'stage': 'preparing',
            'type': 'init',
            'message': '正在确定测速服务器...',
            'progress': map_overall_progress('preparing', 50),
            'download_progress': 0,
            'upload_progress': 0
        })

        network_service.get_min_latency_host()
        # print(f"[SpeedTest] 选择的测速服务器: {network_service.speedtest_server['host']}")
        

        for event in network_service.stream_download_speed():
            if event['stage'] == 'download_error':
                yield format_event({
                    'stage': 'error',
                    'type': 'download',
                    'message': event.get('error', '下载阶段失败'),
                    'progress': map_overall_progress('download', event.get('progress', 0)),
                    'download_progress': event.get('progress', 0),
                    'upload_progress': 0
                })
                return

            payload = {
                'stage': event['stage'],
                'type': 'download',
                'server': event.get('server'),
                'progress': map_overall_progress('download', event.get('progress', 0)),
                'download_progress': event.get('progress', 0),
                'upload_progress': 0
            }

            if event['stage'] == 'download_progress':
                payload['instant_speed'] = event.get('instant_speed')
                payload['elapsed'] = event.get('elapsed')

            if event['stage'] == 'download_complete':
                download_summary['download'] = event.get('download', 0)
                download_summary['download_time'] = event.get('download_time', 0)
                payload.update(download_summary)

            yield format_event(payload)

        for event in network_service.stream_upload_speed():
            if event['stage'] == 'upload_error':
                yield format_event({
                    'stage': 'error',
                    'type': 'upload',
                    'message': event.get('error', '上传阶段失败'),
                    'progress': map_overall_progress('upload', event.get('progress', 0)),
                    'download_progress': 100,
                    'upload_progress': event.get('progress', 0)
                })
                return

            if event['stage'] == 'upload_warning':
                yield format_event({
                    'stage': 'upload_warning',
                    'type': 'upload',
                    'message': event.get('error', '上传节点不可用，正在切换备用服务器...'),
                    'progress': map_overall_progress('upload', 0),
                    'download_progress': 100,
                    'upload_progress': 0,
                    'server': event.get('server')
                })
                continue

            payload = {
                'stage': event['stage'],
                'type': 'upload',
                'server': event.get('server'),
                'progress': map_overall_progress('upload', event.get('progress', 0)),
                'download_progress': 100,
                'upload_progress': event.get('progress', 0)
            }

            if event['stage'] == 'upload_progress':
                payload['instant_speed'] = event.get('instant_speed')
                payload['elapsed'] = event.get('elapsed')

            if event['stage'] == 'upload_complete':
                upload_summary['upload'] = event.get('upload', 0)
                upload_summary['upload_time'] = event.get('upload_time', 0)
                payload.update(upload_summary)

            yield format_event(payload)

        yield format_event({
            'stage': 'latency',
            'type': 'latency',
            'message': '测量延迟与抖动...',
            'progress': map_overall_progress('latency', 50),
            'download_progress': 100,
            'upload_progress': 100
        })

        ping_jitter = network_service.measure_ping_jitter(count=10)

  
        history = network_service.get_traffic_history(hours=1)

        # 计算统计信息
        if history:
            downloads = [h['download'] for h in history]
            uploads = [h['upload'] for h in history]
            max_download = max(downloads)
            max_upload = max(uploads)
         # 更新峰值网速记录
            network_service.update_peak_speed(
                max_download,
                max_upload
            )


        yield format_event({
            'stage': 'complete',
            'type': 'complete',
            'progress': 100,
            'download_progress': 100,
            'upload_progress': 100,
            'download': download_summary['download'],
            'download_time': download_summary['download_time'],
            'upload': upload_summary['upload'],
            'upload_time': upload_summary['upload_time'],
            'ping': ping_jitter['ping'],
            'jitter': ping_jitter['jitter']
        })

    return Response(stream_with_context(generate_progress()), mimetype='text/event-stream', headers={
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',
        'Access-Control-Allow-Origin': '*'
    })


@monitor_bp.route('/history', methods=['GET'])
@token_required
def get_history(current_user, user_id):
    """
    获取历史流量数据
    参数: hours - 查询最近多少小时（默认24）
    """
    hours = request.args.get('hours', 24, type=int)

    if hours < 1:
        hours = 1
    elif hours > 168:  # 最多7天
        hours = 168

    # 查询数据库中的历史数据（包括系统自动采集的数据）
    history = network_service.get_traffic_history(hours=hours, user_id=user_id)

    # 计算统计信息
    if history:
        downloads = [h['download'] for h in history]
        uploads = [h['upload'] for h in history]
        avg_download = sum(downloads) / len(downloads)
        avg_upload = sum(uploads) / len(uploads)
        max_download = max(downloads)
        max_upload = max(uploads)
    else:
        avg_download = avg_upload = max_download = max_upload = 0

    return jsonify({
        'data': history,
        'count': len(history),
        'hours': hours,
        'statistics': {
            'avg_download': round(avg_download, 2),
            'avg_upload': round(avg_upload, 2),
            'max_download': round(max_download, 2),
            'max_upload': round(max_upload, 2)
        }
    })


@monitor_bp.route('/traffic-ratio', methods=['GET'])
@token_required
def get_traffic_ratio(current_user, user_id):
    """
    获取当前流量与峰值网速的比例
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
    return jsonify(network_service.get_traffic_ratio())





# ===抓包===

@monitor_bp.route('/capture/start', methods=['POST'])
@token_required
def start_capture(current_user, user_id):
    """开始抓包"""
    print(f"[DEBUG] 收到抓包请求，用户: {current_user}")
    data = request.get_json() or {}
    filter_str = data.get('filter', '') # 去除首尾空格
    count = data.get('count', 0)  # 0表示持续抓包
    
    print(f"[DEBUG] 抓包参数 - filter: '{filter_str}', count: {count}")
    
    if data.get('reset', True):
        packet_service.reset_stats()
    
    # 如果filter_str为空字符串，传None给后端
    filter_to_use = filter_str if filter_str else None
    result = packet_service.start_capture(filter_str=filter_to_use, count=count)
    print(f"[DEBUG] 抓包结果: {result}")
    return jsonify(result)


@monitor_bp.route('/capture/stop', methods=['POST'])
@token_required
def stop_capture(current_user, user_id):
    """停止抓包"""
    result = packet_service.stop_capture()
    return jsonify(result)


@monitor_bp.route('/capture/status', methods=['GET'])
@token_required
def get_capture_status(current_user, user_id):
    """获取抓包状态"""
    return jsonify(packet_service.get_capture_status())


@monitor_bp.route('/capture/packets', methods=['GET'])
@token_required
def get_packet_list(current_user, user_id):
    """获取实时包列表"""
    start = request.args.get('start', 0, type=int)
    limit = request.args.get('limit', 100, type=int)
    return jsonify(packet_service.get_packet_list(start=start, limit=limit))


@monitor_bp.route('/capture/protocol-distribution', methods=['GET'])
@token_required
def get_protocol_distribution(current_user, user_id):
    """获取协议分布（饼图数据）"""
    return jsonify(packet_service.get_protocol_distribution())



@monitor_bp.route('/capture/top-hosts', methods=['GET'])
@token_required
def get_top_hosts(current_user, user_id):
    """获取 Top 10 主机"""
    limit = request.args.get('limit', 10, type=int)
    sort_by = request.args.get('sort', 'total')  # total, in, out
    return jsonify(packet_service.get_top_hosts(limit=limit, sort_by=sort_by))


@monitor_bp.route('/capture/top-sessions', methods=['GET'])
@token_required
def get_top_sessions(current_user, user_id):
    """获取 Top 10 会话"""
    limit = request.args.get('limit', 10, type=int)
    return jsonify(packet_service.get_top_sessions(limit=limit))


@monitor_bp.route('/capture/app-distribution', methods=['GET'])
@token_required
def get_app_distribution(current_user, user_id):
    """获取应用层分布"""
    return jsonify(packet_service.get_app_distribution())


@monitor_bp.route('/capture/dns-queries', methods=['GET'])
@token_required
def get_dns_queries(current_user, user_id):
    """获取 DNS 查询统计"""
    limit = request.args.get('limit', 20, type=int)
    return jsonify(packet_service.get_dns_queries(limit=limit))


@monitor_bp.route('/capture/http-hosts', methods=['GET'])
@token_required
def get_http_hosts(current_user, user_id):
    """获取 HTTP Host 统计"""
    limit = request.args.get('limit', 20, type=int)
    return jsonify(packet_service.get_http_hosts(limit=limit))


@monitor_bp.route('/capture/tls-sni', methods=['GET'])
@token_required
def get_tls_sni(current_user, user_id):
    """获取 TLS SNI 统计"""
    limit = request.args.get('limit', 20, type=int)
    return jsonify(packet_service.get_tls_sni(limit=limit))


@monitor_bp.route('/capture/all', methods=['GET'])
@token_required
def get_all_capture_data(current_user, user_id):
    """获取所有抓包分析数据（一次性获取）"""
    return jsonify(packet_service.get_all_analysis())


@monitor_bp.route('/capture/reset', methods=['POST'])
@token_required
def reset_capture_stats(current_user, user_id):
    """重置抓包统计"""
    packet_service.reset_stats()
    return jsonify({'status': 'success', 'message': '统计已重置'})