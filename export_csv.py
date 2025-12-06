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
from pathlib import Path
from urllib.parse import quote_plus

import polars as pl
from sqlalchemy import create_engine, text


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


def export_to_csv(*, engine, query: str, output: str) -> None:
    """执行查询并导出为 CSV。"""
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    df = pl.read_database(query, engine)
    df.write_csv(output)


def build_query(table: str, where: str | None, limit: int | None) -> str:
    base = f"SELECT * FROM {table}"
    if where:
        base = f"{base} WHERE {where}"
    if limit:
        base = f"{base} LIMIT {limit}"
    return base


def apply_limit(query: str, limit: int | None) -> str:
    """为自定义 SQL 附加 LIMIT（若已有 LIMIT 则保持原样）。"""
    if not limit:
        return query
    if "limit" in query.lower():
        return query  # 假定用户已自行控制 LIMIT
    stripped = query.rstrip().removesuffix(";").rstrip()
    return f"{stripped} LIMIT {limit}"


def list_tables(engine, db_name: str) -> list[str]:
    """列出指定数据库的所有表名。"""
    sql = text(
        "SELECT TABLE_NAME FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA = :schema"
    )
    with engine.begin() as conn:
        rows = conn.execute(sql, {"schema": db_name}).all()
    return [r[0] for r in rows]


def main() -> None:
    parser = argparse.ArgumentParser(description="将 MySQL 数据导出为 CSV（Polars）")
    parser.add_argument("--db", required=True, help="数据库名")

    group = parser.add_mutually_exclusive_group(required=False)
    group.add_argument(
        "--table",
        help="表名。未提供 --query 时必填，用于生成 SELECT * FROM table",
    )
    group.add_argument(
        "--all-tables",
        action="store_true",
        help="导出数据库中所有表；每个表生成一个 CSV",
    )

    parser.add_argument("--where", help="可选的 WHERE 条件（不含 WHERE 关键字）")
    parser.add_argument(
        "--limit",
        type=int,
        help="导出前 N 行；默认导出全部",
    )
    parser.add_argument(
        "--query",
        help="自定义 SQL。若提供该参数，将忽略 --table/--where。若同时提供 --limit 且 SQL 未包含 LIMIT，将自动附加。",
    )
    parser.add_argument(
        "--output",
        default="data/export.csv",
        help="单表或自定义 SQL 时的输出 CSV 路径，默认 data/export.csv",
    )
    parser.add_argument(
        "--output-dir",
        default="data",
        help="当使用 --all-tables 时，CSV 输出目录，默认 data",
    )

    args = parser.parse_args()

    if args.all_tables and args.query:
        parser.error("--all-tables 不可与 --query 同时使用")

    engine = create_engine(make_connection_url(args.db))

    if args.all_tables:
        Path(args.output_dir).mkdir(parents=True, exist_ok=True)
        tables = list_tables(engine, args.db)
        for tbl in tables:
            query = build_query(tbl, args.where, args.limit)
            output_path = Path(args.output_dir) / f"{tbl}.csv"
            export_to_csv(engine=engine, query=query, output=str(output_path))
    else:
        if args.query:
            query = apply_limit(args.query, args.limit)
        else:
            if not args.table:
                parser.error("未指定 --query 时必须提供 --table")
            query = build_query(args.table, args.where, args.limit)
        export_to_csv(engine=engine, query=query, output=args.output)


if __name__ == "__main__":
    main()

