"""
数据清洗 MCP Server

功能：
- 通过MCP协议暴露数据清洗和探查功能
- 连接LM Studio，实现智能数据清洗
- 所有报告和日志持久化到MongoDB

使用方法：
    python data_cleaning_server.py
"""

# ⚠️ 重要：必须在导入 FastMCP 之前设置端口
import os
os.environ["PORT"] = "8011"

from mcp.server.fastmcp import FastMCP
import data_cleaning_logic
from data_cleaning_config import MCP_SERVER_NAME, MCP_DEPENDENCIES

# 初始化 MCP Server
mcp = FastMCP(MCP_SERVER_NAME, dependencies=MCP_DEPENDENCIES)


# ============================================================================
# 数据探查工具 (Exploration Tools)
# ============================================================================

@mcp.tool()
def explore_dataset(file_path: str, dataset_name: str = None) -> str:
    """
    对指定数据集进行完整的数据探查（EDA）
    
    功能：
    - 分析数据质量、缺失值、重复记录
    - 检查每个字段的分布和异常值
    - 字段间一致性检查
    - 生成问题小结和清洗建议
    
    Args:
        file_path: CSV文件路径（相对路径或绝对路径）
        dataset_name: 数据集名称（可选），用于标识报告
        
    Returns:
        探查报告摘要，包含MongoDB中的报告ID和关键统计信息
        
    示例：
        explore_dataset("data/person_info_government.csv", "政府人员信息表")
    """
    return data_cleaning_logic.run_exploration(file_path, dataset_name)


@mcp.tool()
def get_report_by_id(report_id: str) -> str:
    """
    从MongoDB中获取指定ID的完整探查报告
    
    Args:
        report_id: 报告的MongoDB ObjectId（24位十六进制字符串）
        
    Returns:
        完整的数据探查报告内容
        
    示例：
        get_report_by_id("507f1f77bcf86cd799439011")
    """
    return data_cleaning_logic.fetch_report(report_id)


@mcp.tool()
def list_exploration_reports(limit: int = 10) -> str:
    """
    列出最近的数据探查报告
    
    Args:
        limit: 返回报告数量，默认10，最大50
        
    Returns:
        报告列表，包含ID、数据集名称、创建时间等信息
        
    示例：
        list_exploration_reports(5)
    """
    if limit > 50:
        limit = 50
    return data_cleaning_logic.list_reports(limit, report_type="exploration")


# ============================================================================
# 数据清洗工具 (Cleaning Tools)
# ============================================================================

@mcp.tool()
def clean_dataset(file_path: str, output_dir: str = None) -> str:
    """
    对指定数据集进行数据清洗
    
    功能：
    - 字段级清洗（去除空格、标准化格式等）
    - 数据验证（身份证号、日期格式等）
    - 去重和错误记录提取
    - 生成清洗后的CSV文件和错误报告
    
    Args:
        file_path: CSV文件路径（相对路径或绝对路径）
        output_dir: 输出目录（可选），默认为 data_cleaned/
        
    Returns:
        清洗结果摘要，包含MongoDB中的日志ID和清洗统计
        
    示例：
        clean_dataset("data/person_info_government.csv")
        clean_dataset("data/person_info_government.csv", "output/cleaned")
    """
    return data_cleaning_logic.run_cleaning(file_path, output_dir)


@mcp.tool()
def get_cleaning_log(log_id: str) -> str:
    """
    从MongoDB中获取指定ID的清洗日志详情
    
    Args:
        log_id: 清洗日志的MongoDB ObjectId（24位十六进制字符串）
        
    Returns:
        详细的清洗日志，包含清洗统计和错误信息
        
    示例：
        get_cleaning_log("507f1f77bcf86cd799439011")
    """
    return data_cleaning_logic.get_cleaning_log(log_id)


@mcp.tool()
def list_cleaning_logs(limit: int = 10) -> str:
    """
    列出最近的数据清洗日志
    
    Args:
        limit: 返回日志数量，默认10，最大50
        
    Returns:
        清洗日志列表，包含ID、数据集名称、清洗时间、完整率等
        
    示例：
        list_cleaning_logs(5)
    """
    if limit > 50:
        limit = 50
    return data_cleaning_logic.list_cleaning_logs(limit)


# ============================================================================
# 数据集管理工具 (Dataset Management Tools)
# ============================================================================

