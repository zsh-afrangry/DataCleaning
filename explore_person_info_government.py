"""
数据探查脚本 - person_info_government 表

本脚本严格遵循"只探查、不清洗"的原则。
参照：20251206report.md 中的完整 explore 流程规范。

作者注：所有步骤编号直接对应 20251206report.md 中的章节。
"""

import polars as pl
import sys
from datetime import datetime
from pathlib import Path


def explore_person_info_government(file_path: str):
    """
    对 person_info_government.csv 进行完整的数据探查（EDA）
    
    表结构：
        - qh: 区号（字符串）
        - company_name: 企业名称（字符串）
        - name: 企业法人名称（字符串）
        - idcard: 法人身份证号（字符串）
        - update_time: 登记时间戳（日期时间）
        - company_nature: 企业性质（枚举）

    Args:
        file_path: CSV 文件路径
    """
    print("=" * 80)
    print(f"数据探查 (EDA) - {file_path}")
    print("=" * 80)
    print()
    
    # ========================================================================
    # Step 0. 文件加载（含编码探测）——但不改类型
    # 参照：20251206report.md - Step 0
    # 目标：把 CSV 读进来，保证"不报错、不乱码"，但不在这个阶段改变字段含义
    # ========================================================================
    print("【Step 0】文件加载与编码探测")
    print("-" * 80)
    
    encoding_used = "UTF-8"
    try:
        df = pl.read_csv(file_path)
        print(f"[OK] 使用 {encoding_used} 编码成功读取文件")
    except pl.exceptions.ComputeError:
        print(f"[ERROR] 使用 {encoding_used} 编码读取失败")
        encoding_used = "GB18030"
        print(f"[RETRY] 尝试使用 {encoding_used} 编码重新读取...")
        try:
            df = pl.read_csv(file_path, encoding='gb18030')
            print(f"[OK] 使用 {encoding_used} 编码成功读取文件")
        except Exception as e:
            print(f"[ERROR] 使用 {encoding_used} 编码也失败: {e}")
            print("请检查文件编码或文件完整性。脚本退出。")
            sys.exit(1)
    
    print(f"当前使用编码: {encoding_used}")
    print(f"注意: 保留 Polars 推断出的原始类型，不在 explore 阶段修改")
    print()
    
    # ========================================================================
    # Step 1. 整体概览
    # 参照：20251206report.md - Step 1
    # 目标：让你 30 秒内知道"这表大概什么规模、什么样子"
    # ========================================================================
    print("【Step 1】整体概览")
    print("-" * 80)
    
    # 1.1 打印前几行
    print("> 数据预览（前 5 行）:")
    print(df.head(5))
    print()
    
    # 1.2 打印行数和列数
    rows, cols = df.shape
    print(f"> 数据维度: {rows} 行 × {cols} 列")
    print()
    
    # 1.3 打印列名和推断出的类型
    print("> 列名与数据类型:")
    df.glimpse()
    print()
    
    # ========================================================================
    # Step 2. 缺失值分析（missingness）
    # 参照：20251206report.md - Step 2
    # 目标：找出"缺很多"的列，和整体缺失情况
    # ========================================================================
    print("【Step 2】缺失值分析")
    print("-" * 80)
    
    null_counts = df.null_count()
    total_nulls = null_counts.select(pl.sum_horizontal(pl.all())).item()
    
    if total_nulls == 0:
        print("[OK] 当前这份数据无缺失值")
    else:
        print(f"[!] 发现缺失值，总计: {total_nulls}")
        print("\n> 各列缺失情况:")
        # 只显示有缺失的列
        for col in df.columns:
            null_count = null_counts[col][0]
            if null_count > 0:
                null_pct = null_count / rows * 100
                print(f"   {col}: {null_count} ({null_pct:.2f}%)")
    
    # 特别关注关键字段
    key_fields = ['idcard', 'update_time', 'company_nature']
    print("\n> 关键字段缺失检查:")
    for field in key_fields:
        if field in df.columns:
            null_count = null_counts[field][0] if field in null_counts.columns else 0
            null_pct = null_count / rows * 100
            status = "[OK]" if null_count == 0 else "[!]"
            print(f"   {status} {field}: {null_count} ({null_pct:.2f}%)")
    print()
    
    # ========================================================================
    # Step 3. 重复记录分析（整行重复）
    # 参照：20251206report.md - Step 3
    # 目标：看看这表是不是有"完全相同的行"
    # ========================================================================
    print("【Step 3】重复记录分析")
    print("-" * 80)
    
    total_rows = df.height
    unique_rows = df.n_unique()
    duplicate_count = total_rows - unique_rows
    
    if duplicate_count > 0:
        duplicate_pct = duplicate_count / total_rows * 100
        print(f"[!] 发现完全重复的记录:")
        print(f"   重复条数: {duplicate_count}")
        print(f"   占比: {duplicate_pct:.2f}%")
        
        # 抽几条重复记录示例
        duplicated_df = df.filter(df.is_duplicated())
        if len(duplicated_df) > 0:
            print("\n> 重复记录示例（前 3 条）:")
            print(duplicated_df.head(3))
    else:
        print("[OK] 没有发现完全重复的记录")
    print()
    
    # ========================================================================
    # Step 4. 针对每一列的专项探查（按字段类型/含义来）
    # 参照：20251206report.md - Step 4
    # 目标：对每个关键字段做"专项体检"
    # ========================================================================
    print("【Step 4】针对每一列的专项探查")
    print("=" * 80)
    
    # ------------------------------------------------------------------------
    # Step 4.1 qh（区号）
    # 参照：20251206report.md - Step 4.1
    # ------------------------------------------------------------------------
    print("\n【Step 4.1】qh（区号）字段探查")
    print("-" * 80)
    
    if 'qh' in df.columns:
        qh_col = df.get_column('qh').cast(pl.Utf8)  # 临时转为字符串用于分析
        
        # 统计唯一值数量
        distinct_count = qh_col.n_unique()
        print(f"> 区号种类数: {distinct_count}")
        
        # 统计长度分布
        lengths = qh_col.str.len_chars()
        length_dist = lengths.value_counts().sort("count", descending=True)
        print(f"\n> 区号长度分布:")
        for row in length_dist.iter_rows():
            length, count = row
            pct = count / rows * 100
            print(f"   长度 {length}: {count} ({pct:.2f}%)")
        
        # 最常见的区号
        print(f"\n> 最常见的前 10 个区号:")
        top_qh = qh_col.value_counts().sort("count", descending=True).head(10)
        for row in top_qh.iter_rows():
            qh_val, count = row
            pct = count / rows * 100
            print(f"   {qh_val}: {count} ({pct:.2f}%)")
        
        # 检查是否含有非数字字符
        is_numeric = qh_col.str.contains(r"^\d+$")
        non_numeric_count = (~is_numeric).sum()
        if non_numeric_count > 0:
            non_numeric_pct = non_numeric_count / rows * 100
            print(f"\n[!] 含有非数字字符的区号: {non_numeric_count} ({non_numeric_pct:.2f}%)")
            # 显示样本
            non_numeric_samples = df.filter(~is_numeric).select(['qh']).head(5)
            print("   样本:")
            print(non_numeric_samples)
        else:
            print(f"\n[OK] 所有区号都是纯数字")
    else:
        print("[!] 表中不存在 'qh' 列")
    print()
    
    # ------------------------------------------------------------------------
    # Step 4.2 company_name（企业名称）
    # 参照：20251206report.md - Step 4.2
    # ------------------------------------------------------------------------
    print("【Step 4.2】company_name（企业名称）字段探查")
    print("-" * 80)
    
    if 'company_name' in df.columns:
        company_col = df.get_column('company_name').cast(pl.Utf8)
        
        # 统计空字符串
        empty_str = (company_col == "") | (company_col.str.strip_chars() == "")
        empty_count = empty_str.sum()
        if empty_count > 0:
            empty_pct = empty_count / rows * 100
            print(f"[!] 空字符串/全空格: {empty_count} ({empty_pct:.2f}%)")
        else:
            print(f"[OK] 无空字符串")
        
        # 长度统计
        lengths = company_col.str.len_chars()
        print(f"\n> 企业名称长度统计:")
        print(f"   最短: {lengths.min()} 字符")
        print(f"   最长: {lengths.max()} 字符")
        print(f"   平均: {lengths.mean():.1f} 字符")
        
        # 最常见的企业名称（可能是模板错误）
        print(f"\n> 出现频次最高的前 10 个企业名称:")
        top_companies = company_col.value_counts().sort("count", descending=True).head(10)
        for row in top_companies.iter_rows():
            name, count = row
            pct = count / rows * 100
            # 截断过长的名称
            display_name = name[:30] + "..." if len(name) > 30 else name
            print(f"   {display_name}: {count} ({pct:.2f}%)")
            if count > 50:  # 如果某个企业名出现超过50次，可能有问题
                print(f"      [!] 该企业名出现次数较多，可能需要关注")
    else:
        print("[!] 表中不存在 'company_name' 列")
    print()
    
    # ------------------------------------------------------------------------
    # Step 4.3 name（法人姓名）
    # 参照：20251206report.md - Step 4.3
    # ------------------------------------------------------------------------
    print("【Step 4.3】name（法人姓名）字段探查")
    print("-" * 80)
    
    if 'name' in df.columns:
        name_col = df.get_column('name').cast(pl.Utf8)
        
        # 缺失率
        null_count = name_col.is_null().sum()
        null_pct = null_count / rows * 100
        print(f"> 缺失值: {null_count} ({null_pct:.2f}%)")
        
        # 长度统计
        lengths = name_col.str.len_chars()
        print(f"\n> 姓名长度统计:")
        print(f"   最短: {lengths.min()} 字符")
        print(f"   最长: {lengths.max()} 字符")
        print(f"   平均: {lengths.mean():.1f} 字符")
        
        # 异常长度的姓名
        unusual_length = (lengths > 10) | (lengths < 2)
        unusual_count = unusual_length.sum()
        if unusual_count > 0:
            unusual_pct = unusual_count / rows * 100
            print(f"\n[!] 长度异常（<2 或 >10）的姓名: {unusual_count} ({unusual_pct:.2f}%)")
            unusual_samples = df.filter(unusual_length).select(['name', 'idcard']).head(5)
            print("   样本:")
            print(unusual_samples)
        
        # 重复姓名统计（仅作参考，重名是正常的）
        unique_names = name_col.n_unique()
        print(f"\n> 唯一姓名数量: {unique_names}")
        print(f"   注: 重名是允许的，此项仅供参考")
    else:
        print("[!] 表中不存在 'name' 列")
    print()
    
    # ------------------------------------------------------------------------
    # Step 4.4 idcard（身份证号）
    # 参照：20251206report.md - Step 4.4
    # ------------------------------------------------------------------------
    print("【Step 4.4】idcard（身份证号）字段探查")
    print("-" * 80)
    
    if 'idcard' in df.columns:
        idcard_col = df.get_column('idcard').cast(pl.Utf8)
        
        print(f"> 总记录数: {rows}")
        
        # 长度分析
        lengths = idcard_col.str.len_chars()
        valid_length = lengths == 18
        valid_count = valid_length.sum()
        invalid_count = rows - valid_count
        
        print(f"\n> 身份证号长度分析:")
        print(f"   [OK] 长度 = 18: {valid_count} ({valid_count/rows*100:.2f}%)")
        print(f"   [X] 长度 ≠ 18: {invalid_count} ({invalid_count/rows*100:.2f}%)")
        
        # 显示长度错误的样本
        if invalid_count > 0:
            print(f"\n   长度错误样本（前 5 条）:")
            invalid_samples = df.filter(~valid_length).select(['name', 'idcard']).head(5)
            for row in invalid_samples.iter_rows(named=True):
                idcard_val = row['idcard']
                print(f"      姓名: {row['name']}, 身份证: {idcard_val} (长度: {len(idcard_val)})")
        
        # 格式合法性检查（前17位是数字，第18位是数字或X/x）
        format_valid = idcard_col.str.contains(r"^\d{17}[\dXx]$")
        format_valid_count = format_valid.sum()
        format_invalid_count = rows - format_valid_count
        
        print(f"\n> 身份证号格式合法性:")
        print(f"   [OK] 格式合法: {format_valid_count} ({format_valid_count/rows*100:.2f}%)")
        print(f"   [X] 格式不合法: {format_invalid_count} ({format_invalid_count/rows*100:.2f}%)")
        
        # 重复身份证号分析
        unique_idcard = idcard_col.n_unique()
        duplicate_idcard = rows - unique_idcard
        
        print(f"\n> 身份证号重复情况:")
        print(f"   唯一身份证数量: {unique_idcard}")
        print(f"   重复记录数: {duplicate_idcard}")
        
        if duplicate_idcard > 0:
            duplicate_pct = duplicate_idcard / rows * 100
            print(f"   [!] 重复率: {duplicate_pct:.2f}%")
            # 找出重复的身份证号
            dup_idcards = idcard_col.value_counts().filter(pl.col("count") > 1).sort("count", descending=True)
            print(f"\n   重复次数最多的前 5 个身份证号:")
            for row in dup_idcards.head(5).iter_rows():
                idcard_val, count = row
                print(f"      {idcard_val}: 出现 {count} 次")
        else:
            print(f"   [OK] 所有身份证号都是唯一的")
    else:
        print("[!] 表中不存在 'idcard' 列")
    print()
    
    # ------------------------------------------------------------------------
    # Step 4.5 update_time（登记时间戳）
    # 参照：20251206report.md - Step 4.5
    # 注意：临时解析成 Datetime 用来统计，但不覆盖原列
    # ------------------------------------------------------------------------
    print("【Step 4.5】update_time（登记时间戳）字段探查")
    print("-" * 80)
    
    if 'update_time' in df.columns:
        time_col = df.get_column('update_time').cast(pl.Utf8)
        
        # 临时解析成 Datetime（不覆盖原列）
        try:
            time_parsed = time_col.str.strptime(pl.Datetime, strict=False)
            parse_success = ~time_parsed.is_null()
            success_count = parse_success.sum()
            fail_count = rows - success_count
            
            print(f"> 时间解析结果:")
            print(f"   [OK] 解析成功: {success_count} ({success_count/rows*100:.2f}%)")
            print(f"   [X] 解析失败: {fail_count} ({fail_count/rows*100:.2f}%)")
            
            # 显示解析失败的样本
            if fail_count > 0:
                print(f"\n   解析失败样本（前 5 条）:")
                fail_samples = df.filter(~parse_success).select(['update_time']).head(5)
                print(fail_samples)
            
            # 在成功解析的子集上统计时间范围
            if success_count > 0:
                valid_times = time_parsed.filter(parse_success)
                min_time = valid_times.min()
                max_time = valid_times.max()
                
                print(f"\n> 时间范围:")
                print(f"   最早: {min_time}")
                print(f"   最晚: {max_time}")
                
                # 检查未来时间
                now = datetime.now()
                future_times = time_parsed > now
                future_count = future_times.sum()
                if future_count > 0:
                    future_pct = future_count / rows * 100
                    print(f"\n[!] 未来时间: {future_count} ({future_pct:.2f}%)")
                else:
                    print(f"\n[OK] 没有未来时间")
                
                # 检查哨兵值（常见的占位时间）
                sentinel_values = ["1900-01-01", "1970-01-01", "0000-00-00"]
                for sentinel in sentinel_values:
                    sentinel_count = time_col.str.contains(sentinel).sum()
                    if sentinel_count > 0:
                        sentinel_pct = sentinel_count / rows * 100
                        print(f"[!] 哨兵值 '{sentinel}': {sentinel_count} ({sentinel_pct:.2f}%)")
        
        except Exception as e:
            print(f"[X] 时间解析出错: {e}")
    else:
        print("[!] 表中不存在 'update_time' 列")
    print()
    
    # ------------------------------------------------------------------------
    # Step 4.6 company_nature（企业性质）
    # 参照：20251206report.md - Step 4.6
    # ------------------------------------------------------------------------
    print("【Step 4.6】company_nature（企业性质）字段探查")
    print("-" * 80)
    
    if 'company_nature' in df.columns:
        nature_col = df.get_column('company_nature').cast(pl.Utf8)
        
        # 统计唯一值数量
        distinct_count = nature_col.n_unique()
        print(f"> 不同取值数量: {distinct_count}")
        
        # 列出所有取值及其频次
        value_counts = nature_col.value_counts().sort("count", descending=True)
        print(f"\n> 所有取值及其分布:")
        for row in value_counts.iter_rows():
            value, count = row
            pct = count / rows * 100
            print(f"   {value}: {count} ({pct:.2f}%)")
        
        # 标记疑似脏值
        dirty_patterns = ["", "-", "/", "未知", "NA", "其它", "其他", "null"]
        dirty_count = 0
        print(f"\n> 疑似脏值检查:")
        for pattern in dirty_patterns:
            if pattern == "":
                count = (nature_col.str.strip_chars() == "").sum()
            else:
                count = (nature_col == pattern).sum()
            
            if count > 0:
                pct = count / rows * 100
                print(f"   [!] '{pattern}': {count} ({pct:.2f}%)")
                dirty_count += count
        
        if dirty_count == 0:
            print(f"   [OK] 未发现明显的脏值")
        else:
            dirty_pct = dirty_count / rows * 100
            print(f"\n   疑似脏值总计: {dirty_count} ({dirty_pct:.2f}%)")
    else:
        print("[!] 表中不存在 'company_nature' 列")
    print()
    
    # ========================================================================
    # Step 5. 简单的字段间一致性检查
    # 参照：20251206report.md - Step 5
    # 目标：发现字段之间的逻辑矛盾
    # ========================================================================
    print("【Step 5】字段间一致性检查")
    print("=" * 80)
    
    # ------------------------------------------------------------------------
    # 5.1 相同 idcard + 不同 name
    # ------------------------------------------------------------------------
    print("\n【5.1】相同身份证号对应不同姓名")
    print("-" * 80)
    
    if 'idcard' in df.columns and 'name' in df.columns:
        # 按身份证分组，统计每个身份证对应的不同姓名数量
        idcard_name_groups = (
            df.group_by('idcard')
            .agg([
                pl.col('name').n_unique().alias('name_count'),
                pl.col('name').alias('names')
            ])
            .filter(pl.col('name_count') > 1)
            .sort('name_count', descending=True)
        )
        
        inconsistent_count = len(idcard_name_groups)
        if inconsistent_count > 0:
            print(f"[!] 发现 {inconsistent_count} 个身份证号对应多个不同姓名")
            print(f"\n   前 5 个示例:")
            for row in idcard_name_groups.head(5).iter_rows(named=True):
                print(f"      身份证: {row['idcard']}")
                print(f"      对应姓名数: {row['name_count']}")
                print(f"      姓名列表: {row['names'][:5]}")  # 只显示前5个
                print()
        else:
            print("[OK] 未发现同一身份证号对应不同姓名的情况")
    else:
        print("[!] 缺少必要字段，跳过检查")
    print()
    
    # ------------------------------------------------------------------------
    # 5.2 相同 company_name + 多个 idcard
    # ------------------------------------------------------------------------
    print("【5.2】相同企业名称对应多个身份证号")
    print("-" * 80)
    
    if 'company_name' in df.columns and 'idcard' in df.columns:
        # 按企业名称分组，统计每个企业对应的不同身份证数量
        company_idcard_groups = (
            df.group_by('company_name')
            .agg([
                pl.col('idcard').n_unique().alias('idcard_count')
            ])
            .filter(pl.col('idcard_count') > 1)
            .sort('idcard_count', descending=True)
        )
        
        multi_legal_count = len(company_idcard_groups)
        if multi_legal_count > 0:
            print(f"[i] 发现 {multi_legal_count} 个企业有多个不同法人")
            print(f"   注: 这可能是正常的（法人变更），但极端情况需关注")
            print(f"\n   法人数量最多的前 5 个企业:")
            for row in company_idcard_groups.head(5).iter_rows(named=True):
                company = row['company_name'][:40] + "..." if len(row['company_name']) > 40 else row['company_name']
                print(f"      {company}: {row['idcard_count']} 个法人")
        else:
            print("[OK] 每个企业名称只对应一个身份证号")
    else:
        print("[!] 缺少必要字段，跳过检查")
    print()
    
    # ========================================================================
    # Step 6. 问题小结
    # 参照：20251206report.md - Step 6
    # 目标：把上面所有发现浓缩成 Todo 列表，方便 clean 阶段写规则
    # ========================================================================
    print("【Step 6】问题小结 - 为数据清洗提供依据")
    print("=" * 80)
    print()
    
    summary = []
    
    # 总体情况
    summary.append(f" 数据总体情况:")
    summary.append(f"   - 总记录数: {rows}")
    summary.append(f"   - 总列数: {cols}")
    summary.append(f"   - 完全重复记录: {duplicate_count} ({duplicate_count/rows*100:.2f}%)")
    summary.append("")
    
    # qh 问题
    if 'qh' in df.columns:
        qh_col = df.get_column('qh').cast(pl.Utf8)
        distinct_qh = qh_col.n_unique()
        is_numeric = qh_col.str.contains(r"^\d+$")
        non_numeric_count = (~is_numeric).sum()
        
        summary.append(f" qh（区号）:")
        summary.append(f"   - 不同区号数量: {distinct_qh}")
        if non_numeric_count > 0:
            summary.append(f"   - [!] 含非数字字符: {non_numeric_count} 条")
        else:
            summary.append(f"   - [OK] 格式正常")
        summary.append("")
    
    # idcard 问题
    if 'idcard' in df.columns:
        idcard_col = df.get_column('idcard').cast(pl.Utf8)
        lengths = idcard_col.str.len_chars()
        valid_length = lengths == 18
        invalid_count = rows - valid_length.sum()
        unique_idcard = idcard_col.n_unique()
        duplicate_idcard = rows - unique_idcard
        
        summary.append(f" idcard（身份证号）:")
        summary.append(f"   - 总记录数: {rows}")
        if invalid_count > 0:
            summary.append(f"   - [!] 长度 ≠ 18: {invalid_count} 条 ({invalid_count/rows*100:.2f}%)")
        else:
            summary.append(f"   - [OK] 长度全部正确")
        
        if duplicate_idcard > 0:
            summary.append(f"   - [!] 重复身份证: {duplicate_idcard} 条 ({duplicate_idcard/rows*100:.2f}%)")
        else:
            summary.append(f"   - [OK] 无重复")
        summary.append("")
    
    # update_time 问题
    if 'update_time' in df.columns:
        time_col = df.get_column('update_time').cast(pl.Utf8)
        try:
            time_parsed = time_col.str.strptime(pl.Datetime, strict=False)
            parse_success = ~time_parsed.is_null()
            fail_count = rows - parse_success.sum()
            
            summary.append(f" update_time（登记时间）:")
            if fail_count > 0:
                summary.append(f"   - [!] 解析失败: {fail_count} 条 ({fail_count/rows*100:.2f}%)")
            else:
                summary.append(f"   - [OK] 解析全部成功")
            
            if parse_success.sum() > 0:
                valid_times = time_parsed.filter(parse_success)
                min_time = valid_times.min()
                max_time = valid_times.max()
                summary.append(f"   - 时间范围: {min_time} 至 {max_time}")
            summary.append("")
        except:
            summary.append(f" update_time（登记时间）:")
            summary.append(f"   - [X] 解析出错，需要检查格式")
            summary.append("")
    
    # company_nature 问题
    if 'company_nature' in df.columns:
        nature_col = df.get_column('company_nature').cast(pl.Utf8)
        distinct_count = nature_col.n_unique()
        
        summary.append(f" company_nature（企业性质）:")
        summary.append(f"   - 不同取值数量: {distinct_count}")
        
        # 检查脏值
        dirty_patterns = ["", "-", "/", "未知", "NA", "其它", "其他"]
        dirty_count = 0
        for pattern in dirty_patterns:
            if pattern == "":
                count = (nature_col.str.strip_chars() == "").sum()
        else:
                count = (nature_col == pattern).sum()
            if count > 0:
                dirty_count += count
        
        if dirty_count > 0:
            summary.append(f"   - [!] 疑似脏值: {dirty_count} 条 ({dirty_count/rows*100:.2f}%)")
    else:
            summary.append(f"   - [OK] 无明显脏值")
        summary.append("")
    
    # 打印小结
    for line in summary:
        print(line)
    
    print()
    print("=" * 80)
    print("[OK] 数据探查完成")
    print("=" * 80)
    print()
    print("[TIP] 下一步建议:")
    print("   1. 根据上述问题小结，编写数据清洗脚本")
    print("   2. 优先处理：身份证号长度、重复记录、时间格式")
    print("   3. 建立枚举字段的映射字典（company_nature）")
    print()


