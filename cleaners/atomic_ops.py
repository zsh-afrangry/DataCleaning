"""
原子操作函数库 (Atomic Operations Library)

本模块提供无状态、可复用的数据清洗原子操作。
每个函数对应一种基础清洗操作，可以通过规则引擎动态组合调用。

设计理念：
1. 纯函数：输入 Polars Series，返回处理后的 Series 和元数据
2. 无副作用：不修改原数据，总是返回新副本
3. 统一接口：所有函数返回 (Series, metadata) 元组
4. 可配置：通过参数控制行为细节
"""

import polars as pl
import re
from typing import Tuple, Dict, Any, Optional, List
from datetime import datetime


# ============================================================================
# 返回值结构说明
# ============================================================================
# 所有原子操作返回: (processed_series, metadata)
# - processed_series: 处理后的 Polars Series
# - metadata: Dict，包含:
#   - "changed_count": 变更的行数
#   - "error_count": 错误/无效的行数
#   - "success": 是否成功执行
#   - "message": 执行信息
# ============================================================================


def op_strip(series: pl.Series, chars: Optional[str] = None) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    去除字符串前后空白字符
    
    Args:
        series: 输入的 Polars Series
        chars: 要去除的字符（默认为空格、制表符、换行符）
        
    Returns:
        (processed_series, metadata)
    """
    original = series
    
    # 转为字符串类型
    if series.dtype != pl.Utf8:
        series = series.cast(pl.Utf8)
    
    # 去除空格
    if chars:
        processed = series.str.strip_chars(chars)
    else:
        processed = series.str.strip_chars()
    
    # 统计变化
    changed = (original != processed).sum()
    
    metadata = {
        "changed_count": changed,
        "error_count": 0,
        "success": True,
        "message": f"去除空格，{changed} 行发生变化"
    }
    
    return processed, metadata


def op_regex_match(
    series: pl.Series, 
    pattern: str, 
    action_on_fail: str = "null"
) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    正则表达式匹配验证
    
    Args:
        series: 输入的 Polars Series
        pattern: 正则表达式模式
        action_on_fail: 失败时的操作
            - "null": 设为 null
            - "keep": 保持原值
            - "flag": 保持原值但标记（返回元数据）
            
    Returns:
        (processed_series, metadata)
    """
    # 转为字符串
    if series.dtype != pl.Utf8:
        series = series.cast(pl.Utf8)
    
    # 正则匹配
    is_valid = series.str.contains(pattern)
    valid_count = is_valid.sum()
    invalid_count = len(series) - valid_count
    
    # 根据策略处理
    if action_on_fail == "null":
        processed = pl.when(is_valid).then(series).otherwise(None)
    elif action_on_fail == "keep":
        processed = series
    else:  # flag
        processed = series
    
    metadata = {
        "changed_count": invalid_count if action_on_fail == "null" else 0,
        "error_count": invalid_count,
        "success": True,
        "message": f"正则校验: {valid_count} 有效, {invalid_count} 无效",
        "invalid_indices": series.filter(~is_valid).to_list() if action_on_fail == "flag" else []
    }
    
    return processed, metadata


def op_replace_all(
    series: pl.Series,
    pattern: str,
    replacement: str,
    is_regex: bool = True
) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    字符串替换操作
    
    Args:
        series: 输入的 Polars Series
        pattern: 要替换的模式（正则或字面值）
        replacement: 替换为的内容
        is_regex: 是否使用正则表达式
        
    Returns:
        (processed_series, metadata)
    """
    if series.dtype != pl.Utf8:
        series = series.cast(pl.Utf8)
    
    original = series
    
    if is_regex:
        processed = series.str.replace_all(pattern, replacement)
    else:
        # 字面值替换
        processed = series.str.replace(pattern, replacement)
    
    changed = (original != processed).sum()
    
    metadata = {
        "changed_count": changed,
        "error_count": 0,
        "success": True,
        "message": f"替换操作: {changed} 行发生变化"
    }
    
    return processed, metadata


def op_transform_case(
    series: pl.Series,
    case_type: str = "upper"
) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    大小写转换
    
    Args:
        series: 输入的 Polars Series
        case_type: 转换类型
            - "upper": 全大写
            - "lower": 全小写
            - "title": 首字母大写
            
    Returns:
        (processed_series, metadata)
    """
    if series.dtype != pl.Utf8:
        series = series.cast(pl.Utf8)
    
    if case_type == "upper":
        processed = series.str.to_uppercase()
    elif case_type == "lower":
        processed = series.str.to_lowercase()
    elif case_type == "title":
        processed = series.str.to_titlecase()
    else:
        processed = series
    
    changed = (series != processed).sum()
    
    metadata = {
        "changed_count": changed,
        "error_count": 0,
        "success": True,
        "message": f"大小写转换({case_type}): {changed} 行变化"
    }
    
    return processed, metadata


