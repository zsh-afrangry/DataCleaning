# 数据清洗

## 高性能 MySQL 到 CSV 导出工具 (Polars + ConnectorX)

### 1. 依赖安装
无需 GPU 环境，CPU 即可跑满带宽。
```bash
pip install polars connectorx pymysql tqdm
```

### 2. 常用导出指令
**整库导出（用户指定）**：
```bash
python export_csv.py --db jywscj --all-tables --output-dir data
```

### 3. 其他用法
**导出单表**：
```bash
python export_csv.py --db jywscj --table <表名> --output-dir data
```

**自定义 SQL 导出**：
```bash
python export_csv.py --db jywscj --query "SELECT * FROM my_table LIMIT 100" --output-dir data
```

### 4. 参数说明
- `--db`: **(必选)** 数据库名称
- `--output-dir`: 输出目录 (默认 `data`)
- `--all-tables`: 导出该库下所有表
- `--table`: 指定单个表名
- `--query`: 指定自定义 SQL 查询
- `--where`: 添加 WHERE 过滤条件 (例如 `"id > 1000"`)
- `--limit`: 限制导出条数
- `--all-as-string`: 所有列转字符串 (防止科学计数法)
- `--decimal-as-string`: 仅 Decimal 列转字符串 (保留金额精度)

### 5. 数据库配置
默认配置在脚本头部，也可以通过命令行覆盖：
- `--host`: 数据库地址
- `--port`: 端口
- `--user`: 用户名
- `--password`: 密码 (推荐设置环境变量 `DB_PASSWORD`)
