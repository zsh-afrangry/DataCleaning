"""
规则管理器 (Rule Manager)

负责与 MongoDB 交互，管理数据清洗规则的 CRUD 操作。
"""

import pymongo
from bson import ObjectId
from bson.errors import InvalidId
from typing import List, Dict, Any, Optional
import re
from datetime import datetime

from data_cleaning_config import (
    MONGO_URI, DB_NAME, CLEANING_RULES_COLLECTION
)


def get_db():
    """获取数据库连接"""
    try:
        client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000)
        client.server_info()
        return client[DB_NAME]
    except Exception as e:
        print(f"❌ MongoDB连接失败: {e}")
        return None


# ============================================================================
# 规则 CRUD 操作
# ============================================================================

def create_rule(
    name: str,
    field_type: str,
    match_patterns: List[str],
    pipeline: List[Dict[str, Any]],
    description: str = ""
) -> str:
    """
    创建新的清洗规则
    
    Args:
        name: 规则名称
        field_type: 字段类型（业务语义，如 "idcard", "phone", "email"）
        match_patterns: 字段名匹配模式列表（支持正则）
        pipeline: 清洗流水线，格式: [{"op": "strip", "params": {}}, ...]
        description: 规则描述
        
    Returns:
        str: 创建的规则ID，失败返回错误信息
    """
    db = get_db()
    if db is None:
        return "数据库未连接"
    
    rule_doc = {
        "name": name,
        "field_type": field_type,
        "match_patterns": match_patterns,
        "pipeline": pipeline,
        "description": description,
        "created_at": datetime.now(),
        "updated_at": datetime.now(),
        "usage_count": 0,
        "is_active": True
    }
    
    try:
        result = db[CLEANING_RULES_COLLECTION].insert_one(rule_doc)
        return str(result.inserted_id)
    except Exception as e:
        return f"创建规则失败: {str(e)}"


def get_rule(rule_id: str) -> Optional[Dict[str, Any]]:
    """
    获取指定ID的规则
    
    Args:
        rule_id: 规则的MongoDB ObjectId
        
    Returns:
        规则文档，失败返回None
    """
    db = get_db()
    if db is None:
        return None
    
    try:
        obj_id = ObjectId(rule_id)
        rule = db[CLEANING_RULES_COLLECTION].find_one({"_id": obj_id})
        return rule
    except InvalidId:
        print(f"无效的规则ID: {rule_id}")
        return None
    except Exception as e:
        print(f"获取规则失败: {str(e)}")
        return None


def list_rules(field_type: Optional[str] = None, is_active: bool = True) -> List[Dict[str, Any]]:
    """
    列出所有规则
    
    Args:
        field_type: 按字段类型过滤（可选）
        is_active: 只列出激活的规则
        
    Returns:
        规则列表
    """
    db = get_db()
    if db is None:
        return []
    
    query = {"is_active": is_active} if is_active else {}
    if field_type:
        query["field_type"] = field_type
    
    try:
        rules = list(db[CLEANING_RULES_COLLECTION].find(query))
        return rules
    except Exception as e:
        print(f"列出规则失败: {str(e)}")
        return []


def update_rule(rule_id: str, updates: Dict[str, Any]) -> bool:
    """
    更新规则
    
    Args:
        rule_id: 规则ID
        updates: 要更新的字段字典
        
    Returns:
        bool: 是否成功
    """
    db = get_db()
    if db is None:
        return False
    
    try:
        obj_id = ObjectId(rule_id)
        updates["updated_at"] = datetime.now()
        
        result = db[CLEANING_RULES_COLLECTION].update_one(
            {"_id": obj_id},
            {"$set": updates}
        )
        return result.modified_count > 0
    except Exception as e:
        print(f"更新规则失败: {str(e)}")
        return False


def delete_rule(rule_id: str, soft_delete: bool = True) -> bool:
    """
    删除规则
    
    Args:
        rule_id: 规则ID
        soft_delete: 是否软删除（仅标记为非激活）
        
    Returns:
        bool: 是否成功
    """
    db = get_db()
    if db is None:
        return False
    
    try:
        obj_id = ObjectId(rule_id)
        
        if soft_delete:
            result = db[CLEANING_RULES_COLLECTION].update_one(
                {"_id": obj_id},
                {"$set": {"is_active": False, "deleted_at": datetime.now()}}
            )
            return result.modified_count > 0
        else:
            result = db[CLEANING_RULES_COLLECTION].delete_one({"_id": obj_id})
            return result.deleted_count > 0
    except Exception as e:
        print(f"删除规则失败: {str(e)}")
        return False


