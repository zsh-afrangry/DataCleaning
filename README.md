数据清洗

## 导出 MySQL 到 CSV（Polars GPU）

1. 安装依赖（需具备 NVIDIA GPU 环境以使用 GPU 加速）：
   - `pip install "polars[gpu]" --index-url https://pypi.nvidia.com`
   - `pip install sqlalchemy pymysql`

2. 运行导出脚本：
   - 导出全部表（每表一个 CSV，默认目录 `data/`）：
     `python export_csv.py --db jywscj --all-tables --output-dir data --decimal-as string --limit 10000`
     可选添加 `--where "id > 0"`（对所有表使用同一条件），`--limit 10000`（每表前 N 行）。
   - 导出单表：
     `python export_csv.py --db <数据库名> --table <表名> --output data/export.csv --limit 10000`
     可选 `--where` 过滤。
   - 使用自定义 SQL：
     `python export_csv.py --db <数据库名> --query "SELECT * FROM my_table" --limit 10000 --output data/export.csv`
     若 SQL 已含 LIMIT，`--limit` 将被忽略。

3. 连接信息默认值（可通过环境变量覆盖）：
   - 主机：`DB_HOST`（默认 `sh-cdb-l90hkzam.sql.tencentcdb.com`）
   - 端口：`DB_PORT`（默认 `23269`）
   - 用户：`DB_USER`（默认 `desheng`）
   - 密码：`DB_PASSWORD`（默认 `ds123321*`）