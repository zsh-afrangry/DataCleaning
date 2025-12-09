"""
数据清洗脚本 - person_info_government 表

设计理念：
1. 原列保留 + 新增清洗列（便于对比和追溯）
2. 关键字段（qh, idcard, company_nature）不允许null，缺失则进error表
3. 次要字段（company_name, name, update_time）允许null
4. 所有输出使用UTF-8编码
5. 清洗过程完全透明，所有被拒绝的数据都有记录
"""

import polars as pl
import sys
import re
from pathlib import Path
from datetime import datetime


# ============================================================================
# 配置区：业务规则
# ============================================================================

class CleanConfig:
    """清洗配置类 - 集中管理所有清洗规则的参数"""
    
    # 时间范围
    TIME_MIN_YEAR = 1900
    TIME_MAX_YEAR = 2099
    
    # 区号范围
    QH_MIN = 420000
    QH_MAX = 429999
    QH_LENGTH_MIN = 6
    QH_LENGTH_MAX = 6
    
    # 身份证号规则
    IDCARD_LENGTH = 18
    IDCARD_PATTERN = r'^\d{17}[\dXx]$'
    
    # 企业性质映射（标准化枚举值）
    COMPANY_NATURE_MAPPING = {
        "事业单位": ["事业单位", "事业", "事业性单位"],
        "机关单位": ["机关单位", "机关", "政府机关"],
        "企业": ["企业", "企业单位"],
    }
    
    # 假缺失值（这些值会被转为null）
    FAKE_NULL_VALUES = ["", "NULL", "null", "N/A", "-", "未知", "none", "None"]


# ============================================================================
# 第一步：数据加载
# ============================================================================

def load_raw_df(file_path: str) -> pl.DataFrame:
    """
    加载原始CSV文件
    
    功能：
    - 尝试UTF-8编码读取
    - 如果失败，尝试GB18030编码
    - 返回原始DataFrame，不做任何修改
    
    Args:
        file_path: CSV文件路径
        
    Returns:
        原始DataFrame
    """
    print(f"\n[Step 1] 加载数据文件: {file_path}")
    print("-" * 80)
    
    # 尝试UTF-8
    try:
        df = pl.read_csv(file_path)
        print(f"[OK] 使用 UTF-8 编码读取成功")
    except pl.exceptions.ComputeError:
        print(f"[WARN] UTF-8 读取失败，尝试 GB18030...")
        try:
            df = pl.read_csv(file_path, encoding='gb18030')
            print(f"[OK] 使用 GB18030 编码读取成功")
        except Exception as e:
            print(f"[ERROR] 读取失败: {e}")
            sys.exit(1)
    
    print(f"原始数据: {df.height} 行 × {df.width} 列")
    return df


# ============================================================================
# 第二步：字段级清洗函数
# ============================================================================

def clean_qh(df: pl.DataFrame) -> pl.DataFrame:
    """
    清洗 qh（区号）字段
    
    规则：
    1. 强制转为字符串
    2. 去除前后空格、全角空格
    3. 假缺失值转为null
    4. 检查是否在合法范围内（420000-429999）
    5. 检查是否为纯数字
    
    Args:
        df: 输入DataFrame
        
    Returns:
        添加了 qh_clean 和 qh_is_valid 列的DataFrame
    """
    print(f"\n[清洗 qh] 区号字段...")
    
    # 1. 强制转为字符串并去空格
    qh_str = df.get_column('qh').cast(pl.Utf8).str.strip_chars()
    
    # 2. 处理假缺失值
    qh_clean = qh_str.map_elements(
        lambda x: None if x in CleanConfig.FAKE_NULL_VALUES else x,
        return_dtype=pl.Utf8
    )
    
    # 3. 验证合法性
    def validate_qh(qh_val):
        """验证区号是否合法"""
        if qh_val is None or qh_val == "":
            return False
        
        # 检查是否为纯数字
        if not qh_val.isdigit():
            return False
        
        # 检查长度
        if len(qh_val) < CleanConfig.QH_LENGTH_MIN or len(qh_val) > CleanConfig.QH_LENGTH_MAX:
            return False
        
        # 检查范围
        qh_int = int(qh_val)
        if qh_int < CleanConfig.QH_MIN or qh_int > CleanConfig.QH_MAX:
            return False
        
        return True
    
    qh_is_valid = qh_clean.map_elements(validate_qh, return_dtype=pl.Boolean)
    
    # 4. 无效的区号设为null
    qh_final = pl.when(qh_is_valid).then(qh_clean).otherwise(None)
    
    # 统计
    valid_count = qh_is_valid.sum()
    invalid_count = df.height - valid_count
    print(f"  有效: {valid_count}, 无效: {invalid_count}")
    
    return df.with_columns([
        qh_final.alias('qh_clean'),
        qh_is_valid.alias('qh_is_valid')
    ])


