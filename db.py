"""数据库模块 — PostgreSQL 生词本存储

设置 NO_DB=1 可完全禁用数据库，所有操作静默跳过。
"""

import os
from datetime import datetime

NO_DB = os.getenv("NO_DB", "").lower() in ("1", "true", "yes")

if not NO_DB:
    import psycopg2
    import psycopg2.extras
    from psycopg2 import sql


def get_connection():
    """从环境变量获取 PostgreSQL 连接。"""
    if NO_DB:
        raise RuntimeError("NO_DB=1 — 数据库已禁用")
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "rag_demo"),
        user=os.getenv("DB_USER", "rag_user"),
        password=os.getenv("DB_PASSWORD", "1438547"),
    )


def _get_table_name() -> str:
    """从环境变量获取表名。"""
    return os.getenv("PG_TABLE_NAME", "vocabulary")


def init_db():
    """初始化数据库表结构（幂等）。NO_DB 时静默跳过。"""
    if NO_DB:
        return False
    try:
        conn = get_connection()
        table = sql.Identifier(_get_table_name())
        cur = conn.cursor()
        cur.execute(
            sql.SQL("""
                CREATE TABLE IF NOT EXISTS {} (
                    id SERIAL PRIMARY KEY,
                    source_lang VARCHAR(10) NOT NULL,
                    target_lang VARCHAR(10) NOT NULL,
                    source_text TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    furigana_html TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """).format(table)
        )
        conn.commit()
        cur.close()
        conn.close()
        return True
    except Exception:
        return False


def save_vocab(source_lang: str, target_lang: str, source_text: str, translated_text: str, furigana_html: str | None = None) -> int | None:
    """保存一条生词记录，返回 id。NO_DB 时返回 None。"""
    if NO_DB:
        return None
    try:
        conn = get_connection()
        table = sql.Identifier(_get_table_name())
        cur = conn.cursor()
        cur.execute(
            sql.SQL("INSERT INTO {} (source_lang, target_lang, source_text, translated_text, furigana_html) VALUES (%s, %s, %s, %s, %s) RETURNING id").format(table),
            (source_lang, target_lang, source_text, translated_text, furigana_html)
        )
        vocab_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()
        return vocab_id
    except Exception:
        return None


def list_vocab():
    """查询所有生词记录（按时间倒序）。NO_DB 时返回空列表。"""
    if NO_DB:
        return []
    try:
        conn = get_connection()
        table = sql.Identifier(_get_table_name())
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(
            sql.SQL("SELECT * FROM {} ORDER BY created_at DESC").format(table)
        )
        items = cur.fetchall()
        cur.close()
        conn.close()
        for item in items:
            if isinstance(item.get("created_at"), datetime):
                item["created_at"] = item["created_at"].strftime("%Y-%m-%d %H:%M:%S")
        return items
    except Exception:
        return []
