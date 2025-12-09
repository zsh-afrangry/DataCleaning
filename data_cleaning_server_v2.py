"""
数据清洗 MCP Server V2 - 规则驱动版本

相比 V1 的改进：
- 不再硬编码清洗逻辑
- 清洗规则存储在 MongoDB 中，模型可动态查询和组合
- 支持模型自主创建新规则
- 提供更细粒度的工具链

使用方法：
    python data_cleaning_server_v2.py

端口约定：
- 为了和 LM Studio 中的 my_local_mcp 行为保持一致，本服务默认使用 8000 端口（FastMCP 的默认设置）。
- 你在同一时间只运行一个 SSE MCP 服务（要么 my_local_mcp，要么 DataCleaningMaster_V2）。
"""

from mcp.server.fastmcp import FastMCP
import polars as pl
from pathlib import Path

import rule_manager
from universal_cleaner import UniversalCleaner, clean_csv_with_rules
from data_cleaning_config import MCP_SERVER_NAME, MCP_DEPENDENCIES

# 初始化 MCP Server
mcp = FastMCP(f"{MCP_SERVER_NAME}_V2", dependencies=MCP_DEPENDENCIES)


# ============================================================================
# Schema 分析工具
# ============================================================================

@mcp.tool()
def analyze_file_schema(file_path: str) -> str:
    """
    分析CSV文件的结构
    
    功能：
    - 读取文件的列名和数据类型
    - 显示前几行数据预览
    - 统计基本信息（行数、列数）
    
    Args:
        file_path: CSV文件路径
        
    Returns:
        文件结构分析结果
        
    示例：
        analyze_file_schema("data/person_info_government.csv")
    """
    try:
        # 读取文件
        df = pl.read_csv(file_path)
        
        result = f"""📊 文件结构分析
{'='*80}

📁 文件: {file_path}
📏 维度: {df.height} 行 × {df.width} 列

📋 字段列表:
"""
        
        for idx, (col_name, dtype) in enumerate(zip(df.columns, df.dtypes), 1):
            result += f"   {idx}. {col_name} ({dtype})\n"
        
        result += f"\n👀 数据预览（前3行）:\n{df.head(3)}\n"
        
        result += f"\n{'='*80}\n"
        result += "💡 提示: 使用 recommend_rules_for_file() 获取清洗建议\n"
        
        return result
        
    except Exception as e:
        return f"❌ 分析失败: {str(e)}"


# ============================================================================
# 规则推荐工具
# ============================================================================

@mcp.tool()
def recommend_rules_for_file(file_path: str) -> str:
    """
    根据文件的字段名推荐适用的清洗规则
    
    功能：
    - 读取CSV的列名
    - 在MongoDB规则库中查找匹配的规则
    - 返回推荐的规则列表
    
    Args:
        file_path: CSV文件路径
        
    Returns:
        推荐的规则列表
        
    示例：
        recommend_rules_for_file("data/person_info_government.csv")
    """
    try:
        # 读取列名
        df = pl.read_csv(file_path)
        columns = df.columns
        
        # 推荐规则
        recommendation = rule_manager.recommend_rules_for_columns(columns)
        
        result = f"""📊 规则推荐报告
{'='*80}

📁 文件: {file_path}
🔍 分析字段: {len(columns)} 个

{recommendation}

{'='*80}
💡 提示: 
   - 使用 get_rule_details(rule_id) 查看规则详情
   - 使用 execute_cleaning_plan() 执行清洗
"""
        
        return result
        
    except Exception as e:
        return f"❌ 推荐失败: {str(e)}"


# ============================================================================
# 规则查询工具
# ============================================================================

@mcp.tool()
def list_all_rules(field_type: str = None) -> str:
    """
    列出所有可用的清洗规则
    
    Args:
        field_type: 按字段类型过滤（可选），如 "idcard", "phone", "email"
        
    Returns:
        规则列表
        
    示例：
        list_all_rules()
        list_all_rules(field_type="idcard")
    """
    rules = rule_manager.list_rules(field_type=field_type)
    
    if not rules:
        return "📭 暂无可用规则。使用 create_cleaning_rule() 创建新规则。"
    
    result = f"📋 清洗规则列表（共 {len(rules)} 个）:\n\n"
    
    for idx, rule in enumerate(rules, 1):
        rule_id = str(rule["_id"])
        name = rule["name"]
        field_type = rule.get("field_type", "未知")
        pipeline_count = len(rule.get("pipeline", []))
        usage_count = rule.get("usage_count", 0)
        
        result += f"{idx}. [{name}]\n"
        result += f"   🆔 ID: {rule_id}\n"
        result += f"   🏷️ 类型: {field_type}\n"
        result += f"   ⚙️ 操作数: {pipeline_count}\n"
        result += f"   📊 使用次数: {usage_count}\n"
        result += f"   📝 描述: {rule.get('description', '无')}\n\n"
    
    return result