def clean_company_name(df: pl.DataFrame) -> pl.DataFrame:
    """
    清洗 company_name（企业名称）字段
    
    规则：
    1. 强制转为字符串
    2. 去除前后空格、全角空格
    3. 去除内部多余空格（压缩为单个空格）
    4. 去除不可见字符（换行符、制表符等）
    5. 空字符串转为null
    
    注意：此字段允许null（次要字段）
    
    Args:
        df: 输入DataFrame
        
    Returns:
        添加了 company_name_clean 列的DataFrame
    """
    print(f"\n[清洗 company_name] 企业名称字段...")
    
    # 1. 强制转为字符串
    name_str = df.get_column('company_name').cast(pl.Utf8)
    
    # 2. 去除前后空格
    name_str = name_str.str.strip_chars()
    
    # 3. 去除不可见字符（换行、制表符等）
    name_str = name_str.str.replace_all(r'[\n\r\t]', ' ')
    
    # 4. 压缩多个空格为一个
    name_str = name_str.str.replace_all(r'\s+', ' ')
    
    # 5. 再次去除可能产生的前后空格
    name_str = name_str.str.strip_chars()
    
    # 6. 空字符串转为null
    name_clean = name_str.map_elements(
        lambda x: None if x == "" or x in CleanConfig.FAKE_NULL_VALUES else x,
        return_dtype=pl.Utf8
    )
    
    # 统计
    null_count = name_clean.is_null().sum()
    print(f"  清洗后null数量: {null_count}")
    
    return df.with_columns([
        name_clean.alias('company_name_clean')
    ])


def clean_name(df: pl.DataFrame) -> pl.DataFrame:
    """
    清洗 name（法人姓名）字段
    
    规则：
    1. 强制转为字符串
    2. 去除前后空格
    3. 压缩内部多个空格为一个
    4. 空字符串转为null
    
    注意：此字段允许null（次要字段）
    
    Args:
        df: 输入DataFrame
        
    Returns:
        添加了 name_clean 列的DataFrame
    """
    print(f"\n[清洗 name] 法人姓名字段...")
    
    # 1. 强制转为字符串并去空格
    name_str = df.get_column('name').cast(pl.Utf8).str.strip_chars()
    
    # 2. 压缩多个空格
    name_str = name_str.str.replace_all(r'\s+', ' ')
    
    # 3. 空字符串转为null
    name_clean = name_str.map_elements(
        lambda x: None if x == "" or x in CleanConfig.FAKE_NULL_VALUES else x,
        return_dtype=pl.Utf8
    )
    
    # 统计
    null_count = name_clean.is_null().sum()
    print(f"  清洗后null数量: {null_count}")
    
    return df.with_columns([
        name_clean.alias('name_clean')
    ])


def clean_idcard(df: pl.DataFrame) -> pl.DataFrame:
    """
    清洗 idcard（身份证号）字段
    
    规则：
    1. 强制转为字符串
    2. 去除所有空格
    3. 最后一位X统一转大写
    4. 检查长度必须=18
    5. 检查格式：前17位数字 + 最后一位数字或X
    
    注意：此字段为关键字段，不允许null
    
    Args:
        df: 输入DataFrame
        
    Returns:
        添加了 idcard_clean 和 idcard_is_valid 列的DataFrame
    """
    print(f"\n[清洗 idcard] 身份证号字段...")
    
    # 1. 强制转为字符串
    idcard_str = df.get_column('idcard').cast(pl.Utf8)
    
    # 2. 去除所有空格（包括内部空格）
    idcard_str = idcard_str.str.replace_all(r'\s', '')
    
    # 3. 最后一位小写x转大写X
    idcard_str = idcard_str.str.replace(r'x$', 'X')
    
    # 4. 验证合法性
    def validate_idcard(idcard_val):
        """验证身份证号是否合法"""
        if idcard_val is None or idcard_val == "":
            return False
        
        # 检查长度
        if len(idcard_val) != CleanConfig.IDCARD_LENGTH:
            return False
        
        # 检查格式：前17位数字 + 最后一位数字或X
        if not re.match(CleanConfig.IDCARD_PATTERN, idcard_val):
            return False
        
        return True
    
    idcard_is_valid = idcard_str.map_elements(validate_idcard, return_dtype=pl.Boolean)
    
    # 5. 无效的身份证号设为null
    idcard_final = pl.when(idcard_is_valid).then(idcard_str).otherwise(None)
    
    # 统计
    valid_count = idcard_is_valid.sum()
    invalid_count = df.height - valid_count
    print(f"  有效: {valid_count}, 无效: {invalid_count}")
    
    return df.with_columns([
        idcard_final.alias('idcard_clean'),
        idcard_is_valid.alias('idcard_is_valid')
    ])