def op_fill_null(
    series: pl.Series,
    fill_value: Any = None,
    strategy: str = "value"
) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    填充缺失值
    
    Args:
        series: 输入的 Polars Series
        fill_value: 填充值
        strategy: 填充策略
            - "value": 使用指定值
            - "forward": 前向填充
            - "backward": 后向填充
            - "mean": 平均值（数值列）
            
    Returns:
        (processed_series, metadata)
    """
    null_count = series.is_null().sum()
    
    if strategy == "value":
        processed = series.fill_null(fill_value)
    elif strategy == "forward":
        processed = series.fill_null(strategy="forward")
    elif strategy == "backward":
        processed = series.fill_null(strategy="backward")
    elif strategy == "mean":
        if series.dtype in [pl.Int64, pl.Float64, pl.Int32, pl.Float32]:
            mean_val = series.mean()
            processed = series.fill_null(mean_val)
        else:
            processed = series
            null_count = 0  # 无法处理
    else:
        processed = series
    
    metadata = {
        "changed_count": null_count,
        "error_count": 0,
        "success": True,
        "message": f"填充缺失值({strategy}): {null_count} 个"
    }
    
    return processed, metadata


def op_standardize_enum(
    series: pl.Series,
    mapping: Dict[str, str],
    case_sensitive: bool = False
) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    枚举值标准化（映射）
    
    Args:
        series: 输入的 Polars Series
        mapping: 映射字典，{"原值": "标准值"}
        case_sensitive: 是否区分大小写
        
    Returns:
        (processed_series, metadata)
    """
    if series.dtype != pl.Utf8:
        series = series.cast(pl.Utf8)
    
    # 构建反向映射（支持多对一）
    if not case_sensitive:
        # 转为小写键
        mapping_lower = {k.lower(): v for k, v in mapping.items()}
        series_lower = series.str.to_lowercase()
        
        # 映射
        processed = series_lower.map_elements(
            lambda x: mapping_lower.get(x, None) if x else None,
            return_dtype=pl.Utf8
        )
    else:
        processed = series.map_elements(
            lambda x: mapping.get(x, None) if x else None,
            return_dtype=pl.Utf8
        )
    
    # 统计
    mapped_count = processed.is_not_null().sum()
    unmapped_count = processed.is_null().sum()
    
    metadata = {
        "changed_count": mapped_count,
        "error_count": unmapped_count,
        "success": True,
        "message": f"枚举标准化: {mapped_count} 成功映射, {unmapped_count} 未匹配"
    }
    
    return processed, metadata