@mcp.tool()
def get_rule_details(rule_id: str) -> str:
    """
    获取指定规则的详细信息
    
    Args:
        rule_id: 规则的MongoDB ObjectId
        
    Returns:
        规则详情（包含完整的操作流水线）
        
    示例：
        get_rule_details("507f1f77bcf86cd799439011")
    """
    rule = rule_manager.get_rule(rule_id)
    
    if not rule:
        return f"❌ 未找到ID为 {rule_id} 的规则"
    
    result = f"""📋 规则详情
{'='*80}

🆔 ID: {rule_id}
📌 名称: {rule['name']}
🏷️ 字段类型: {rule.get('field_type', '未知')}
📝 描述: {rule.get('description', '无')}

🎯 匹配模式:
"""
    
    for pattern in rule.get("match_patterns", []):
        result += f"   - {pattern}\n"
    
    result += "\n⚙️ 操作流水线:\n"
    
    for idx, step in enumerate(rule.get("pipeline", []), 1):
        op_name = step.get("op")
        params = step.get("params", {})
        result += f"   {idx}. {op_name}\n"
        if params:
            result += f"      参数: {params}\n"
    
    result += f"\n📊 统计:\n"
    result += f"   - 使用次数: {rule.get('usage_count', 0)}\n"
    result += f"   - 创建时间: {rule.get('created_at', '未知')}\n"
    result += f"   - 最后使用: {rule.get('last_used', '从未使用')}\n"
    
    result += f"\n{'='*80}\n"
    
    return result


# ============================================================================
# 规则创建工具
# ============================================================================

@mcp.tool()
def create_cleaning_rule(
    name: str,
    field_type: str,
    match_patterns: str,
    pipeline_json: str,
    description: str = ""
) -> str:
    """
    创建新的清洗规则
    
    Args:
        name: 规则名称
        field_type: 字段类型（如 "phone", "email", "address"）
        match_patterns: 字段名匹配模式，用逗号分隔（如 "phone,电话,手机"）
        pipeline_json: 操作流水线的JSON字符串，格式:
            [{"op": "strip", "params": {}}, {"op": "length_check", "params": {"exact": 11}}]
        description: 规则描述
        
    Returns:
        创建结果
        
    示例：
        create_cleaning_rule(
            name="手机号标准清洗",
            field_type="phone",
            match_patterns="phone,电话,手机,tel",
            pipeline_json='[{"op":"strip","params":{}},{"op":"length_check","params":{"exact":11}}]',
            description="清洗手机号：去空格、验证11位"
        )
    """
    import json
    
    try:
        # 解析输入
        patterns_list = [p.strip() for p in match_patterns.split(",")]
        pipeline = json.loads(pipeline_json)
        
        # 创建规则
        rule_id = rule_manager.create_rule(
            name=name,
            field_type=field_type,
            match_patterns=patterns_list,
            pipeline=pipeline,
            description=description
        )
        
        return f"""✅ 规则创建成功！

🆔 规则ID: {rule_id}
📌 名称: {name}
🏷️ 类型: {field_type}
🎯 匹配模式: {patterns_list}
⚙️ 操作数: {len(pipeline)}

💡 提示: 使用 get_rule_details("{rule_id}") 查看详情
"""
    except json.JSONDecodeError as e:
        return f"❌ JSON解析失败: {str(e)}\n请检查 pipeline_json 格式"
    except Exception as e:
        return f"❌ 创建失败: {str(e)}"


# ============================================================================
# 清洗执行工具
# ============================================================================

@mcp.tool()
def execute_cleaning_plan(
    file_path: str,
    column_rule_mapping_json: str,
    output_dir: str = "data_cleaned",
    key_columns: str = ""
) -> str:
    """
    执行数据清洗计划
    
    Args:
        file_path: CSV文件路径
        column_rule_mapping_json: 列名到规则ID的映射，JSON格式:
            {"idcard": "rule_id_1", "qh": "rule_id_2"}
        output_dir: 输出目录（默认 data_cleaned）
        key_columns: 关键列名，用逗号分隔（用于提取不完整记录）
            
    Returns:
        清洗结果摘要
        
    示例：
        execute_cleaning_plan(
            file_path="data/person_info_government.csv",
            column_rule_mapping_json='{"idcard":"67...","qh":"68..."}',
            key_columns="idcard,qh,company_nature"
        )
    """
    import json
    
    try:
        # 解析输入
        column_rule_mapping = json.loads(column_rule_mapping_json)
        key_cols_list = [c.strip() for c in key_columns.split(",") if c.strip()] if key_columns else None
        
        # 执行清洗
        cleaned_df, stats = clean_csv_with_rules(
            csv_path=file_path,
            column_rule_mapping=column_rule_mapping,
            output_dir=output_dir,
            key_columns=key_cols_list
        )
        
        result = f"""✅ 数据清洗完成！

📊 清洗统计:
   - 原始行数: {stats['total_rows']}
   - 处理列数: {stats['columns_processed']}
   - 执行操作: {stats['operations_applied']}
   - 数据变更: {stats['total_changes']} 处
   - 错误记录: {stats['total_errors']} 条

📁 输出位置: {output_dir}/
   - {Path(file_path).stem}_clean.csv (纯净数据)
   - {Path(file_path).stem}_full.csv (完整数据)
   - {Path(file_path).stem}_report.txt (详细报告)
   - errors/ (错误记录目录)

{'='*80}
"""
        
        return result
        
    except json.JSONDecodeError as e:
        return f"❌ JSON解析失败: {str(e)}"
    except Exception as e:
        import traceback
        return f"❌ 清洗失败: {str(e)}\n\n{traceback.format_exc()}"