def clean_update_time(df: pl.DataFrame) -> pl.DataFrame:
    """
    清洗 update_time（登记时间）字段
    
    规则：
    1. 强制转为字符串后解析为Datetime
    2. 检查时间范围（1900-2099）
    3. 检查是否为哨兵值（0000-00-00等）
    
    注意：此字段允许null（次要字段）
    
    Args:
        df: 输入DataFrame
        
    Returns:
        添加了 update_time_clean 列的DataFrame
    """
    print(f"\n[清洗 update_time] 登记时间字段...")
    
    # 1. 强制转为字符串
    time_str = df.get_column('update_time').cast(pl.Utf8)
    
    # 2. 尝试解析为Datetime
    time_parsed = time_str.str.strptime(pl.Datetime, strict=False)
    
    # 3. 验证时间范围
    def validate_time(time_val):
        """验证时间是否在合法范围内"""
        if time_val is None:
            return False
        
        year = time_val.year
        if year < CleanConfig.TIME_MIN_YEAR or year > CleanConfig.TIME_MAX_YEAR:
            return False
        
        return True
    
    time_is_valid = time_parsed.map_elements(validate_time, return_dtype=pl.Boolean)
    
    # 4. 无效的时间设为null
    time_final = pl.when(time_is_valid).then(time_parsed).otherwise(None)
    
    # 统计
    valid_count = time_is_valid.sum()
    invalid_count = df.height - valid_count
    print(f"  有效: {valid_count}, 无效/解析失败: {invalid_count}")
    
    return df.with_columns([
        time_final.alias('update_time_clean')
    ])


def clean_company_nature(df: pl.DataFrame) -> pl.DataFrame:
    """
    清洗 company_nature（企业性质）字段
    
    规则：
    1. 强制转为字符串
    2. 去除前后空格
    3. 根据映射字典标准化枚举值
    4. 未映射的值设为null
    
    注意：此字段为关键字段，不允许null
    
    Args:
        df: 输入DataFrame
        
    Returns:
        添加了 company_nature_clean 和 company_nature_is_valid 列的DataFrame
    """
    print(f"\n[清洗 company_nature] 企业性质字段...")
    
    # 1. 强制转为字符串并去空格
    nature_str = df.get_column('company_nature').cast(pl.Utf8).str.strip_chars()
    
    # 2. 构建反向映射字典（从变体到标准值）
    reverse_mapping = {}
    for standard, variants in CleanConfig.COMPANY_NATURE_MAPPING.items():
        for variant in variants:
            reverse_mapping[variant.lower()] = standard
    
    # 3. 映射标准化
    def map_nature(nature_val):
        """将企业性质映射为标准值"""
        if nature_val is None or nature_val == "":
            return None
        
        # 转小写后查找映射
        nature_lower = nature_val.lower()
        return reverse_mapping.get(nature_lower, None)
    
    nature_clean = nature_str.map_elements(map_nature, return_dtype=pl.Utf8)
    
    # 4. 标记是否有效（非null即有效）
    nature_is_valid = nature_clean.is_not_null()
    
    # 统计
    valid_count = nature_is_valid.sum()
    invalid_count = df.height - valid_count
    print(f"  有效: {valid_count}, 无效/未映射: {invalid_count}")
    
    # 统计各类型分布
    if valid_count > 0:
        value_counts = nature_clean.value_counts()
        print(f"  标准值分布:")
        for row in value_counts.iter_rows():
            value, count = row
            if value is not None:
                print(f"    {value}: {count}")
    
    return df.with_columns([
        nature_clean.alias('company_nature_clean'),
        nature_is_valid.alias('company_nature_is_valid')
    ])


# ============================================================================
# 第三步：表级清洗
# ============================================================================