# ============================================================================
# 智能匹配功能
# ============================================================================

def find_rules_for_columns(columns: List[str]) -> Dict[str, List[Dict[str, Any]]]:
    """
    根据列名智能匹配适用的规则
    
    逻辑：
    1. 遍历所有激活的规则
    2. 对每个规则的 match_patterns 进行匹配（支持正则和字面值）
    3. 返回每个列名对应的规则列表
    
    Args:
        columns: 列名列表
        
    Returns:
        Dict，格式: {"column_name": [rule1, rule2, ...]}
    """
    db = get_db()
    if db is None:
        return {}
    
    # 获取所有激活的规则
    rules = list_rules(is_active=True)
    
    # 初始化结果
    result = {col: [] for col in columns}
    
    for rule in rules:
        match_patterns = rule.get("match_patterns", [])
        
        for col in columns:
            # 尝试匹配
            if _is_column_match(col, match_patterns):
                result[col].append(rule)
    
    return result


def _is_column_match(column_name: str, patterns: List[str]) -> bool:
    """
    判断列名是否匹配任一模式
    
    支持：
    - 精确匹配（不区分大小写）
    - 正则匹配
    - 包含匹配
    """
    column_lower = column_name.lower()
    
    for pattern in patterns:
        pattern_lower = pattern.lower()
        
        # 1. 精确匹配
        if column_lower == pattern_lower:
            return True
        
        # 2. 包含匹配
        if pattern_lower in column_lower:
            return True
        
        # 3. 正则匹配（如果pattern看起来像正则）
        try:
            if re.search(pattern_lower, column_lower):
                return True
        except re.error:
            # 不是有效的正则，跳过
            pass
    
    return False


def recommend_rules_for_columns(columns: List[str]) -> str:
    """
    为列名推荐清洗规则（格式化输出）
    
    Args:
        columns: 列名列表
        
    Returns:
        str: 格式化的推荐信息
    """
    matches = find_rules_for_columns(columns)
    
    if not any(matches.values()):
        return "📭 未找到匹配的规则。可能需要创建新规则。"
    
    result = "📊 规则推荐结果:\n\n"
    
    for col, rules in matches.items():
        if rules:
            result += f"🔹 字段 `{col}`:\n"
            for rule in rules:
                rule_id = str(rule["_id"])
                rule_name = rule["name"]
                field_type = rule.get("field_type", "未知")
                pipeline_count = len(rule.get("pipeline", []))
                
                result += f"   ✓ [{rule_name}] (ID: {rule_id[:8]}...)\n"
                result += f"     类型: {field_type}, 包含 {pipeline_count} 个操作\n"
            result += "\n"
        else:
            result += f"🔸 字段 `{col}`: ⚠️ 无匹配规则\n\n"
    
    return result


# ============================================================================
# 规则使用统计
# ============================================================================

def increment_rule_usage(rule_id: str):
    """
    增加规则使用计数
    
    Args:
        rule_id: 规则ID
    """
    db = get_db()
    if db is None:
        return
    
    try:
        obj_id = ObjectId(rule_id)
        db[CLEANING_RULES_COLLECTION].update_one(
            {"_id": obj_id},
            {"$inc": {"usage_count": 1}, "$set": {"last_used": datetime.now()}}
        )
    except Exception as e:
        print(f"更新使用统计失败: {str(e)}")


# ============================================================================
# 批量导入规则
# ============================================================================

def import_rules_from_dict(rules: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    批量导入规则
    
    Args:
        rules: 规则列表
        
    Returns:
        Dict: {"success": count, "failed": count, "ids": [rule_ids]}
    """
    db = get_db()
    if db is None:
        return {"success": 0, "failed": len(rules), "ids": []}
    
    success_count = 0
    failed_count = 0
    rule_ids = []
    
    for rule in rules:
        try:
            # 添加元数据
            rule["created_at"] = datetime.now()
            rule["updated_at"] = datetime.now()
            rule["usage_count"] = 0
            rule["is_active"] = True
            
            result = db[CLEANING_RULES_COLLECTION].insert_one(rule)
            rule_ids.append(str(result.inserted_id))
            success_count += 1
        except Exception as e:
            print(f"导入规则失败: {rule.get('name', '未知')}, 错误: {str(e)}")
            failed_count += 1
    
    return {
        "success": success_count,
        "failed": failed_count,
        "ids": rule_ids
    }

