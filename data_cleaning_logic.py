"""
数据清洗核心逻辑 - MongoDB集成版本

整合数据探查、数据清洗功能，并将结果持久化到MongoDB
"""

import pymongo
import datetime
from bson import ObjectId
from bson.errors import InvalidId
from pathlib import Path
import sys
import io
from typing import Optional, Dict, Any

# 导入配置
from data_cleaning_config import (
    MONGO_URI, DB_NAME, 
    REPORTS_COLLECTION, CLEANING_LOGS_COLLECTION, DATASETS_COLLECTION,
    DEFAULT_OUTPUT_DIR, DEFAULT_REPORTS_DIR
)

# 导入现有的清洗和探查函数
from clean_person_info_government import (
    load_raw_df, clean_person_info, 
    extract_error_reports, save_outputs
)
from explore_person_info_government import explore_person_info_government


# ============================================================================
# MongoDB 连接管理
# ============================================================================

def get_db():
    """
    获取数据库连接
    
    Returns:
        pymongo.database.Database: 数据库对象，如果连接失败返回None
    """
    try:
        client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000)
        client.server_info()  # 触发连接检查
        return client[DB_NAME]
    except Exception as e:
        print(f"❌ MongoDB连接失败: {e}", file=sys.stderr)
        return None


# ============================================================================
# 数据探查功能 (Exploration)
# ============================================================================

