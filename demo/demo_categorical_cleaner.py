"""
枚举清洗器测试脚本

测试 person_info_government 表的 company_nature 字段
"""

import polars as pl
from cleaners.categorical_cleaner import CategoricalCleaner
from pathlib import Path


def test_single_values():
    """测试单个枚举值的清洗"""
    print("=" * 60)
    print("测试 1: 单个枚举值清洗")
    print("=" * 60)
    
    # 定义映射规则（处理可能的同义词）
    mapping = {
        "事业单位": ["事业单位", "事业", "事业性单位"],
        "机关单位": ["机关单位", "机关", "政府机关"],
        "企业单位": ["企业单位", "企业"],
    }
    
    # 定义白名单
    whitelist = ["事业单位", "机关单位", "企业单位"]
    
    cleaner = CategoricalCleaner(mapping=mapping, whitelist=whitelist)
    
    # 测试用例
    test_cases = [
        "事业单位",      # 标准值
        "机关单位",      # 标准值
        "事业",          # 同义词
        "机关",          # 同义词
        "企业",          # 同义词
        " 事业单位 ",    # 有空格
        "",              # 空值
        "民间单位",      # 不在白名单中
    ]
    
    for test_value in test_cases:
        result = cleaner.clean(test_value)
        print(f"\n原始值: {result['original']!r}")
        print(f"清洗后: {result['cleaned']}")
        print(f"状态:   {result['status']}")
        print(f"说明:   {result['message']}")