@mcp.tool()
def register_dataset(file_path: str, dataset_name: str, description: str = "") -> str:
    """
    注册一个新的数据集到系统
    
    功能：
    - 将数据集信息记录到MongoDB
    - 便于后续跟踪和管理
    
    Args:
        file_path: 数据集文件路径
        dataset_name: 数据集名称（用于标识）
        description: 数据集描述（可选）
        
    Returns:
        注册结果，包含数据集ID
        
    示例：
        register_dataset(
            "data/person_info_government.csv",
            "政府人员信息表",
            "包含企业和法人的基本信息"
        )
    """
    return data_cleaning_logic.register_dataset(file_path, dataset_name, description)


@mcp.tool()
def list_all_datasets() -> str:
    """
    列出所有已注册的数据集
    
    Returns:
        数据集列表，包含名称、路径、注册时间、探查/清洗次数等
        
    示例：
        list_all_datasets()
    """
    return data_cleaning_logic.list_datasets()


# ============================================================================
# 工作流工具 (Workflow Tools)
# ============================================================================

@mcp.tool()
def full_workflow(file_path: str, dataset_name: str = None) -> str:
    """
    完整的数据清洗工作流：先探查，后清洗
    
    功能：
    1. 对数据集进行探查，生成报告
    2. 基于探查结果进行数据清洗
    3. 返回完整的处理摘要
    
    Args:
        file_path: CSV文件路径
        dataset_name: 数据集名称（可选）
        
    Returns:
        完整的工作流结果，包含探查报告ID和清洗日志ID
        
    示例：
        full_workflow("data/person_info_government.csv", "政府人员信息表")
    """
    result = "=" * 80 + "\n"
    result += "🔄 启动完整数据清洗工作流\n"
    result += "=" * 80 + "\n\n"
    
    # Step 1: 探查
    result += "【步骤 1/2】数据探查...\n"
    result += "-" * 80 + "\n"
    explore_result = data_cleaning_logic.run_exploration(file_path, dataset_name)
    result += explore_result + "\n\n"
    
    # Step 2: 清洗
    result += "【步骤 2/2】数据清洗...\n"
    result += "-" * 80 + "\n"
    clean_result = data_cleaning_logic.run_cleaning(file_path)
    result += clean_result + "\n\n"
    
    result += "=" * 80 + "\n"
    result += "✅ 工作流完成！\n"
    result += "=" * 80 + "\n"
    
    return result


# ============================================================================
# 资源 (Resources) - 快速访问
# ============================================================================

@mcp.resource("reports://recent")
def view_recent_reports() -> str:
    """快速查看最近的5个数据探查报告"""
    return data_cleaning_logic.list_reports(5, report_type="exploration")


@mcp.resource("logs://recent")
def view_recent_logs() -> str:
    """快速查看最近的5个数据清洗日志"""
    return data_cleaning_logic.list_cleaning_logs(5)


@mcp.resource("datasets://all")
def view_all_datasets() -> str:
    """快速查看所有已注册的数据集"""
    return data_cleaning_logic.list_datasets()


# ============================================================================
# 启动服务器
# ============================================================================

if __name__ == "__main__":
    print("=" * 80)
    print("🚀 DataCleaningMaster MCP Server 正在启动...")
    print("=" * 80)
    print()
    print("功能说明：")
    print("  📊 数据探查 (Exploration)")
    print("     - explore_dataset: 完整的EDA分析")
    print("     - list_exploration_reports: 查看历史报告")
    print("     - get_report_by_id: 获取详细报告")
    print()
    print("  🧹 数据清洗 (Cleaning)")
    print("     - clean_dataset: 执行数据清洗")
    print("     - list_cleaning_logs: 查看清洗历史")
    print("     - get_cleaning_log: 获取清洗日志")
    print()
    print("  📂 数据集管理 (Dataset Management)")
    print("     - register_dataset: 注册新数据集")
    print("     - list_all_datasets: 查看所有数据集")
    print()
    print("  🔄 工作流 (Workflow)")
    print("     - full_workflow: 探查+清洗一键完成")
    print()
    print("=" * 80)
    print("💡 提示：")
    print("  1. 确保MongoDB正在运行 (mongodb://localhost:27017/)")
    print("  2. 在LM Studio中配置此MCP服务器")
    print("  3. 使用自然语言让模型调用工具")
    print()
    print("🌐 服务器信息:")
    print("   - 模式: SSE")
    print("   - 地址: http://127.0.0.1:8011/sse")
    print("   - 端口: 8011")
    print()
    print("📝 LM Studio 配置（mcp.json）:")
    print('   "DataCleaningMaster": {')
    print('     "url": "http://127.0.0.1:8011/sse"')
    print('   }')
    print()
    print("正在监听连接...")
    print("=" * 80)
    print()
    
    # 使用SSE模式启动（端口在文件开头设置）
    mcp.run(transport="sse")

