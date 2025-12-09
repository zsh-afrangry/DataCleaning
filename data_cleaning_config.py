"""
数据清洗系统配置文件
用于MCP Server和MongoDB集成
"""

# ============================================================================
# MongoDB 配置
# ============================================================================

MONGO_URI = "mongodb://localhost:27017/"
DB_NAME = "data_cleaning_db"

# 集合名称
REPORTS_COLLECTION = "exploration_reports"
CLEANING_LOGS_COLLECTION = "cleaning_logs"
DATASETS_COLLECTION = "datasets_meta"
CLEANING_RULES_COLLECTION = "cleaning_rules"  # 新增：清洗规则集合

# ============================================================================
# 数据清洗配置
# ============================================================================

# 默认输入输出路径
DEFAULT_DATA_DIR = "data"
DEFAULT_OUTPUT_DIR = "data_cleaned"
DEFAULT_REPORTS_DIR = "reports"

# ============================================================================
# MCP Server 配置
# ============================================================================

# SSE传输端口
MCP_SERVER_PORT = 8012  # 避免与其他服务冲突

# 服务器名称
MCP_SERVER_NAME = "DataCleaningMaster"

# 依赖包
MCP_DEPENDENCIES = ["pymongo", "polars"]

