"""
枚举字段清洗器 (Categorical Cleaner)

功能：将各种枚举值标准化，处理同义词、拼写错误、空格等问题
"""

from typing import Optional, Dict, List
from collections import Counter


class CategoricalCleaner:
    """枚举字段清洗器 - 用于标准化分类/枚举类型的字段值"""
    
    def __init__(self, mapping: Optional[Dict[str, List[str]]] = None, 
                 whitelist: Optional[List[str]] = None):
        """
        初始化清洗器
        
        参数:
            mapping: 映射字典，格式为 {"标准值": ["同义词1", "同义词2", ...]}
            whitelist: 白名单，只有在白名单中的值才被认为是合法的
        """
        self.mapping = mapping or {}
        self.whitelist = whitelist
        
        # 构建反向映射：从同义词到标准值的快速查找字典
        self.reverse_mapping = {}
        for standard_value, variants in self.mapping.items():
            for variant in variants:
                # 统一转为小写并去除空格，实现模糊匹配
                self.reverse_mapping[variant.strip().lower()] = standard_value
    
    def clean(self, value: str) -> dict:
        """
        清洗单个枚举值
        
        参数:
            value: 原始枚举值
            
        返回:
            dict: 包含清洗结果的字典
                - original: 原始值
                - cleaned: 清洗后的值（标准格式）
                - status: 清洗状态（success/invalid/not_in_whitelist）
                - message: 说明信息
        """
        # 初始化返回结果字典
        result = {
            "original": value,
            "cleaned": None,
            "status": "invalid",
            "message": ""
        }
        
        # 1. 检查是否为空值或空字符串
        if not value or str(value).strip() == "":
            result["message"] = "空值"
            return result
        
        value_str = str(value).strip()  # 转为字符串并去除首尾空格
        
        # 2. 尝试从映射规则中查找标准值（不区分大小写）
        value_lower = value_str.lower()
        if value_lower in self.reverse_mapping:
            standard_value = self.reverse_mapping[value_lower]  # 获取对应的标准值
            result["status"] = "success"
            result["cleaned"] = standard_value
            result["message"] = "映射成功"
            return result
        
        # 3. 如果没有映射规则，使用原值（已去除多余空格）
        cleaned_value = value_str
        
        # 4. 如果设置了白名单，检查清洗后的值是否在白名单中
        if self.whitelist is not None:
            if cleaned_value not in self.whitelist:
                result["status"] = "not_in_whitelist"
                result["cleaned"] = cleaned_value
                result["message"] = f"不在白名单中"
                return result
        
        # 5. 所有检查都通过，清洗成功
        result["status"] = "success"
        result["cleaned"] = cleaned_value
        result["message"] = "清洗成功"
        
        return result
    
    def clean_column(self, value_series: list) -> dict:
        """
        批量清洗枚举列
        
        参数:
            value_series: 枚举值列表
            
        返回:
            dict: 包含批量清洗结果的字典
                - cleaned_data: 清洗后的数据列表
                - statistics: 统计信息
                - value_distribution: 值分布统计
        """
        cleaned_data = []  # 存储每个值的清洗结果
        # 初始化统计计数器
        stats = {
            "total": len(value_series),
            "success": 0,
            "invalid": 0,
            "not_in_whitelist": 0,
        }
        
        # 使用Counter统计原始值和清洗后值的分布
        original_distribution = Counter()
        cleaned_distribution = Counter()
        
        # 逐个清洗每个值
        for value in value_series:
            result = self.clean(value)  # 调用单值清洗方法
            cleaned_data.append(result)
            stats[result["status"]] += 1  # 更新对应状态的计数
            
            # 统计值的分布情况
            original_distribution[str(value).strip() if value else None] += 1
            if result["cleaned"]:
                cleaned_distribution[result["cleaned"]] += 1
        
        # 返回完整的清洗结果，按出现频率排序
        return {
            "cleaned_data": cleaned_data,
            "statistics": stats,
            "original_distribution": dict(original_distribution.most_common()),
            "cleaned_distribution": dict(cleaned_distribution.most_common()),
        }
    
    def analyze_values(self, value_series: list) -> dict:
        """
        分析枚举值的分布，用于发现数据质量问题和构建映射规则
        
        参数:
            value_series: 枚举值列表
            
        返回:
            dict: 分析结果
                - total_count: 总数
                - unique_count: 唯一值数量
                - distribution: 值分布（从高到低）
                - suspicious_values: 可疑值（低频值）
        """
        # 统计每个值出现的次数
        counter = Counter(str(v).strip() if v else None for v in value_series)
        total = len(value_series)
        
        # 识别低频值（出现频率 < 1%），这些可能是错误或异常值
        suspicious_threshold = total * 0.01
        suspicious_values = [
            (value, count) for value, count in counter.items() 
            if count < suspicious_threshold and value is not None
        ]
        
        return {
            "total_count": total,
            "unique_count": len(counter),
            "distribution": dict(counter.most_common()),  # 按频率从高到低排序
            "suspicious_values": suspicious_values,
        }

