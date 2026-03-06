"""
网络监测系统 - 主应用入口
"""

from flask import Flask
from flask_cors import CORS
from threading import Thread
import time
import datetime

from config import FLASK_CONFIG, JWT_CONFIG
from routes import auth_bp, monitor_bp, settings_bp, tools_bp
from services.network_service import network_service
from services.packet_service import packet_service
import logging



def create_app():
    """应用工厂函数"""
    app = Flask(__name__)
    app.config['SECRET_KEY'] = JWT_CONFIG['secret_key']
    
    # 配置 CORS，允许所有来源和方法
    CORS(app)

    # 注册蓝图
    app.register_blueprint(auth_bp, url_prefix='/api')
    app.register_blueprint(monitor_bp, url_prefix='/api')
    app.register_blueprint(settings_bp, url_prefix='/api/settings')
    app.register_blueprint(tools_bp, url_prefix='/api')

    return app


def background_monitor():
    """
    后台监控线程
    每5秒采集一次数据，同时保存到内存和数据库
    """
    save_counter = 0  # 计数器，用于控制数据库保存频率
    cleanup_counter = 0  # 清理计数器

    while True:
        try:
            # 1.  获取当前流量速度
            speed = network_service.get_current_traffic()

            # 2. 保存到内存（用于实时显示）
            network_service.traffic_history.append(speed)

            # 3.  保存到数据库（用于历史报告）
            # 每次都保存，确保数据一致性
            network_service.save_traffic_to_db_system(
                speed['download'],
                speed['upload']
            )

            save_counter += 1

            # 4. 扫描设备状态（同时检查网卡吞吐量预警）
            network_service.scan_network_devices()

            # 5. 检查流量比例预警
            network_service.check_traffic_ratio_alerts()

            # 6. 定期清理旧数据（每小时清理一次，保留7天数据）
            cleanup_counter += 1
            if cleanup_counter >= 720:  # 720 * 5秒 = 1小时
                network_service.cleanup_old_data(days=7)
                cleanup_counter = 0

            # 每60次（约5分钟）打印一次状态
            if save_counter % 60 == 0:
                print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] "
                      f"流量监控中... 下载:{speed['download']}Mbps 上传:{speed['upload']}Mbps")

            time.sleep(5)

        except Exception as e:
            print(f"监控线程错误: {e}")
            time.sleep(5)


def print_startup_info():
    """打印启动信息"""
    print("=" * 60)
    print("🚀 网络监测系统后端启动中...")
    print("=" * 60)
    print("后台监控线程已启动")
    print(f"API服务运行在 http://localhost:{FLASK_CONFIG['port']}")
    print("\n📌 可用的API接口:")
    print("-" * 60)
    print("  [认证]")
    print("  POST /api/login              - 用户登录")
    print("  POST /api/register           - 用户注册")
    print("\n  [监控]")
    print("  GET  /api/traffic            - 获取实时流量数据")
    print("  GET  /api/devices            - 获取设备列表")
    print("  GET  /api/capature            - 获取数据包统计")
    print("  GET  /api/alerts             - 获取预警列表")
    print("  POST /api/speedtest          - 执行网速测试")
    print("  GET  /api/history            - 获取历史流量数据")
    print("\n  [设置]")
    print("  GET  /api/settings/threshold - 获取当前阈值")
    print("  POST /api/settings/threshold - 设置预警阈值")
    print("\n  [工具]")
    print("  POST /api/ping               - 网络连通性测试")
    print("  POST /api/export             - 数据导出")
    print("  GET  /api/export/report      - 生成综合报告")
    print("=" * 60)


# ============ 应用启动 ============
if __name__ == '__main__':

    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    # 创建应用
    app = create_app()

    # 启动后台监控线程，守护线程模式
    monitor_thread = Thread(target=background_monitor, daemon=True)
    monitor_thread.start()

    # 打印启动信息
    print_startup_info()

    # 启动Flask服务
    app.run(
        debug=FLASK_CONFIG['debug'],
        host=FLASK_CONFIG['host'],
        port=FLASK_CONFIG['port']
    )