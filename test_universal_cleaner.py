"""
通用清洗引擎测试脚本

测试规则驱动的数据清洗系统
"""

import polars as pl
from universal_cleaner import UniversalCleaner
import rule_manager


def test_atomic_operations():
    """测试原子操作"""
    print("=" * 80)
    print("测试 1: 原子操作")
    print("=" * 80)
    
    from cleaners.atomic_ops import op_strip, op_regex_match, op_length_check
    
    # 创建测试数据
    test_series = pl.Series("test", ["  123  ", "456", "  789  "])
    
    # 测试去空格
    result, metadata = op_strip(test_series)
    print(f"✅ op_strip: {metadata['message']}")
    print(f"   结果: {result.to_list()}")
    
    # 测试正则匹配
    test_series2 = pl.Series("idcard", ["12345678901234567X", "123", "98765432109876543X"])
    result2, metadata2 = op_length_check(test_series2, exact=18)
    print(f"✅ op_length_check: {metadata2['message']}")
    
    print()


def test_rule_manager():
    """测试规则管理器"""
    print("=" * 80)
    print("测试 2: 规则管理器")
    print("=" * 80)
    
    # 列出所有规则
    rules = rule_manager.list_rules()
    print(f"📋 当前规则库中有 {len(rules)} 个规则\n")
    
    if rules:
        for idx, rule in enumerate(rules[:3], 1):
            print(f"{idx}. {rule['name']} (类型: {rule.get('field_type', '未知')})")
    else:
        print("⚠️ 规则库为空，请先运行: python migrate_rules_to_db.py")
    
    print()


def test_rule_matching():
    """测试规则匹配"""
    print("=" * 80)
    print("测试 3: 智能规则匹配")
    print("=" * 80)
    
    # 测试列名
    test_columns = ["idcard", "qh", "company_name", "update_time"]
    
    print(f"🔍 测试列名: {test_columns}\n")
    
    matches = rule_manager.find_rules_for_columns(test_columns)
    
    for col, rules in matches.items():
        if rules:
            print(f"✅ {col}: 匹配到 {len(rules)} 个规则")
            for rule in rules:
                print(f"   - {rule['name']}")
        else:
            print(f"❌ {col}: 未匹配到规则")
    
    print()


def test_universal_cleaner():
    """测试通用清洗引擎"""
    print("=" * 80)
    print("测试 4: 通用清洗引擎")
    print("=" * 80)
    
    # 创建测试数据
    test_data = {
        "idcard": ["  12345678901234567X  ", "123", "98765432109876543x"],
        "qh": ["420100", "999999", "  420200  "],
        "name": ["  张三  ", "李四", "王  五  "]
    }
    
    df = pl.DataFrame(test_data)
    print("📊 测试数据:")
    print(df)
    print()
    
    # 查找规则
    matches = rule_manager.find_rules_for_columns(df.columns)
    
    # 构建列->规则ID映射
    column_rule_mapping = {}
    for col, rules in matches.items():
        if rules:
            column_rule_mapping[col] = str(rules[0]["_id"])
    
    if not column_rule_mapping:
        print("⚠️ 未找到匹配规则，跳过清洗测试")
        print("   请先运行: python migrate_rules_to_db.py")
        return
    
    print(f"🎯 应用规则映射: {len(column_rule_mapping)} 个字段\n")
    
    # 创建清洗器
    cleaner = UniversalCleaner(df)
    
    # 应用规则
    cleaner.apply_rules_from_db(column_rule_mapping)
    
    # 获取结果
    cleaned_df = cleaner.get_cleaned_df()
    
    print("✨ 清洗后数据:")
    print(cleaned_df)
    print()
    
    # 显示统计
    stats = cleaner.get_stats()
    print("📊 清洗统计:")
    for key, value in stats.items():
        print(f"   {key}: {value}")
    
    print()


def main():
    """运行所有测试"""
    print("\n")
    print("🧪 通用清洗系统测试")
    print("=" * 80)
    print()
    
    try:
        # 测试1: 原子操作
        test_atomic_operations()
        
        # 测试2: 规则管理
        test_rule_manager()
        
        # 测试3: 规则匹配
        test_rule_matching()
        
        # 测试4: 清洗引擎
        test_universal_cleaner()
        
        print("=" * 80)
        print("✅ 所有测试完成！")
        print("=" * 80)
        print()
        
    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