def run_exploration(file_path: str, dataset_name: Optional[str] = None) -> str:
    """
    运行数据探查并保存到MongoDB
    
    功能：
    1. 调用explore_person_info_government进行数据探查
    2. 将报告保存到MongoDB
    3. 同时保存到本地文件（保持向后兼容）
    
    Args:
        file_path: CSV文件路径
        dataset_name: 数据集名称（可选），用于标识
        
    Returns:
        str: 探查结果摘要，包含报告ID和关键信息
    """
    db = get_db()
    if db is None:
        return "❌ 数据库未连接，无法保存报告到MongoDB"
    
    try:
        # 1. 捕获探查输出
        old_stdout = sys.stdout
        sys.stdout = buffer = io.StringIO()
        
        # 运行探查
        explore_person_info_government(file_path)
        
        # 获取输出内容
        report_content = buffer.getvalue()
        sys.stdout = old_stdout
        
        # 2. 提取关键统计信息（用于快速查询）
        stats = _extract_stats_from_report(report_content)
        
        # 3. 准备MongoDB文档
        if dataset_name is None:
            dataset_name = Path(file_path).stem
        
        doc = {
            "dataset_name": dataset_name,
            "file_path": str(Path(file_path).absolute()),
            "report_content": report_content,
            "stats": stats,
            "created_at": datetime.datetime.now(),
            "type": "exploration",
            "status": "completed"
        }
        
        # 4. 保存到MongoDB
        result = db[REPORTS_COLLECTION].insert_one(doc)
        report_id = str(result.inserted_id)
        
        # 5. 同时保存到本地文件（保持现有功能）
        report_dir = Path(DEFAULT_REPORTS_DIR)
        report_dir.mkdir(exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = report_dir / f"explore_{dataset_name}_{timestamp}.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        # 6. 提取摘要信息
        summary = _extract_summary_from_report(report_content)
        
        # 7. 返回结果
        return f"""✅ 数据探查完成！

📊 报告ID: {report_id}
📁 本地文件: {report_file}
📂 数据集: {dataset_name}

📈 关键统计:
{summary}

💡 提示: 使用 get_report_by_id("{report_id}") 查看完整报告
"""
        
    except Exception as e:
        sys.stdout = old_stdout
        import traceback
        error_detail = traceback.format_exc()
        return f"❌ 探查失败: {str(e)}\n\n详细错误:\n{error_detail}"


def _extract_stats_from_report(report_content: str) -> Dict[str, Any]:
    """
    从报告内容中提取关键统计信息
    
    Args:
        report_content: 完整的报告文本
        
    Returns:
        dict: 统计信息字典
    """
    stats = {
        "total_rows": None,
        "total_columns": None,
        "duplicate_records": None,
        "missing_fields": {},
        "data_quality_issues": []
    }
    
    try:
        # 提取行列信息
        if "数据维度:" in report_content:
            for line in report_content.split('\n'):
                if "数据维度:" in line:
                    # 格式: "> 数据维度: 1000 行 × 6 列"
                    parts = line.split(':')[1].strip().split('×')
                    if len(parts) == 2:
                        rows = int(parts[0].strip().split()[0])
                        cols = int(parts[1].strip().split()[0])
                        stats["total_rows"] = rows
                        stats["total_columns"] = cols
                    break
        
        # 提取重复记录信息
        if "重复条数:" in report_content:
            for line in report_content.split('\n'):
                if "重复条数:" in line:
                    dup_count = int(line.split(':')[1].strip())
                    stats["duplicate_records"] = dup_count
                    break
        
        # 标记质量问题
        if "[!]" in report_content:
            stats["has_quality_issues"] = True
        else:
            stats["has_quality_issues"] = False
            
    except Exception as e:
        print(f"Warning: Failed to extract stats: {e}", file=sys.stderr)
    
    return stats


def _extract_summary_from_report(report_content: str) -> str:
    """
    从报告中提取问题小结部分
    
    Args:
        report_content: 完整的报告文本
        
    Returns:
        str: 摘要信息
    """
    try:
        # 提取【Step 6】问题小结部分
        if "【Step 6】问题小结" in report_content:
            start_idx = report_content.find("【Step 6】问题小结")
            end_idx = report_content.find("数据探查完成", start_idx)
            if end_idx == -1:
                end_idx = len(report_content)
            
            summary_section = report_content[start_idx:end_idx]
            # 取前500个字符
            return summary_section[:800].strip()
        else:
            # 如果找不到小结，返回前300个字符
            return report_content[:300] + "..."
    except Exception:
        return "无法提取摘要"


# ============================================================================
# 数据清洗功能 (Cleaning)
# ============================================================================

def run_cleaning(file_path: str, output_dir: str = None) -> str:
    """
    运行数据清洗并记录到MongoDB
    
    功能：
    1. 调用clean_person_info进行数据清洗
    2. 生成清洗后的数据文件
    3. 将清洗日志保存到MongoDB
    
    Args:
        file_path: CSV文件路径
        output_dir: 输出目录（可选）
        
    Returns:
        str: 清洗结果摘要
    """
    db = get_db()
    if db is None:
        return "⚠️ 数据库未连接，清洗将继续但不会记录到MongoDB"
    
    if output_dir is None:
        output_dir = DEFAULT_OUTPUT_DIR
    
    try:
        # 1. 运行清洗流程
        print(f"开始清洗数据: {file_path}")
        df_raw = load_raw_df(file_path)
        df_cleaned = clean_person_info(df_raw)
        errors = extract_error_reports(df_cleaned)
        save_outputs(df_cleaned, errors, output_dir)
        
        # 2. 统计清洗结果
        original_rows = df_raw.height
        cleaned_rows = df_cleaned.height
        complete_records = df_cleaned.filter(
            df_cleaned.get_column('record_is_complete')
        ).height
        
        error_summary = {}
        if errors:
            error_summary = {k: len(v) for k, v in errors.items()}
        
        # 3. 记录清洗日志到MongoDB
        doc = {
            "file_path": str(Path(file_path).absolute()),
            "output_dir": str(Path(output_dir).absolute()),
            "dataset_name": Path(file_path).stem,
            "original_rows": original_rows,
            "cleaned_rows": cleaned_rows,
            "complete_records": complete_records,
            "error_types": list(errors.keys()) if errors else [],
            "error_counts": error_summary,
            "created_at": datetime.datetime.now(),
            "type": "cleaning",
            "status": "completed"
        }
        
        result = db[CLEANING_LOGS_COLLECTION].insert_one(doc)
        log_id = str(result.inserted_id)
        
        # 4. 构建返回消息
        error_info = ""
        if error_summary:
            error_info = "\n❌ 错误统计:\n"
            for error_type, count in error_summary.items():
                error_info += f"   - {error_type}: {count} 条\n"
        
        return f"""✅ 数据清洗完成！

📊 清洗日志ID: {log_id}
📁 输出目录: {output_dir}/
📂 数据集: {Path(file_path).stem}

📈 清洗统计:
   - 原始数据: {original_rows} 行
   - 处理后: {cleaned_rows} 行
   - 完整记录: {complete_records} 行
   - 完整率: {complete_records/original_rows*100:.2f}%
{error_info}
📄 输出文件:
   - person_info_government_clean.csv (干净数据)
   - person_info_government_full_cleaned.csv (完整数据)
   - cleaning_summary.txt (清洗摘要)
   - errors/ (错误报告目录)

💡 提示: 使用 get_cleaning_log("{log_id}") 查看详细日志
"""
        
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        return f"❌ 清洗失败: {str(e)}\n\n详细错误:\n{error_detail}"


# ============================================================================
# 报告查询功能
# ============================================================================

def fetch_report(report_id: str) -> str:
    """
    从MongoDB获取指定的探查报告
    
    Args:
        report_id: 报告的MongoDB ObjectId（24位hex字符串）
        
    Returns:
        str: 完整的探查报告内容
    """
    db = get_db()
    if db is None:
        return "❌ 数据库未连接"
    
    try:
        obj_id = ObjectId(report_id)
        report = db[REPORTS_COLLECTION].find_one({"_id": obj_id})
        
        if not report:
            return f"❌ 未找到ID为 {report_id} 的报告"
        
        return f"""{'='*80}
📊 数据探查报告
{'='*80}

🆔 报告ID: {report_id}
📂 数据集: {report['dataset_name']}
📅 创建时间: {report['created_at'].strftime('%Y-%m-%d %H:%M:%S')}
📁 文件路径: {report['file_path']}

{'='*80}
{report['report_content']}
"""
    except InvalidId:
        return f"❌ 错误：提供的ID格式不正确。ID应为24位十六进制字符串。"
    except Exception as e:
        return f"❌ 获取报告失败: {str(e)}"


def list_reports(limit: int = 10, report_type: str = None) -> str:
    """
    列出最近的报告
    
    Args:
        limit: 返回报告数量（默认10）
        report_type: 报告类型过滤（可选）: "exploration" 或 "cleaning"
        
    Returns:
        str: 报告列表
    """
    db = get_db()
    if db is None:
        return "❌ 数据库未连接"
    
    try:
        # 构建查询条件
        query = {}
        if report_type:
            query["type"] = report_type
        
        # 查询探查报告
        reports = list(
            db[REPORTS_COLLECTION]
            .find(query)
            .sort("created_at", -1)
            .limit(limit)
        )
        
        if not reports:
            return "📭 暂无报告"
        
        result = f"📊 找到 {len(reports)} 个探查报告：\n\n"
        for r in reports:
            created_time = r['created_at'].strftime('%Y-%m-%d %H:%M:%S')
            result += f"""{'─'*60}
🆔 ID: {str(r['_id'])}
📂 数据集: {r['dataset_name']}
📅 时间: {created_time}
📁 文件: {r['file_path']}
"""
            # 显示关键统计
            if 'stats' in r and r['stats']:
                stats = r['stats']
                if stats.get('total_rows'):
                    result += f"📈 行数: {stats['total_rows']}, 列数: {stats.get('total_columns', 'N/A')}\n"
                if stats.get('has_quality_issues'):
                    result += "⚠️ 存在数据质量问题\n"
        
        result += f"\n{'─'*60}\n"
        result += "💡 提示: 使用 get_report_by_id(\"report_id\") 查看完整报告\n"
        
        return result
        
    except Exception as e:
        return f"❌ 查询失败: {str(e)}"


def list_cleaning_logs(limit: int = 10) -> str:
    """
    列出最近的清洗日志
    
    Args:
        limit: 返回日志数量（默认10）
        
    Returns:
        str: 清洗日志列表
    """
    db = get_db()
    if db is None:
        return "❌ 数据库未连接"
    
    try:
        logs = list(
            db[CLEANING_LOGS_COLLECTION]
            .find()
            .sort("created_at", -1)
            .limit(limit)
        )
        
        if not logs:
            return "📭 暂无清洗日志"
        
        result = f"🧹 找到 {len(logs)} 个清洗日志：\n\n"
        for log in logs:
            created_time = log['created_at'].strftime('%Y-%m-%d %H:%M:%S')
            complete_rate = (log['complete_records'] / log['original_rows'] * 100) if log['original_rows'] > 0 else 0
            
            result += f"""{'─'*60}
🆔 ID: {str(log['_id'])}
📂 数据集: {log['dataset_name']}
📅 时间: {created_time}
📈 原始: {log['original_rows']} 行 → 完整: {log['complete_records']} 行 ({complete_rate:.1f}%)
"""
            if log.get('error_counts'):
                result += "❌ 错误: "
                error_list = [f"{k}({v})" for k, v in log['error_counts'].items()]
                result += ", ".join(error_list) + "\n"
        
        result += f"\n{'─'*60}\n"
        result += "💡 提示: 使用 get_cleaning_log(\"log_id\") 查看详细日志\n"
        
        return result
        
    except Exception as e:
        return f"❌ 查询失败: {str(e)}"


def get_cleaning_log(log_id: str) -> str:
    """
    获取指定的清洗日志详情
    
    Args:
        log_id: 清洗日志的MongoDB ObjectId
        
    Returns:
        str: 详细的清洗日志
    """
    db = get_db()
    if db is None:
        return "❌ 数据库未连接"
    
    try:
        obj_id = ObjectId(log_id)
        log = db[CLEANING_LOGS_COLLECTION].find_one({"_id": obj_id})
        
        if not log:
            return f"❌ 未找到ID为 {log_id} 的清洗日志"
        
        error_detail = ""
        if log.get('error_counts'):
            error_detail = "\n❌ 错误详情:\n"
            for error_type, count in log['error_counts'].items():
                error_detail += f"   - {error_type}: {count} 条\n"
        
        complete_rate = (log['complete_records'] / log['original_rows'] * 100) if log['original_rows'] > 0 else 0
        
        return f"""{'='*80}
🧹 数据清洗日志
{'='*80}

🆔 日志ID: {log_id}
📂 数据集: {log['dataset_name']}
📅 清洗时间: {log['created_at'].strftime('%Y-%m-%d %H:%M:%S')}
📁 源文件: {log['file_path']}
📁 输出目录: {log['output_dir']}

📈 清洗统计:
   - 原始记录数: {log['original_rows']} 行
   - 处理后记录数: {log['cleaned_rows']} 行
   - 完整记录数: {log['complete_records']} 行
   - 完整率: {complete_rate:.2f}%
{error_detail}
✅ 状态: {log['status']}

{'='*80}
"""
    except InvalidId:
        return f"❌ 错误：提供的ID格式不正确。ID应为24位十六进制字符串。"
    except Exception as e:
        return f"❌ 获取日志失败: {str(e)}"


# ============================================================================
# 数据集管理功能
# ============================================================================

def register_dataset(file_path: str, dataset_name: str, description: str = "") -> str:
    """
    注册一个新的数据集到系统
    
    Args:
        file_path: 数据集文件路径
        dataset_name: 数据集名称
        description: 数据集描述（可选）
        
    Returns:
        str: 注册结果
    """
    db = get_db()
    if db is None:
        return "❌ 数据库未连接"
    
    try:
        doc = {
            "name": dataset_name,
            "file_path": str(Path(file_path).absolute()),
            "description": description,
            "registered_at": datetime.datetime.now(),
            "last_explored": None,
            "last_cleaned": None,
            "exploration_count": 0,
            "cleaning_count": 0
        }
        
        result = db[DATASETS_COLLECTION].insert_one(doc)
        
        return f"""✅ 数据集注册成功！

📊 数据集ID: {str(result.inserted_id)}
📂 名称: {dataset_name}
📁 路径: {file_path}
📝 描述: {description or '(无)'}
"""
    except Exception as e:
        return f"❌ 注册失败: {str(e)}"


def list_datasets() -> str:
    """
    列出所有已注册的数据集
    
    Returns:
        str: 数据集列表
    """
    db = get_db()
    if db is None:
        return "❌ 数据库未连接"
    
    try:
        datasets = list(db[DATASETS_COLLECTION].find())
        
        if not datasets:
            return "📭 暂无已注册的数据集"
        
        result = f"📊 找到 {len(datasets)} 个数据集：\n\n"
        for ds in datasets:
            result += f"""{'─'*60}
🆔 ID: {str(ds['_id'])}
📂 名称: {ds['name']}
📁 路径: {ds['file_path']}
📝 描述: {ds.get('description', '(无)')}
📅 注册时间: {ds['registered_at'].strftime('%Y-%m-%d %H:%M:%S')}
📊 探查次数: {ds.get('exploration_count', 0)}
🧹 清洗次数: {ds.get('cleaning_count', 0)}
"""
        
        result += f"\n{'─'*60}\n"
        
        return result
        
    except Exception as e:
        return f"❌ 查询失败: {str(e)}"

