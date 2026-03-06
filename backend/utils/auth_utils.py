"""
认证工具模块
"""

import jwt
import bcrypt
import datetime
from functools import wraps
from flask import request, jsonify, current_app
from config import JWT_CONFIG


def hash_password(password):
    """
    加密密码
    参数: password - 明文密码
    返回: 哈希后的密码字符串
    """
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def verify_password(plain_password, hashed_password):
    """
    验证密码
    参数:
        plain_password: 用户输入的明文密码
        hashed_password: 数据库中存储的哈希密码
    返回: bool
    """
    return bcrypt.checkpw(
        plain_password.encode('utf-8'),
        hashed_password.encode('utf-8')
    )


def generate_token(user_id, username):
    """
    生成JWT Token
    参数:
        user_id: 用户ID
        username: 用户名
    返回: JWT Token字符串
    """
    payload = {
        'user_id': user_id,
        'username': username,
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
            hours=JWT_CONFIG['expiration_hours']
        )
    }
    return jwt.encode(
        payload,
        JWT_CONFIG['secret_key'],
        algorithm=JWT_CONFIG['algorithm']
    )


def verify_token(token):
    """
    验证JWT Token并返回payload
    参数: token - JWT Token字符串
    返回: dict (payload) 或 None (如果无效)
    """
    try:
        token = token.replace('Bearer ', '')
        data = jwt.decode(
            token,
            JWT_CONFIG['secret_key'],
            algorithms=[JWT_CONFIG['algorithm']]
        )
        return data
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


def token_required(f):
    """
    装饰器：验证JWT Token
    """

    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')

        if not token:
            return jsonify({'message': '缺少Token'}), 401

        try:
            token = token.replace('Bearer ', '')
            data = jwt.decode(
                token,
                JWT_CONFIG['secret_key'],
                algorithms=[JWT_CONFIG['algorithm']]
            )
            current_user = data['username']
            user_id = data['user_id']
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token已过期，请重新登录'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Token无效'}), 401

        return f(current_user, user_id, *args, **kwargs)

    return decorated