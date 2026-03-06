"""
认证相关路由
"""

from flask import Blueprint, request, jsonify
from database import get_db_connection
from utils.auth_utils import hash_password, verify_password, generate_token

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['POST'])
def login():
    """
    用户登录接口
    请求: {"username": "admin", "password": "123456"}
    返回: {"token": "jwt_token", "username": "admin", "message": "登录成功"}
    """
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'message': '用户名和密码不能为空'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'message': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()

        query = "SELECT id, username, password_hash FROM Users WHERE username = ?"
        cursor.execute(query, (username,))
        user = cursor.fetchone()

        if not user:
            return jsonify({'message': '用户名或密码错误'}), 401

        user_id, db_username, password_hash = user

        if not verify_password(password, password_hash):
            return jsonify({'message': '用户名或密码错误'}), 401

        # 更新最后登录时间
        update_query = "UPDATE Users SET last_login = GETDATE() WHERE id = ?"
        cursor.execute(update_query, (user_id,))
        conn.commit()

        # 生成Token
        token = generate_token(user_id, db_username)

        return jsonify({
            'token': token,
            'username': db_username,
            'message': '登录成功'
        })

    except Exception as e:
        print(f"登录错误: {e}")
        return jsonify({'message': '服务器错误'}), 500
    finally:
        cursor.close()
        conn.close()


@auth_bp.route('/register', methods=['POST'])
def register():
    """
    用户注册接口
    请求: {"username": "newuser", "password": "password123", "email": "user@example.com"}
    返回: {"message": "注册成功"}
    """
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    email = data.get('email', '')

    if not username or not password:
        return jsonify({'message': '用户名和密码不能为空'}), 400

    if len(password) < 6:
        return jsonify({'message': '密码长度至少6位'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'message': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()

        # 检查用户名
        check_query = "SELECT id FROM Users WHERE username = ?"
        cursor.execute(check_query, (username,))
        if cursor.fetchone():
            return jsonify({'message': '用户名已存在'}), 409

        # 加密密码
        password_hash = hash_password(password)

        # 插入新用户
        insert_query = """
            INSERT INTO Users (username, password_hash, email) 
            VALUES (?, ?, ?)
        """
        cursor.execute(insert_query, (username, password_hash, email))
        conn.commit()

        return jsonify({'message': '注册成功'}), 201

    except Exception as e:
        print(f"注册错误: {e}")
        return jsonify({'message': '注册失败，请稍后重试'}), 500
    finally:
        cursor.close()
        conn.close()
