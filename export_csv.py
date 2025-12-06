"""
使用 Polars 从 MySQL 导出数据为 CSV。

依赖安装示例：
- GPU 版 Polars（需要兼容的 NVIDIA 环境）:
    pip install "polars[gpu]" --index-url https://pypi.nvidia.com
- 其他依赖：
    pip install sqlalchemy pymysql
"""

from __future__ import annotations

import argparse
import os
from urllib.parse import quote_plus

import polars as pl
from sqlalchemy import create_engine


DEFAULT_USER = "desheng"
DEFAULT_PASSWORD = "ds123321*"
DEFAULT_HOST = "sh-cdb-l90hkzam.sql.tencentcdb.com"
DEFAULT_PORT = 23269


def make_connection_url(db_name: str) -> str:
    """构造 SQLAlchemy 连接 URL。"""
    user = os.getenv("DB_USER", DEFAULT_USER)
    password = os.getenv("DB_PASSWORD", DEFAULT_PASSWORD)
    host = os.getenv("DB_HOST", DEFAULT_HOST)
    port = int(os.getenv("DB_PORT", DEFAULT_PORT))

    safe_pwd = quote_plus(password)
    return f"mysql+pymysql://{user}:{safe_pwd}@{host}:{port}/{db_name}?charset=utf8mb4"


def export_to_csv(*, db: str, query: str, output: str) -> None:
    """执行查询并导出为 CSV。"""
    engine = create_engine(make_connection_url(db))

    # pl.read_database 会一次性拉取结果；如需分批处理可改为流式方案
    df = pl.read_database(query, engine)
    df.write_csv(output)


def build_query(table: str, where: str | None) -> str:
    base = f"SELECT * FROM {table}"
    return f"{base} WHERE {where}" if where else base


def main() -> None:
    parser = argparse.ArgumentParser(description="将 MySQL 数据导出为 CSV（Polars）")
    parser.add_argument("--db", required=True, help="数据库名")
    parser.add_argument(
        "--table",
        help="表名。未提供 --query 时必填，用于生成 SELECT * FROM table",
    )
    parser.add_argument("--where", help="可选的 WHERE 条件（不含 WHERE 关键字）")
    parser.add_argument(
        "--query",
        help="自定义 SQL。若提供该参数，将忽略 --table/--where",
    )
    parser.add_argument(
        "--output",
        default="export.csv",
        help="输出 CSV 路径，默认 export.csv",
    )

    args = parser.parse_args()

    if args.query:
        query = args.query
    else:
        if not args.table:
            parser.error("未指定 --query 时必须提供 --table")
        query = build_query(args.table, args.where)

    export_to_csv(db=args.db, query=query, output=args.output)


if __name__ == "__main__":
    main()

