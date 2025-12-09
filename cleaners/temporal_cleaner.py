"""
时间字段清洗器 (Temporal Cleaner)

功能：将各种格式的时间字符串统一转换为标准格式
"""

from datetime import datetime
from typing import Optional


class TemporalCleaner:
    """时间字段清洗器 - 用于标准化各种格式的时间字符串"""
    
    def __init__(self):
        """初始化清洗器，定义支持的时间格式和合理范围"""
        # 定义多种可能的时间格式（按优先级从高到低排序）
        self.time_formats = [
            "%Y-%m-%dT%H:%M:%S.%f",      # ISO格式带毫秒: 2021-06-16T03:05:39.000000
            "%Y-%m-%dT%H:%M:%S",         # ISO格式: 2021-06-16T03:05:39
            "%Y-%m-%d %H:%M:%S",         # 标准格式: 2021-06-16 03:05:39
            "%Y/%m/%d %H:%M:%S",         # 斜杠格式: 2021/06/16 03:05:39
            "%Y-%m-%d",                  # 仅日期: 2021-06-16
            "%Y/%m/%d",                  # 仅日期斜杠: 2021/06/16
            "%Y%m%d",                    # 紧凑格式: 20210616
        ]
        
        # 定义统一的输出格式（标准时间格式）
        self.output_format = "%Y-%m-%d %H:%M:%S"
        
        # 定义合理的时间范围（超出此范围的时间可能是错误数据）
        self.min_year = 1950
        self.max_year = 2030
    
    def clean(self, time_str: str) -> dict:
        """
        清洗单个时间字符串
        
        参数:
            time_str: 原始时间字符串
            
        返回:
            dict: 包含清洗结果的字典
                - original: 原始值
                - cleaned: 清洗后的值（标准格式）
                - status: 清洗状态（success/invalid/out_of_range）
                - message: 说明信息
        """
        # 初始化返回结果字典
        result = {
            "original": time_str,
            "cleaned": None,
            "status": "invalid",
            "message": ""
        }
        
        # 1. 检查是否为空值
        if not time_str or str(time_str).strip() == "":
            result["message"] = "空值"
            return result
        
        time_str = str(time_str).strip()  # 转为字符串并去除首尾空格
        
        # 2. 检查是否为数据库中常见的非法占位符
        if time_str in ["0000-00-00", "0000-00-00 00:00:00", "1900-01-01"]:
            result["message"] = "非法占位符"
            return result
        
        # 3. 尝试用预定义的多种格式逐一解析
        parsed_time = None
        for fmt in self.time_formats:
            try:
                parsed_time = datetime.strptime(time_str, fmt)  # 尝试解析
                break  # 解析成功则跳出循环
            except ValueError:
                continue  # 解析失败则尝试下一个格式
        
        # 4. 如果所有格式都无法解析，返回无效状态
        if parsed_time is None:
            result["message"] = f"无法解析的格式"
            return result
        
        # 5. 检查时间是否在合理范围内（如1800年或2100年可能是错误数据）
        if parsed_time.year < self.min_year or parsed_time.year > self.max_year:
            result["status"] = "out_of_range"
            result["cleaned"] = parsed_time.strftime(self.output_format)
            result["message"] = f"时间超出合理范围 ({self.min_year}-{self.max_year})"
            return result
        
        # 6. 清洗成功，将时间格式化为标准输出格式
        result["status"] = "success"
        result["cleaned"] = parsed_time.strftime(self.output_format)
        result["message"] = "清洗成功"
        
        return result
    
    def clean_column(self, time_series: list) -> dict:
        """
        批量清洗时间列
        
        参数:
            time_series: 时间字符串列表
            
        返回:
            dict: 包含批量清洗结果的字典
                - cleaned_data: 清洗后的数据列表
                - statistics: 统计信息
        """
        cleaned_data = []  # 存储每个时间值的清洗结果
        # 初始化统计计数器
        stats = {
            "total": len(time_series),
            "success": 0,
            "invalid": 0,
            "out_of_range": 0,
        }
        
        # 逐个清洗每个时间值
        for time_str in time_series:
            result = self.clean(time_str)  # 调用单值清洗方法
            cleaned_data.append(result)
            stats[result["status"]] += 1  # 更新对应状态的计数
        
        return {
            "cleaned_data": cleaned_data,
            "statistics": stats
        }

