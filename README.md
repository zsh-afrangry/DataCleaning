数据清洗

## 导出 MySQL 到 CSV（Polars GPU）

1. 安装依赖（需具备 NVIDIA GPU 环境以使用 GPU 加速）：
   - `pip install "polars[gpu]" --index-url https://pypi.nvidia.com`
   - `pip install sqlalchemy pymysql`

2. 运行导出脚本：
   - 使用表名导出：
     `python export_csv.py --db <数据库名> --table <表名> --output data.csv`
     可选添加 `--where "id > 0"` 之类条件。
   - 使用自定义 SQL：
     `python export_csv.py --db <数据库名> --query "SELECT * FROM my_table LIMIT 1000" --output data.csv`

3. 连接信息默认值（可通过环境变量覆盖）：
   - 主机：`DB_HOST`（默认 `sh-cdb-l90hkzam.sql.tencentcdb.com`）
   - 端口：`DB_PORT`（默认 `23269`）
   - 用户：`DB_USER`（默认 `desheng`）
   - 密码：`DB_PASSWORD`（默认 `ds123321*`）