@mcp.tool()
def auto_clean_with_recommendations(
    file_path: str,
    output_dir: str = "data_cleaned"
) -> str:
    """
    自动清洗：根据推荐规则一键执行清洗
    
    功能：
    - 分析文件字段
    - 自动匹配规则
    - 执行清洗
    
    Args:
        file_path: CSV文件路径
        output_dir: 输出目录
        
    Returns:
        清洗结果
        
    示例：
        auto_clean_with_recommendations("data/person_info_government.csv")
    """
    try:
        # 1. 读取文件
        df = pl.read_csv(file_path)
        columns = df.columns
        
        # 2. 查找规则
        matches = rule_manager.find_rules_for_columns(columns)
        
        # 3. 构建映射（每列选择第一个匹配的规则）
        column_rule_mapping = {}
        for col, rules in matches.items():
            if rules:
                # 选择使用次数最多的规则
                best_rule = max(rules, key=lambda r: r.get("usage_count", 0))
                column_rule_mapping[col] = str(best_rule["_id"])
        
        if not column_rule_mapping:
            return "⚠️ 未找到任何匹配的规则，无法自动清洗。\n请使用 create_cleaning_rule() 创建规则。"
        
        # 4. 执行清洗
        result = f"""🤖 自动清洗模式
{'='*80}

📁 文件: {file_path}
🎯 匹配到 {len(column_rule_mapping)} 个字段的清洗规则

"""
        
        for col, rule_id in column_rule_mapping.items():
            rule = rule_manager.get_rule(rule_id)
            if rule:
                result += f"   - {col} -> {rule['name']}\n"
        
        result += "\n🚀 开始清洗...\n\n"
        
        # 执行
        cleaned_df, stats = clean_csv_with_rules(
            csv_path=file_path,
            column_rule_mapping=column_rule_mapping,
            output_dir=output_dir
        )
        
        result += f"""✅ 清洗完成！

📊 统计:
   - 原始行数: {stats['total_rows']}
   - 处理列数: {stats['columns_processed']}
   - 错误记录: {stats['total_errors']} 条

📁 输出: {output_dir}/
"""
        
        return result
        
    except Exception as e:
        import traceback
        return f"❌ 自动清洗失败: {str(e)}\n\n{traceback.format_exc()}"


# ============================================================================
# 资源 (Resources)
# ============================================================================

@mcp.resource("rules://all")
def view_all_rules() -> str:
    """快速查看所有清洗规则"""
    return list_all_rules()


# ============================================================================
# 启动服务器
# ============================================================================

if __name__ == "__main__":
    print("=" * 80)
    print("🚀 DataCleaningMaster V2 (规则驱动版) 正在启动...")
    print("=" * 80)
    print()
    print("✨ V2 新特性：")
    print("   - 规则驱动：清洗逻辑存储在MongoDB，可动态管理")
    print("   - 智能推荐：自动匹配适用的清洗规则")
    print("   - 可扩展：模型可创建新规则，系统自我进化")
    print()
    print("🔧 可用工具：")
    print("   📊 Schema分析")
    print("      - analyze_file_schema: 分析文件结构")
    print()
    print("   🎯 规则管理")
    print("      - list_all_rules: 列出所有规则")
    print("      - get_rule_details: 查看规则详情")
    print("      - recommend_rules_for_file: 智能推荐规则")
    print("      - create_cleaning_rule: 创建新规则")
    print()
    print("   🧹 清洗执行")
    print("      - execute_cleaning_plan: 执行清洗计划")
    print("      - auto_clean_with_recommendations: 一键自动清洗")
    print()
    print("=" * 80)
    print("💡 提示：")
    print("   1. 首次使用请运行: python migrate_rules_to_db.py")
    print("   2. 确保MongoDB正在运行")
    print("   3. 在LM Studio中配置此MCP服务器")
    print()
    print("🌐 服务器信息:")
    print("   - 模式: SSE")
    print("   - 地址: http://127.0.0.1:8000/sse")
    print("   - 端口: 8000 (FastMCP 默认端口)")
    print()
    print("📝 LM Studio 配置（mcp.json）示例:")
    print('{')
    print('  "mcpServers": {')
    print('    "DataCleaningMaster_V2": {')
    print('      "url": "http://127.0.0.1:8000/sse"')
    print('    }')
    print('  }')
    print('}')
    print()
    print("正在监听连接 (SSE, 端口 8000)...")
    print("=" * 80)
    print()
    
    # 使用 SSE 模式启动（使用 FastMCP 默认端口 8000）
    mcp.run(transport="sse")

