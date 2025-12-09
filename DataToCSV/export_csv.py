"""
高性能 MySQL 到 CSV 导出工具 (Polars + ConnectorX)

依赖:
    pip install polars connectorx pymysql tqdm
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote_plus

import polars as pl
from tqdm import tqdm

# --- 默认配置 ---
DEFAULT_USER = "desheng"
# 注意：生产环境建议通过环境变量传递密码
DEFAULT_PASSWORD = os.getenv("DB_PASSWORD", "ds123321*")
DEFAULT_HOST = "sh-cdb-l90hkzam.sql.tencentcdb.com"
DEFAULT_PORT = 23269

def get_connection_uri(args) -> str:
    """构造标准的 Connection URI (用于 connectorx)。"""
    # 处理特殊字符密码
    safe_pwd = quote_plus(args.password)
    return f"mysql://{args.user}:{safe_pwd}@{args.host}:{args.port}/{args.db}"

def get_sqlalchemy_uri(args) -> str:
    """构造 SQLAlchemy URI (仅用于获取表名列表)。"""
    safe_pwd = quote_plus(args.password)
    return f"mysql+pymysql://{args.user}:{safe_pwd}@{args.host}:{args.port}/{args.db}"

def get_all_tables(args) -> list[str]:
    """获取数据库中所有表名。"""
    try:
        # 使用轻量级查询获取表名，不依赖 SQLAlchemy Engine 的重型反射
        uri = get_connection_uri(args)
        query = f"SELECT table_name FROM information_schema.tables WHERE table_schema = '{args.db}'"
        df = pl.read_database_uri(query, uri)
        return df["table_name"].to_list()
    except Exception as e:
        print(f"❌ 获取表列表失败: {e}")
        sys.exit(1)

def export_single_table(
    table_name: str,
    args,
    uri: str,
    output_path: Path
) -> bool:
    """导出单个表。"""
    try:
        # 构造基础查询
        query = f"SELECT * FROM `{table_name}`"

        # 如果有 WHERE 条件
        if args.where:
            query += f" WHERE {args.where}"

        # 如果有 LIMIT
        if args.limit:
            query += f" LIMIT {args.limit}"

        # --- 核心读取逻辑 ---
        # 使用 read_database_uri (底层调用 connectorx)
        # 它是处理类型（包括 Decimal、Null、String）最稳健的方法
        df = pl.read_database_uri(
            query=query,
            uri=uri,
            # partition_on 可以在数据极大时开启并行读取，这里暂不使用以保持简单
        )

        # --- 后处理 (Polars 内存中处理比 SQL 拼接更安全) ---

        # 1. 如果用户要求所有列转为 String (避免科学计数法或精度丢失)
        if args.all_as_string:
            df = df.select(pl.all().cast(pl.String))

        # 2. 如果用户只要求 Decimal 转 String (保留其他类型)
        elif args.decimal_as_string:
            # 查找所有 Decimal 类型的列并转换
            decimal_cols = [
                col for col, dtype in df.schema.items()
                if isinstance(dtype, pl.Decimal)
            ]
            if decimal_cols:
                df = df.with_columns([pl.col(c).cast(pl.String) for c in decimal_cols])

        # 写入 CSV
        output_path.parent.mkdir(parents=True, exist_ok=True)
        df.write_csv(output_path)
        return True

    except Exception as e:
        print(f"❌ 导出表 [{table_name}] 失败: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description="MySQL 高性能导出工具 (Polars + ConnectorX)")

    # 数据库连接参数
    parser.add_argument("--db", required=True, help="数据库名")
    parser.add_argument("--user", default=DEFAULT_USER, help="用户名")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="密码")
    parser.add_argument("--host", default=DEFAULT_HOST, help="主机地址")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="端口")

    # 导出模式
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--table", help="单表导出模式：表名")
    group.add_argument("--query", help="自定义 SQL 导出模式")
    group.add_argument("--all-tables", action="store_true", help="整库导出模式")

    # 选项
    parser.add_argument("--output-dir", default="data", help="输出目录")
    parser.add_argument("--where", help="WHERE 子句 (仅对 --table 和 --all-tables 有效)")
    parser.add_argument("--limit", type=int, help="限制行数")

    # 类型处理
    parser.add_argument("--all-as-string", action="store_true", help="将所有列强制转为字符串 (最安全，防止格式问题)")
    parser.add_argument("--decimal-as-string", action="store_true", help="仅将 Decimal 列转为字符串 (保留精度)")

    args = parser.parse_args()
    uri = get_connection_uri(args)
    output_base = Path(args.output_dir)

    # 1. 自定义 SQL 模式
    if args.query:
        print("🚀 开始导出自定义查询...")
        try:
            df = pl.read_database_uri(args.query, uri)
            if args.all_as_string:
                df = df.select(pl.all().cast(pl.String))
            out_file = output_base / "custom_query.csv"
            out_file.parent.mkdir(parents=True, exist_ok=True)
            df.write_csv(out_file)
            print(f"✅ 导出完成: {out_file}")
        except Exception as e:
            print(f"❌ 导出失败: {e}")

    # 2. 单表模式
    elif args.table:
        print(f"🚀 开始导出表: {args.table}")
        out_file = output_base / f"{args.table}.csv"
        if export_single_table(args.table, args, uri, out_file):
            print(f"✅ 导出完成: {out_file}")

    # 3. 整库模式
    elif args.all_tables:
        print("🔍 正在获取表列表...")
        tables = get_all_tables(args)
        print(f"📋 发现 {len(tables)} 张表，开始批量导出...")

        success_count = 0
        with tqdm(total=len(tables), unit="table") as pbar:
            for tbl in tables:
                pbar.set_description(f"Processing {tbl}")
                out_file = output_base / f"{tbl}.csv"
                if export_single_table(tbl, args, uri, out_file):
                    success_count += 1
                pbar.update(1)

        print(f"\n✨ 任务结束。成功: {success_count}/{len(tables)}")

if __name__ == "__main__":
    main()