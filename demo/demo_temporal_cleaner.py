"""
时间清洗器测试脚本

测试 person_info_government 表的 update_time 字段
"""

import polars as pl
from cleaners.temporal_cleaner import TemporalCleaner
from pathlib import Path


def test_single_values():
    """测试单个时间值的清洗"""
    print("=" * 60)
    print("测试 1: 单个时间值清洗")
    print("=" * 60)
    
    cleaner = TemporalCleaner()
    
    # 测试用例
    test_cases = [
        "2021-06-16T03:05:39.000000",   # ISO格式（带毫秒）
        "2021-06-16T03:05:39",          # ISO格式（不带毫秒）
        "2021/06/16 10:30:00",          # 斜杠格式
        "20210616",                      # 纯数字格式
        "0000-00-00",                    # 非法占位符
        "",                              # 空值
        "invalid_date",                  # 无效格式
    ]
    
    for test_value in test_cases:
        result = cleaner.clean(test_value)
        print(f"\n原始值: {result['original']!r}")
        print(f"清洗后: {result['cleaned']}")
        print(f"状态:   {result['status']}")
        print(f"说明:   {result['message']}")


def test_real_data():
    """测试真实数据：person_info_government 表的 update_time 字段"""
    print("\n\n" + "=" * 60)
    print("测试 2: 真实数据清洗")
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
    
    # 提取 update_time 列
    time_column = df["update_time"].to_list()
    
    # 创建时间清洗器实例并清洗整列数据
    print("\n🧹 开始清洗 update_time 字段...")
    cleaner = TemporalCleaner()
    result = cleaner.clean_column(time_column)  # 批量清洗时间列
    
    # 显示统计信息
    stats = result["statistics"]
    print("\n📊 清洗统计:")
    print(f"   总记录数:     {stats['total']}")
    print(f"   ✅ 成功:      {stats['success']} ({stats['success']/stats['total']*100:.1f}%)")
    print(f"   ❌ 无效格式:  {stats['invalid']} ({stats['invalid']/stats['total']*100:.1f}%)")
    print(f"   ⚠️  超出范围: {stats['out_of_range']} ({stats['out_of_range']/stats['total']*100:.1f}%)")
    
    # 显示前5条清洗结果
    print("\n🔍 前5条清洗结果示例:")
    for i, item in enumerate(result["cleaned_data"][:5]):
        print(f"\n   [{i+1}] 原始: {item['original']}")
        print(f"       清洗: {item['cleaned']}")
        print(f"       状态: {item['status']}")
    
    # 保存清洗后的数据（可选）
    print("\n💾 保存清洗结果...")
    output_dir = Path("data_cleaned")
    output_dir.mkdir(exist_ok=True)
    
    # 从清洗结果中提取清洗后的时间值列表（字符串形式）
    cleaned_values = [item["cleaned"] for item in result["cleaned_data"]]
    # 将清洗后的时间作为新列添加到原数据框中，并转换为 Datetime 类型
    df_cleaned = (
        df.with_columns(
            pl.Series("update_time_cleaned", cleaned_values)  # 先写入字符串列
        ).with_columns(
            pl.col("update_time_cleaned")
            .cast(pl.Utf8)  # 确保是字符串类型
            .str.strptime(pl.Datetime, strict=False)  # 解析为 Datetime 类型
        )
    )
    
    # 保存
    output_path = output_dir / "person_info_government_cleaned.csv"
    df_cleaned.write_csv(output_path)
    print(f"   ✅ 已保存到: {output_path}")
    
    # 生成质量报告
    print("\n📄 生成质量报告...")
    report_path = output_dir / "temporal_cleaning_report.txt"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("时间字段清洗质量报告\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"表名: person_info_government\n")
        f.write(f"字段: update_time\n")
        f.write(f"清洗时间: {pl.datetime('now')}\n\n")
        f.write(f"总记录数:     {stats['total']}\n")
        f.write(f"成功:         {stats['success']} ({stats['success']/stats['total']*100:.1f}%)\n")
        f.write(f"无效格式:     {stats['invalid']} ({stats['invalid']/stats['total']*100:.1f}%)\n")
        f.write(f"超出范围:     {stats['out_of_range']} ({stats['out_of_range']/stats['total']*100:.1f}%)\n\n")
        f.write("清洗前后对比（前10条）:\n")
        f.write("-" * 60 + "\n")
        for i, item in enumerate(result["cleaned_data"][:10]):
            f.write(f"[{i+1}]\n")
            f.write(f"  原始: {item['original']}\n")
            f.write(f"  清洗: {item['cleaned']}\n")
            f.write(f"  状态: {item['status']} - {item['message']}\n\n")
    
    print(f"   ✅ 已保存到: {report_path}")


if __name__ == "__main__":
    # 运行测试
    test_single_values()
    test_real_data()
    
    print("\n\n" + "=" * 60)
    print("✨ 所有测试完成！")
    print("=" * 60)