def clean_person_info(df: pl.DataFrame) -> pl.DataFrame:
    """
    主清洗函数：对整张表进行完整清洗
    
    流程：
    1. 逐字段调用清洗函数
    2. 完全重复行去重
    3. 标记关键字段是否完整
    
    Args:
        df: 原始DataFrame
        
    Returns:
        清洗后的DataFrame（包含原列和清洗列）
    """
    print(f"\n" + "=" * 80)
    print(f"[Step 2] 开始字段级清洗")
    print("=" * 80)
    
    # 逐字段清洗
    df = clean_qh(df)
    df = clean_company_name(df)
    df = clean_name(df)
    df = clean_idcard(df)
    df = clean_update_time(df)
    df = clean_company_nature(df)
    
    print(f"\n" + "=" * 80)
    print(f"[Step 3] 表级清洗")
    print("=" * 80)
    
    # 1. 标记关键字段是否完整
    # 关键字段：qh, idcard, company_nature
    record_is_complete = (
        df.get_column('qh_is_valid') & 
        df.get_column('idcard_is_valid') & 
        df.get_column('company_nature_is_valid')
    )
    
    df = df.with_columns([
        record_is_complete.alias('record_is_complete')
    ])
    
    complete_count = record_is_complete.sum()
    incomplete_count = df.height - complete_count
    print(f"\n[关键字段完整性检查]")
    print(f"  完整记录: {complete_count}")
    print(f"  不完整记录: {incomplete_count}")
    
    # 2. 完全重复行检查（在清洗后的列上）
    print(f"\n[重复记录检查]")
    original_count = df.height
    
    # 注意：这里不实际去重，只统计
    # 去重应该在导出clean表时进行
    clean_cols = [col for col in df.columns if col.endswith('_clean')]
    if clean_cols:
        unique_count = df.select(clean_cols).n_unique()
        duplicate_count = original_count - unique_count
        print(f"  原始记录: {original_count}")
        print(f"  唯一记录: {unique_count}")
        print(f"  重复记录: {duplicate_count}")
    
    return df


# ============================================================================
# 第四步：提取错误报告
# ============================================================================

def extract_error_reports(df: pl.DataFrame) -> dict:
    """
    提取各类错误记录
    
    Returns:
        dict: 包含各类错误DataFrame的字典
    """
    print(f"\n" + "=" * 80)
    print(f"[Step 4] 提取错误报告")
    print("=" * 80)
    
    errors = {}
    
    # 1. 无效区号记录
    invalid_qh = df.filter(~df.get_column('qh_is_valid'))
    if len(invalid_qh) > 0:
        errors['invalid_qh'] = invalid_qh.select(['qh', 'qh_clean', 'company_name', 'name'])
        print(f"[ERROR] invalid_qh: {len(invalid_qh)} 条")
    
    # 2. 无效身份证号记录
    invalid_idcard = df.filter(~df.get_column('idcard_is_valid'))
    if len(invalid_idcard) > 0:
        errors['invalid_idcard'] = invalid_idcard.select(['idcard', 'name', 'company_name'])
        print(f"[ERROR] invalid_idcard: {len(invalid_idcard)} 条")
    
    # 3. 无效企业性质记录
    invalid_nature = df.filter(~df.get_column('company_nature_is_valid'))
    if len(invalid_nature) > 0:
        errors['invalid_company_nature'] = invalid_nature.select(['company_nature', 'company_name', 'name'])
        print(f"[ERROR] invalid_company_nature: {len(invalid_nature)} 条")
    
    # 4. 时间解析失败记录
    invalid_time = df.filter(df.get_column('update_time_clean').is_null())
    if len(invalid_time) > 0:
        errors['invalid_update_time'] = invalid_time.select(['update_time', 'company_name', 'name'])
        print(f"[ERROR] invalid_update_time: {len(invalid_time)} 条")
    
    # 5. 关键字段不完整记录
    incomplete_records = df.filter(~df.get_column('record_is_complete'))
    if len(incomplete_records) > 0:
        errors['incomplete_records'] = incomplete_records
        print(f"[ERROR] incomplete_records: {len(incomplete_records)} 条")
    
    # 6. 完全重复记录（基于清洗后的列）
    clean_cols = [col for col in df.columns if col.endswith('_clean')]
    if clean_cols:
        duplicated = df.filter(df.select(clean_cols).is_duplicated())
        if len(duplicated) > 0:
            errors['duplicated_records'] = duplicated
            print(f"[ERROR] duplicated_records: {len(duplicated)} 条")
    
    if not errors:
        print("[OK] 未发现错误记录")
    
    return errors


