"""
数据库连接模块
"""

import pyodbc
from config import DB_CONFIG


def get_db_connection():
    """
    创建数据库连接
    返回: pyodbc连接对象 或 None
    """
    try:
        conn_str = (
            f"DRIVER={DB_CONFIG['driver']};"
            f"SERVER={DB_CONFIG['server']};"
            f"DATABASE={DB_CONFIG['database']};"
            f"Trusted_Connection=yes;"
        )
        conn = pyodbc.connect(conn_str)
        return conn
    except pyodbc.Error as e:
        print(f"数据库连接错误: {e}")
        return None


def execute_query(query, params=None, fetch=True):
    """
    执行SQL查询的通用函数
    参数:
        query: SQL语句
        params: 参数元组，防止注入，顶替占位符
        fetch: 是否需要返回结果
    返回: 查询结果 或 影响行数
    """
    conn = get_db_connection()
    if not conn:
        return None

    try:
        # 游标，文件指针
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)

        if fetch:
            result = cursor.fetchall()
            return result
        else:
            conn.commit()
            return cursor.rowcount
    except Exception as e:
        print(f"查询执行错误: {e}")
        return None
    finally:
        # 无论如何都会执行
        cursor.close()
        conn.close()