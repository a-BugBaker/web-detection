"""
设置相关路由
"""

from flask import Blueprint, request, jsonify
from utils.auth_utils import token_required
from services.network_service import network_service
from database import get_db_connection

settings_bp = Blueprint('settings', __name__)


@settings_bp.route('/threshold', methods=['GET'])
@token_required
def get_threshold(current_user, user_id):
    """
    获取所有预警阈值
    返回: {
        'interface_threshold': n,        # 网卡吞吐量占比阈值
        'download_ratio_threshold': n,   # 下行流量占峰值比例阈值
        'upload_ratio_threshold': n,     # 上行流量占峰值比例阈值
        'defaults': {...}
    }
    """
    from config import MONITOR_CONFIG

    return jsonify({
        **network_service.get_all_thresholds(),
        'defaults': {
            'interface_threshold': MONITOR_CONFIG['default_threshold'],
            'download_ratio_threshold': MONITOR_CONFIG['download_ratio_threshold'],
            'upload_ratio_threshold': MONITOR_CONFIG['upload_ratio_threshold']
        }
    })


@settings_bp.route('/threshold', methods=['POST'])
@token_required
def set_threshold(current_user, user_id):
    """
    设置预警阈值（支持三个阈值）
    请求: {
        "interface_threshold": 85,        # 可选：网卡吞吐量占比阈值
        "download_ratio_threshold": 80,   # 可选：下行流量占峰值比例阈值
        "upload_ratio_threshold": 80      # 可选：上行流量占峰值比例阈值
    }
    返回: {'message': '设置成功', ...更新后的阈值}
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'message': '请提供阈值参数'}), 400
    
    results = {}
    errors = []
    
    # 处理网卡吞吐量占比阈值
    if 'interface_threshold' in data:
        try:
            val = float(data['interface_threshold'])
            if 0 <= val <= 100:
                network_service.set_threshold(val)
                save_user_setting(user_id, 'interface_threshold', val)
                results['interface_threshold'] = val
            else:
                errors.append('interface_threshold必须在0-100之间')
        except (TypeError, ValueError):
            errors.append('interface_threshold必须是数字')
    
    # 处理下行流量占峰值比例阈值
    if 'download_ratio_threshold' in data:
        try:
            val = float(data['download_ratio_threshold'])
            if 0 <= val <= 100:
                network_service.set_download_ratio_threshold(val)
                save_user_setting(user_id, 'download_ratio_threshold', val)
                results['download_ratio_threshold'] = val
            else:
                errors.append('download_ratio_threshold必须在0-100之间')
        except (TypeError, ValueError):
            errors.append('download_ratio_threshold必须是数字')
    
    # 处理上行流量占峰值比例阈值
    if 'upload_ratio_threshold' in data:
        try:
            val = float(data['upload_ratio_threshold'])
            if 0 <= val <= 100:
                network_service.set_upload_ratio_threshold(val)
                save_user_setting(user_id, 'upload_ratio_threshold', val)
                results['upload_ratio_threshold'] = val
            else:
                errors.append('upload_ratio_threshold必须在0-100之间')
        except (TypeError, ValueError):
            errors.append('upload_ratio_threshold必须是数字')
    
    # 兼容旧接口：处理单独的threshold字段
    if 'threshold' in data and 'interface_threshold' not in data:
        try:
            val = float(data['threshold'])
            if 0 <= val <= 100:
                network_service.set_threshold(val)
                save_user_setting(user_id, 'interface_threshold', val)
                results['interface_threshold'] = val
            else:
                errors.append('threshold必须在0-100之间')
        except (TypeError, ValueError):
            errors.append('threshold必须是数字')
    
    if errors:
        return jsonify({'message': '部分设置失败', 'errors': errors, 'results': results}), 400
    
    if not results:
        return jsonify({'message': '没有提供有效的阈值参数'}), 400
    
    return jsonify({
        'message': '设置成功',
        **network_service.get_all_thresholds()
    })


def save_user_setting(user_id, setting_key, setting_value):
    """
    保存用户设置到数据库
    """
    conn = get_db_connection()
    if not conn:
        return False

    try:
        cursor = conn.cursor()

        # 检查是否存在
        check_query = """
            SELECT id FROM UserSettings 
            WHERE user_id = ? AND setting_key = ? 
        """
        cursor.execute(check_query, (user_id, setting_key))

        if cursor.fetchone():
            # 更新
            update_query = """
                UPDATE UserSettings 
                SET setting_value = ?, updated_at = GETDATE()
                WHERE user_id = ? AND setting_key = ? 
            """
            cursor.execute(update_query, (str(setting_value), user_id, setting_key))
        else:
            # 插入
            insert_query = """
                INSERT INTO UserSettings (user_id, setting_key, setting_value)
                VALUES (?, ?, ?)
            """
            cursor.execute(insert_query, (user_id, setting_key, str(setting_value)))

        conn.commit()
        return True
    except Exception as e:
        print(f"保存设置错误: {e}")
        return False
    finally:
        cursor.close()
        conn.close()