"""
路由模块初始化
"""

from .auth import auth_bp
from .monitor import monitor_bp
from .settings import settings_bp
from .tools import tools_bp

# 导入包的时候只暴露这些蓝图
__all__ = ['auth_bp', 'monitor_bp', 'settings_bp', 'tools_bp']