def test_real_data():
    """测试真实数据：person_info_government 表的 company_nature 字段"""
    print("\n\n" + "=" * 60)
    print("测试 2: 真实数据分析与清洗")
    print("=" * 60)
    
    # 读取数据
    data_path = Path("data/person_info_government.csv")
    if not data_path.exists():
        print(f"❌ 数据文件不存在: {data_path}")
        return
    
    print(f"\n📂 读取文件: {data_path}")
    # 尝试读取CSV文件，如果UTF-8失败则使用gb18030编码
    try:
        df = pl.read_csv(data_path)
    except pl.exceptions.ComputeError:
        print("   使用 UTF-8 编码失败，尝试 gb18030 编码...")
        df = pl.read_csv(data_path, encoding='gb18030')
    print(f"   总行数: {len(df)}")
    
    # 提取 company_nature 列
    nature_column = df["company_nature"].to_list()
    
    # 第一步：分析数据分布
    print("\n🔍 第一步：分析数据分布...")
    cleaner = CategoricalCleaner()
    analysis = cleaner.analyze_values(nature_column)
    
    print(f"\n📊 数据分析结果:")
    print(f"   总记录数:   {analysis['total_count']}")
    print(f"   唯一值数量: {analysis['unique_count']}")
    print(f"\n   值分布:")
    for value, count in analysis['distribution'].items():
        percentage = count / analysis['total_count'] * 100
        print(f"      {value}: {count} ({percentage:.1f}%)")
    
    if analysis['suspicious_values']:
        print(f"\n   ⚠️ 可疑值（出现频率 < 1%）:")
        for value, count in analysis['suspicious_values']:
            print(f"      {value}: {count}")
    else:
        print(f"\n   ✅ 未发现可疑值")
    
    # 第二步：根据分析结果构建清洗规则
    print("\n🧹 第二步：应用清洗规则...")
    
    # 根据实际数据构建映射规则：将同义词统一映射到标准值
    mapping = {
        "事业单位": ["事业单位", "事业", "事业性单位"],
        "机关单位": ["机关单位", "机关", "政府机关"],
        "企业单位": ["企业单位", "企业"],  # 将"企业"映射为"企业单位"
    }
    
    # 设置白名单：只有这些标准值被认为是合法的
    whitelist = ["事业单位", "机关单位", "企业单位"]
    
    cleaner_with_rules = CategoricalCleaner(mapping=mapping, whitelist=whitelist)
    result = cleaner_with_rules.clean_column(nature_column)
    
    # 显示统计信息
    stats = result["statistics"]
    print(f"\n📊 清洗统计:")
    print(f"   总记录数:       {stats['total']}")
    print(f"   ✅ 成功:        {stats['success']} ({stats['success']/stats['total']*100:.1f}%)")
    print(f"   ❌ 无效值:      {stats['invalid']} ({stats['invalid']/stats['total']*100:.1f}%)")
    print(f"   ⚠️  不在白名单: {stats['not_in_whitelist']} ({stats['not_in_whitelist']/stats['total']*100:.1f}%)")
    
    # 显示清洗前后的值分布对比
    print(f"\n📊 清洗前后值分布对比:")
    print(f"\n   清洗前:")
    for value, count in list(result['original_distribution'].items())[:10]:
        percentage = count / stats['total'] * 100
        print(f"      {value}: {count} ({percentage:.1f}%)")
    
    print(f"\n   清洗后:")
    for value, count in list(result['cleaned_distribution'].items())[:10]:
        percentage = count / stats['total'] * 100
        print(f"      {value}: {count} ({percentage:.1f}%)")
    
    # 显示前5条清洗结果
    print("\n🔍 前5条清洗结果示例:")
    for i, item in enumerate(result["cleaned_data"][:5]):
        if item['original'] != item['cleaned']:
            print(f"\n   [{i+1}] 原始: {item['original']!r} → 清洗: {item['cleaned']!r}")
            print(f"       状态: {item['status']}")
        else:
            print(f"\n   [{i+1}] {item['original']!r} (无变化)")
    
    # 保存清洗后的数据
    print("\n💾 保存清洗结果...")
    output_dir = Path("data_cleaned")
    output_dir.mkdir(exist_ok=True)
    
    # 从清洗结果中提取清洗后的值列表
    cleaned_values = [item["cleaned"] for item in result["cleaned_data"]]
    # 将清洗后的值作为新列添加到原数据框中
    df_cleaned = df.with_columns(
        pl.Series("company_nature_cleaned", cleaned_values)
    )
    
    # 保存（追加到已有的清洗文件中）
    output_path = output_dir / "person_info_government_cleaned.csv"
    df_cleaned.write_csv(output_path)
    print(f"   ✅ 已保存到: {output_path}")
    
    # 生成质量报告
    print("\n📄 生成质量报告...")
    report_path = output_dir / "categorical_cleaning_report.txt"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("枚举字段清洗质量报告\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"表名: person_info_government\n")
        f.write(f"字段: company_nature\n\n")
        
        f.write(f"数据分析:\n")
        f.write(f"  总记录数:   {analysis['total_count']}\n")
        f.write(f"  唯一值数量: {analysis['unique_count']}\n\n")
        
        f.write(f"清洗统计:\n")
        f.write(f"  成功:         {stats['success']} ({stats['success']/stats['total']*100:.1f}%)\n")
        f.write(f"  无效值:       {stats['invalid']} ({stats['invalid']/stats['total']*100:.1f}%)\n")
        f.write(f"  不在白名单:   {stats['not_in_whitelist']} ({stats['not_in_whitelist']/stats['total']*100:.1f}%)\n\n")
        
        f.write(f"清洗前值分布:\n")
        for value, count in result['original_distribution'].items():
            percentage = count / stats['total'] * 100
            f.write(f"  {value}: {count} ({percentage:.1f}%)\n")
        
        f.write(f"\n清洗后值分布:\n")
        for value, count in result['cleaned_distribution'].items():
            percentage = count / stats['total'] * 100
            f.write(f"  {value}: {count} ({percentage:.1f}%)\n")
        
        f.write(f"\n清洗示例（前10条有变化的记录）:\n")
        f.write("-" * 60 + "\n")
        shown = 0
        for i, item in enumerate(result["cleaned_data"]):
            if item['original'] != item['cleaned'] and shown < 10:
                f.write(f"[{i+1}]\n")
                f.write(f"  原始: {item['original']}\n")
                f.write(f"  清洗: {item['cleaned']}\n")
                f.write(f"  状态: {item['status']} - {item['message']}\n\n")
                shown += 1
    
    print(f"   ✅ 已保存到: {report_path}")


if __name__ == "__main__":
    # 运行测试
    test_single_values()
    test_real_data()
    
    print("\n\n" + "=" * 60)
    print("✨ 所有测试完成！")
    print("=" * 60)