if __name__ == "__main__":
    # 指定要探查的 CSV 文件路径
    csv_file_path = 'data/person_info_government.csv'
    
    # 创建报告输出目录
    report_dir = Path("reports")
    report_dir.mkdir(exist_ok=True)
    
    # 生成报告文件名（带时间戳）
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = report_dir / f"explore_person_info_government_{timestamp}.txt"
    
    # 创建一个类来同时输出到控制台和文件
    class TeeOutput:
        def __init__(self, *files):
            self.files = files
        
        def write(self, text):
            for f in self.files:
                f.write(text)
                f.flush()  # 立即刷新，确保写入
        
        def flush(self):
            for f in self.files:
                f.flush()
    
    # 打开报告文件并重定向输出
    with open(report_file, 'w', encoding='utf-8') as f:
        # 保存原始的 stdout
        original_stdout = sys.stdout
        
        # 设置为同时输出到控制台和文件
        sys.stdout = TeeOutput(sys.stdout, f)
        
        try:
            # 执行探查
            explore_person_info_government(csv_file_path)
            
            # 输出报告保存位置
            print(f"\n[TIP] 报告已保存到: {report_file}")
        finally:
            # 恢复原始的 stdout
            sys.stdout = original_stdout
    
    print(f"\n[OK] 探查完成！报告已保存到: {report_file}")
