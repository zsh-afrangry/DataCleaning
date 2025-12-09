"""
通用清洗引擎 (Universal Cleaner)

核心功能：
1. 读取清洗规则（从MongoDB或直接传入）
2. 解释执行规则流水线
3. 应用原子操作到DataFrame
4. 生成清洗报告和错误记录

设计理念：
- 数据驱动：所有清洗逻辑由规则定义，代码只负责执行
- 可追溯：记录每一步操作的结果
- 可扩展：新增清洗能力只需添加原子操作，无需修改引擎
"""

import polars as pl
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import json
from datetime import datetime

from cleaners.atomic_ops import execute_operation
import rule_manager


class UniversalCleaner:
    """通用数据清洗引擎"""
    
    def __init__(self, df: pl.DataFrame):
        """
        初始化清洗引擎
        
        Args:
            df: 待清洗的 Polars DataFrame
        """
        self.df_original = df.clone()
        self.df_working = df.clone()
        self.cleaning_log = []
        self.error_records = {}
        self.stats = {
            "total_rows": len(df),
            "columns_processed": 0,
            "operations_applied": 0,
            "total_changes": 0,
            "total_errors": 0
        }
    
    def apply_rules_from_db(self, column_rule_mapping: Dict[str, str]) -> 'UniversalCleaner':
        """
        应用从数据库获取的规则
        
        Args:
            column_rule_mapping: 列名到规则ID的映射，格式: {"column_name": "rule_id"}
            
        Returns:
            self (链式调用)
        """
        for column_name, rule_id in column_rule_mapping.items():
            if column_name not in self.df_working.columns:
                self._log_warning(f"列 '{column_name}' 不存在，跳过")
                continue
            
            # 从数据库获取规则
            rule = rule_manager.get_rule(rule_id)
            if not rule:
                self._log_error(f"无法获取规则 {rule_id}")
                continue
            
            # 应用规则流水线
            self._apply_rule_pipeline(column_name, rule)
            
            # 更新规则使用统计
            rule_manager.increment_rule_usage(rule_id)
        
        return self
    
    def apply_rules_direct(self, column_pipelines: Dict[str, List[Dict[str, Any]]]) -> 'UniversalCleaner':
        """
        直接应用规则流水线（不从数据库读取）
        
        Args:
            column_pipelines: 格式 {"column_name": [{"op": "strip", "params": {}}, ...]}
            
        Returns:
            self (链式调用)
        """
        for column_name, pipeline in column_pipelines.items():
            if column_name not in self.df_working.columns:
                self._log_warning(f"列 '{column_name}' 不存在，跳过")
                continue
            
            # 模拟规则结构
            rule = {
                "name": f"临时规则 - {column_name}",
                "pipeline": pipeline
            }
            
            self._apply_rule_pipeline(column_name, rule)
        
        return self
    
    def _apply_rule_pipeline(self, column_name: str, rule: Dict[str, Any]):
        """
        对指定列应用规则流水线
        
        Args:
            column_name: 列名
            rule: 规则文档
        """
        rule_name = rule.get("name", "未命名规则")
        pipeline = rule.get("pipeline", [])
        
        if not pipeline:
            self._log_warning(f"规则 '{rule_name}' 没有定义操作流水线")
            return
        
        self._log_info(f"开始处理列 '{column_name}' (规则: {rule_name})")
        
        # 获取原始列
        series = self.df_working.get_column(column_name)
        
        # 依次执行流水线中的操作
        for step_idx, step in enumerate(pipeline):
            op_name = step.get("op")
            params = step.get("params", {})
            
            if not op_name:
                self._log_error(f"流水线步骤 {step_idx + 1} 缺少 'op' 字段")
                continue
            
            # 执行原子操作
            series, metadata = execute_operation(op_name, series, params)
            
            # 记录结果
            self._log_operation(column_name, op_name, params, metadata)
            
            # 更新统计
            self.stats["operations_applied"] += 1
            self.stats["total_changes"] += metadata.get("changed_count", 0)
            self.stats["total_errors"] += metadata.get("error_count", 0)
            
            if not metadata.get("success", False):
                self._log_error(f"操作 '{op_name}' 失败: {metadata.get('message', '未知错误')}")
                break
        
        # 更新DataFrame
        self.df_working = self.df_working.with_columns([
            series.alias(f"{column_name}_clean")
        ])
        
        self.stats["columns_processed"] += 1
        self._log_info(f"列 '{column_name}' 处理完成\n")
    
    def extract_errors(self, key_columns: Optional[List[str]] = None) -> Dict[str, pl.DataFrame]:
        """
        提取错误记录
        
        Args:
            key_columns: 关键列列表（如果这些列有null则认为是错误记录）
            
        Returns:
            Dict: {"error_type": DataFrame}
        """
        errors = {}
        
        # 1. 提取所有 *_clean 列中有 null 的记录
        clean_cols = [col for col in self.df_working.columns if col.endswith('_clean')]
        
        for clean_col in clean_cols:
            original_col = clean_col.replace('_clean', '')
            
            # 找出清洗后变成null的记录（但原值不是null）
            if original_col in self.df_working.columns:
                error_mask = (
                    self.df_working.get_column(clean_col).is_null() &
                    self.df_working.get_column(original_col).is_not_null()
                )
                
                error_rows = self.df_working.filter(error_mask)
                
                if len(error_rows) > 0:
                    error_type = f"invalid_{original_col}"
                    errors[error_type] = error_rows.select([original_col, clean_col])
        
        # 2. 如果指定了关键列，提取不完整记录
        if key_columns:
            incomplete_mask = pl.lit(False)
            for col in key_columns:
                clean_col_name = f"{col}_clean"
                if clean_col_name in self.df_working.columns:
                    incomplete_mask = incomplete_mask | self.df_working.get_column(clean_col_name).is_null()
            
            incomplete_rows = self.df_working.filter(incomplete_mask)
            if len(incomplete_rows) > 0:
                errors["incomplete_records"] = incomplete_rows
        
        self.error_records = errors
        return errors
    
    def get_cleaned_df(self, only_clean_columns: bool = False) -> pl.DataFrame:
        """
        获取清洗后的DataFrame
        
        Args:
            only_clean_columns: 是否只返回 *_clean 列（重命名为原列名）
            
        Returns:
            清洗后的DataFrame
        """
        if only_clean_columns:
            # 只保留 *_clean 列，并重命名
            clean_cols = [col for col in self.df_working.columns if col.endswith('_clean')]
            df_result = self.df_working.select(clean_cols)
            
            # 重命名：去掉 _clean 后缀
            rename_map = {col: col.replace('_clean', '') for col in clean_cols}
            df_result = df_result.rename(rename_map)
            
            return df_result
        else:
            return self.df_working
    
    def get_stats(self) -> Dict[str, Any]:
        """获取清洗统计信息"""
        return self.stats
    
    def get_log(self) -> List[Dict[str, Any]]:
        """获取清洗日志"""
        return self.cleaning_log
    
    def generate_report(self) -> str:
        """
        生成清洗报告（文本格式）
        
        Returns:
            格式化的清洗报告
        """
        report = []
        report.append("=" * 80)
        report.append("数据清洗报告")
        report.append("=" * 80)
        report.append("")
        
        # 统计信息
        report.append("📊 清洗统计:")
        report.append(f"   原始行数: {self.stats['total_rows']}")
        report.append(f"   处理列数: {self.stats['columns_processed']}")
        report.append(f"   执行操作: {self.stats['operations_applied']}")
        report.append(f"   数据变更: {self.stats['total_changes']} 处")
        report.append(f"   错误记录: {self.stats['total_errors']} 条")
        report.append("")
        
        # 错误汇总
        if self.error_records:
            report.append("❌ 错误汇总:")
            for error_type, error_df in self.error_records.items():
                report.append(f"   - {error_type}: {len(error_df)} 条")
            report.append("")
        else:
            report.append("✅ 无错误记录")
            report.append("")
        
        # 操作日志摘要
        report.append("📝 操作日志摘要:")
        for log_entry in self.cleaning_log[-10:]:  # 只显示最后10条
            if log_entry["level"] == "INFO":
                report.append(f"   ℹ️ {log_entry['message']}")
            elif log_entry["level"] == "WARNING":
                report.append(f"   ⚠️ {log_entry['message']}")
            elif log_entry["level"] == "ERROR":
                report.append(f"   ❌ {log_entry['message']}")
        
        report.append("")
        report.append("=" * 80)
        
        return "\n".join(report)
    
    def save_results(self, output_dir: str, dataset_name: str = "cleaned_data"):
        """
        保存清洗结果
        
        Args:
            output_dir: 输出目录
            dataset_name: 数据集名称
        """
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True, parents=True)
        
        # 1. 保存完整数据（包含原列和清洗列）
        full_file = output_path / f"{dataset_name}_full.csv"
        self.df_working.write_csv(full_file)
        print(f"✅ 保存完整数据: {full_file}")
        
        # 2. 保存纯净数据（只有清洗后的列）
        clean_df = self.get_cleaned_df(only_clean_columns=True)
        clean_file = output_path / f"{dataset_name}_clean.csv"
        clean_df.write_csv(clean_file)
        print(f"✅ 保存纯净数据: {clean_file}")
        
        # 3. 保存错误记录
        if self.error_records:
            error_dir = output_path / "errors"
            error_dir.mkdir(exist_ok=True)
            
            for error_type, error_df in self.error_records.items():
                error_file = error_dir / f"{error_type}.csv"
                error_df.write_csv(error_file)
                print(f"⚠️ 保存错误记录: {error_file} ({len(error_df)} 条)")
        
        # 4. 保存清洗报告
        report_file = output_path / f"{dataset_name}_report.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(self.generate_report())
            f.write("\n\n详细日志:\n")
            f.write("=" * 80 + "\n")
            for log_entry in self.cleaning_log:
                f.write(f"[{log_entry['timestamp']}] [{log_entry['level']}] {log_entry['message']}\n")
        print(f"📄 保存清洗报告: {report_file}")
    
    # ========================================================================
    # 内部日志方法
    # ========================================================================
    
    def _log_info(self, message: str):
        """记录信息日志"""
        self.cleaning_log.append({
            "level": "INFO",
            "message": message,
            "timestamp": datetime.now().isoformat()
        })
    
    def _log_warning(self, message: str):
        """记录警告日志"""
        self.cleaning_log.append({
            "level": "WARNING",
            "message": message,
            "timestamp": datetime.now().isoformat()
        })
    
    def _log_error(self, message: str):
        """记录错误日志"""
        self.cleaning_log.append({
            "level": "ERROR",
            "message": message,
            "timestamp": datetime.now().isoformat()
        })
    
    def _log_operation(self, column: str, op_name: str, params: Dict, metadata: Dict):
        """记录操作执行"""
        message = f"[{column}] {op_name}({params}) -> {metadata.get('message', '无信息')}"
        self.cleaning_log.append({
            "level": "OPERATION",
            "message": message,
            "timestamp": datetime.now().isoformat(),
            "column": column,
            "operation": op_name,
            "params": params,
            "metadata": metadata
        })


# ============================================================================
# 便捷函数
# ============================================================================

def clean_csv_with_rules(
    csv_path: str,
    column_rule_mapping: Dict[str, str],
    output_dir: str = "data_cleaned",
    key_columns: Optional[List[str]] = None
) -> Tuple[pl.DataFrame, Dict[str, Any]]:
    """
    使用规则清洗CSV文件的便捷函数
    
    Args:
        csv_path: CSV文件路径
        column_rule_mapping: 列名到规则ID的映射
        output_dir: 输出目录
        key_columns: 关键列（用于提取不完整记录）
        
    Returns:
        (cleaned_df, stats)
    """
    # 读取数据
    df = pl.read_csv(csv_path)
    
    # 创建清洗器
    cleaner = UniversalCleaner(df)
    
    # 应用规则
    cleaner.apply_rules_from_db(column_rule_mapping)
    
    # 提取错误
    cleaner.extract_errors(key_columns=key_columns)
    
    # 保存结果
    dataset_name = Path(csv_path).stem
    cleaner.save_results(output_dir, dataset_name)
    
    # 打印报告
    print(cleaner.generate_report())
    
    return cleaner.get_cleaned_df(only_clean_columns=True), cleaner.get_stats()

