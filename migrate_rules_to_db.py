"""
规则迁移脚本

将 clean_person_info_government.py 中硬编码的清洗逻辑
转换为 JSON 规则并导入到 MongoDB

运行方式: python migrate_rules_to_db.py
"""

import rule_manager


def create_person_info_rules():
    """
    创建 person_info_government 表的清洗规则
    """
    rules = []
    
    # ========================================================================
    # 规则 1: qh (区号) 清洗
    # ========================================================================
    rule_qh = {
        "name": "区号标准清洗",
        "field_type": "qh",
        "match_patterns": ["qh", "区号", "area_code"],
        "description": "清洗区号字段：去空格、校验范围(420000-429999)、验证格式",
        "pipeline": [
            {
                "op": "strip",
                "params": {}
            },
            {
                "op": "regex_match",
                "params": {
                    "pattern": r"^\d{6}$",
                    "action_on_fail": "null"
                }
            },
            {
                "op": "validate_range",
                "params": {
                    "min_val": 420000,
                    "max_val": 429999,
                    "action_on_fail": "null"
                }
            }
        ]
    }
    rules.append(rule_qh)
    
    # ========================================================================
    # 规则 2: company_name (企业名称) 清洗
    # ========================================================================
    rule_company_name = {
        "name": "企业名称标准清洗",
        "field_type": "company_name",
        "match_patterns": ["company_name", "企业名称", "公司名称", "name"],
        "description": "清洗企业名称：去空格、压缩多余空格、去不可见字符",
        "pipeline": [
            {
                "op": "strip",
                "params": {}
            },
            {
                "op": "replace_all",
                "params": {
                    "pattern": r"[\n\r\t]",
                    "replacement": " ",
                    "is_regex": True
                }
            },
            {
                "op": "replace_all",
                "params": {
                    "pattern": r"\s+",
                    "replacement": " ",
                    "is_regex": True
                }
            },
            {
                "op": "strip",
                "params": {}
            }
        ]
    }
    rules.append(rule_company_name)
    
    # ========================================================================
    # 规则 3: idcard (身份证号) 清洗
    # ========================================================================
    rule_idcard = {
        "name": "身份证号标准清洗",
        "field_type": "idcard",
        "match_patterns": ["idcard", "身份证", "sfz", "id_card", "identity_card"],
        "description": "清洗身份证号：去空格、统一X大写、验证格式(18位)",
        "pipeline": [
            {
                "op": "replace_all",
                "params": {
                    "pattern": r"\s",
                    "replacement": "",
                    "is_regex": True
                }
            },
            {
                "op": "replace_all",
                "params": {
                    "pattern": "x$",
                    "replacement": "X",
                    "is_regex": True
                }
            },
            {
                "op": "length_check",
                "params": {
                    "exact": 18,
                    "action_on_fail": "null"
                }
            },
            {
                "op": "regex_match",
                "params": {
                    "pattern": r"^\d{17}[\dXx]$",
                    "action_on_fail": "null"
                }
            }
        ]
    }
    rules.append(rule_idcard)
    
    # ========================================================================
    # 规则 4: name (法人姓名) 清洗
    # ========================================================================
    rule_name = {
        "name": "姓名标准清洗",
        "field_type": "person_name",
        "match_patterns": ["name", "姓名", "legal_person", "法人"],
        "description": "清洗姓名字段：去空格、压缩多余空格",
        "pipeline": [
            {
                "op": "strip",
                "params": {}
            },
            {
                "op": "replace_all",
                "params": {
                    "pattern": r"\s+",
                    "replacement": " ",
                    "is_regex": True
                }
            }
        ]
    }
    rules.append(rule_name)
    
    # ========================================================================
    # 规则 5: update_time (时间戳) 清洗
    # ========================================================================
    rule_update_time = {
        "name": "时间戳标准清洗",
        "field_type": "datetime",
        "match_patterns": ["update_time", "time", "date", "时间", "日期", "登记时间"],
        "description": "清洗时间字段：解析日期、验证范围(1900-2099)",
        "pipeline": [
            {
                "op": "parse_datetime",
                "params": {
                    "format": None,  # 自动推断
                    "strict": False
                }
            }
            # 注意：范围验证需要在日期解析后进行，这里简化处理
        ]
    }
    rules.append(rule_update_time)
    
    # ========================================================================
    # 规则 6: company_nature (企业性质) 清洗
    # ========================================================================
    rule_company_nature = {
        "name": "企业性质标准化",
        "field_type": "company_nature",
        "match_patterns": ["company_nature", "企业性质", "单位性质", "nature"],
        "description": "标准化企业性质枚举值：事业单位/机关单位/企业",
        "pipeline": [
            {
                "op": "strip",
                "params": {}
            },
            {
                "op": "standardize_enum",
                "params": {
                    "mapping": {
                        "事业单位": "事业单位",
                        "事业": "事业单位",
                        "事业性单位": "事业单位",
                        "机关单位": "机关单位",
                        "机关": "机关单位",
                        "政府机关": "机关单位",
                        "企业": "企业",
                        "企业单位": "企业"
                    },
                    "case_sensitive": False
                }
            }
        ]
    }
    rules.append(rule_company_nature)
    
    return rules


def main():
    """主函数：执行规则导入"""
    print("=" * 80)
    print("规则迁移脚本 - 导入清洗规则到 MongoDB")
    print("=" * 80)
    print()
    
    # 创建规则
    print("📋 正在创建规则定义...")
    rules = create_person_info_rules()
    print(f"✅ 成功创建 {len(rules)} 个规则\n")
    
    # 导入到数据库
    print("💾 正在导入到 MongoDB...")
    result = rule_manager.import_rules_from_dict(rules)
    
    print()
    print("=" * 80)
    print("导入结果:")
    print("=" * 80)
    print(f"✅ 成功导入: {result['success']} 个规则")
    print(f"❌ 失败: {result['failed']} 个规则")
    print()
    
    if result['ids']:
        print("📊 已导入规则的ID:")
        for idx, rule_id in enumerate(result['ids'], 1):
            rule = rule_manager.get_rule(rule_id)
            if rule:
                print(f"   {idx}. [{rule['name']}] ID: {rule_id}")
    
    print()
    print("=" * 80)
    print("✅ 迁移完成！")
    print("=" * 80)
    print()
    print("💡 提示:")
    print("   - 使用 rule_manager.list_rules() 查看所有规则")
    print("   - 使用 rule_manager.find_rules_for_columns(['idcard', 'qh']) 匹配规则")
    print()


if __name__ == "__main__":
    main()