# ============================================================================
# 第五步：保存输出
# ============================================================================

def save_outputs(df: pl.DataFrame, errors: dict, output_dir: str = "data_cleaned"):
    """
    保存清洗结果和错误报告
    
    Args:
        df: 清洗后的完整DataFrame
        errors: 错误记录字典
        output_dir: 输出目录
    """
    print(f"\n" + "=" * 80)
    print(f"[Step 5] 保存输出文件")
    print("=" * 80)
    
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)
    
    # 1. 保存完整清洗数据（包含原列和清洗列）
    full_output = output_path / "person_info_government_full_cleaned.csv"
    df.write_csv(full_output, encoding='utf-8')
    print(f"[SAVE] 完整清洗数据: {full_output}")
    print(f"       包含原列和清洗列，共 {df.height} 行")
    
    # 2. 保存干净数据（仅关键字段完整的记录，仅清洗后的列）
    clean_df = df.filter(df.get_column('record_is_complete'))
    clean_cols = ['qh_clean', 'company_name_clean', 'name_clean', 
                  'idcard_clean', 'update_time_clean', 'company_nature_clean']
    
    # 去重
    clean_df_unique = clean_df.select(clean_cols).unique()
    
    clean_output = output_path / "person_info_government_clean.csv"
    clean_df_unique.write_csv(clean_output, encoding='utf-8')
    print(f"[SAVE] 干净数据: {clean_output}")
    print(f"       仅完整记录，已去重，共 {len(clean_df_unique)} 行")
    
    # 3. 保存错误报告
    if errors:
        error_dir = output_path / "errors"
        error_dir.mkdir(exist_ok=True)
        
        for error_type, error_df in errors.items():
            error_file = error_dir / f"{error_type}.csv"
            error_df.write_csv(error_file, encoding='utf-8')
            print(f"[SAVE] 错误报告: {error_file} ({len(error_df)} 条)")
    
    # 4. 生成清洗摘要报告
    summary_file = output_path / "cleaning_summary.txt"
    with open(summary_file, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write("数据清洗摘要报告\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"清洗时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"原始数据: {df.height} 行\n")
        f.write(f"完整记录: {len(clean_df)} 行\n")
        f.write(f"去重后: {len(clean_df_unique)} 行\n\n")
        
        f.write("字段清洗统计:\n")
        f.write(f"  qh 有效: {df.get_column('qh_is_valid').sum()}\n")
        f.write(f"  idcard 有效: {df.get_column('idcard_is_valid').sum()}\n")
        f.write(f"  company_nature 有效: {df.get_column('company_nature_is_valid').sum()}\n\n")
        
        if errors:
            f.write("错误记录统计:\n")
            for error_type, error_df in errors.items():
                f.write(f"  {error_type}: {len(error_df)} 条\n")
        else:
            f.write("未发现错误记录\n")
    
    print(f"[SAVE] 清洗摘要: {summary_file}")


# ============================================================================
# 主函数
# ============================================================================

def main():
    """主流程"""
    print("=" * 80)
    print("数据清洗脚本 - person_info_government 表")
    print("=" * 80)
    
    # 配置
    input_file = "data/person_info_government.csv"
    output_dir = "data_cleaned"
    
    # Step 1: 加载数据
    df_raw = load_raw_df(input_file)
    
    # Step 2-3: 清洗数据
    df_cleaned = clean_person_info(df_raw)
    
    # Step 4: 提取错误报告
    errors = extract_error_reports(df_cleaned)
    
    # Step 5: 保存输出
    save_outputs(df_cleaned, errors, output_dir)
    
    # TODO: 错误处理策略
    # - 如果清洗过程中出现预期外错误，需要决定：
    #   1. 是否回滚？
    #   2. 是否继续处理剩余数据？
    #   3. 如何记录错误日志？
    
    print(f"\n" + "=" * 80)
    print("[OK] 数据清洗完成！")
    print("=" * 80)
    print(f"\n输出文件位置: {output_dir}/")
    print(f"  - person_info_government_clean.csv (干净数据)")
    print(f"  - person_info_government_full_cleaned.csv (完整数据)")
    print(f"  - cleaning_summary.txt (清洗摘要)")
    print(f"  - errors/ (错误报告目录)")


if __name__ == "__main__":
    main()