def op_parse_datetime(
    series: pl.Series,
    format: Optional[str] = None,
    strict: bool = False
) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    解析日期时间字符串
    
    Args:
        series: 输入的 Polars Series
        format: 日期格式字符串（如 "%Y-%m-%d"）
        strict: 是否严格模式（失败时报错）
        
    Returns:
        (processed_series, metadata)
    """
    if series.dtype != pl.Utf8:
        series = series.cast(pl.Utf8)
    
    try:
        if format:
            processed = series.str.strptime(pl.Datetime, format=format, strict=strict)
        else:
            processed = series.str.strptime(pl.Datetime, strict=strict)
        
        # 统计
        success_count = processed.is_not_null().sum()
        fail_count = len(series) - success_count
        
        metadata = {
            "changed_count": success_count,
            "error_count": fail_count,
            "success": True,
            "message": f"日期解析: {success_count} 成功, {fail_count} 失败"
        }
    except Exception as e:
        processed = series
        metadata = {
            "changed_count": 0,
            "error_count": len(series),
            "success": False,
            "message": f"日期解析失败: {str(e)}"
        }
    
    return processed, metadata


def op_validate_range(
    series: pl.Series,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
    action_on_fail: str = "null"
) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    数值范围验证
    
    Args:
        series: 输入的 Polars Series
        min_val: 最小值（包含）
        max_val: 最大值（包含）
        action_on_fail: 失败时的操作 ("null", "keep", "flag")
        
    Returns:
        (processed_series, metadata)
    """
    # 确保是数值类型
    if series.dtype not in [pl.Int64, pl.Float64, pl.Int32, pl.Float32]:
        try:
            series = series.cast(pl.Float64)
        except:
            metadata = {
                "changed_count": 0,
                "error_count": len(series),
                "success": False,
                "message": "无法转换为数值类型"
            }
            return series, metadata
    
    # 范围检查
    is_valid = pl.lit(True)
    if min_val is not None:
        is_valid = is_valid & (series >= min_val)
    if max_val is not None:
        is_valid = is_valid & (series <= max_val)
    
    valid_count = is_valid.sum()
    invalid_count = len(series) - valid_count
    
    # 处理无效值
    if action_on_fail == "null":
        processed = pl.when(is_valid).then(series).otherwise(None)
    else:
        processed = series
    
    metadata = {
        "changed_count": invalid_count if action_on_fail == "null" else 0,
        "error_count": invalid_count,
        "success": True,
        "message": f"范围验证[{min_val}, {max_val}]: {valid_count} 有效, {invalid_count} 超范围"
    }
    
    return processed, metadata


def op_length_check(
    series: pl.Series,
    exact: Optional[int] = None,
    min_len: Optional[int] = None,
    max_len: Optional[int] = None,
    action_on_fail: str = "null"
) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    字符串长度检查
    
    Args:
        series: 输入的 Polars Series
        exact: 精确长度
        min_len: 最小长度
        max_len: 最大长度
        action_on_fail: 失败时的操作
        
    Returns:
        (processed_series, metadata)
    """
    if series.dtype != pl.Utf8:
        series = series.cast(pl.Utf8)
    
    lengths = series.str.len_chars()
    
    # 长度检查
    is_valid = pl.lit(True)
    if exact is not None:
        is_valid = is_valid & (lengths == exact)
    else:
        if min_len is not None:
            is_valid = is_valid & (lengths >= min_len)
        if max_len is not None:
            is_valid = is_valid & (lengths <= max_len)
    
    valid_count = is_valid.sum()
    invalid_count = len(series) - valid_count
    
    if action_on_fail == "null":
        processed = pl.when(is_valid).then(series).otherwise(None)
    else:
        processed = series
    
    metadata = {
        "changed_count": invalid_count if action_on_fail == "null" else 0,
        "error_count": invalid_count,
        "success": True,
        "message": f"长度检查: {valid_count} 有效, {invalid_count} 不符合"
    }
    
    return processed, metadata


# ============================================================================
# 操作注册表 - 用于动态调用
# ============================================================================

OPERATION_REGISTRY = {
    "strip": op_strip,
    "regex_match": op_regex_match,
    "replace_all": op_replace_all,
    "transform_case": op_transform_case,
    "fill_null": op_fill_null,
    "standardize_enum": op_standardize_enum,
    "parse_datetime": op_parse_datetime,
    "validate_range": op_validate_range,
    "length_check": op_length_check,
}


def execute_operation(op_name: str, series: pl.Series, params: Dict[str, Any]) -> Tuple[pl.Series, Dict[str, Any]]:
    """
    动态执行指定的原子操作
    
    Args:
        op_name: 操作名称（如 "strip", "regex_match"）
        series: 输入的 Series
        params: 操作参数字典
        
    Returns:
        (processed_series, metadata)
    """
    if op_name not in OPERATION_REGISTRY:
        metadata = {
            "changed_count": 0,
            "error_count": 0,
            "success": False,
            "message": f"未知的操作: {op_name}"
        }
        return series, metadata
    
    op_func = OPERATION_REGISTRY[op_name]
    
    try:
        return op_func(series, **params)
    except Exception as e:
        metadata = {
            "changed_count": 0,
            "error_count": len(series),
            "success": False,
            "message": f"操作执行失败: {str(e)}"
        }
        return series, metadata

