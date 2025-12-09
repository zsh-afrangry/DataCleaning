"""
最小化全流程演示脚本 - 仅针对 person_info_government 表

目标：
1. 一条命令跑通“探查 → 清洗 → 再探查”的全过程；
2. 只在本机 localhost 上运行，不依赖编排器、不依赖 MySQL/LM Studio；
3. 帮助快速看到清洗前后效果，为以后接 AI / 规则数据库 做准备。
"""

import sys
from pathlib import Path

from clean_person_info_government import main as clean_main
from explore_person_info_government import run_and_save_report


PROJECT_ROOT = Path(__file__).parent


def run_explore(label: str, input_path: Path, prefix_suffix: str) -> Path:
    """
    运行一次 explore_person_info_government，并将报告保存到 reports/ 目录。

    Args:
        label: 本次探查的标签（用于在终端提示）
        input_path: 要探查的 CSV 文件路径
        prefix_suffix: 报告文件名前缀的后缀部分，例如 'before' / 'after'

    Returns:
        Path: 生成的报告文件路径
    """
    print("=" * 80)
    print(f"[Explore] {label} - 开始")
    print("=" * 80)

    report_prefix = f"explore_person_info_government_{prefix_suffix}"
    report_file = run_and_save_report(str(input_path), report_prefix=report_prefix)

    print(f"[Explore] {label} 报告文件: {report_file}")
    return report_file


def run_clean() -> None:
    """
    运行一次 clean_person_info_government.main()

    当前 clean 脚本内部会：
    - 固定读取 data/person_info_government.csv
    - 将清洗结果写入 data_cleaned/ 目录
    """
    print("=" * 80)
    print("[Clean] 开始执行 clean_person_info_government.main()")
    print("=" * 80)

    clean_main()

    print("[Clean] 执行结束")


def main():
    """
    最小化全流程：
    1. 对原始表做一次探查（before）
    2. 执行清洗脚本
    3. 对清洗后的表再做一次探查（after）

    注意：
    - 现在已经支持对“原始 CSV”和“清洗后的 CSV”分别探查，
      通过传入不同的文件路径实现。
    """
    raw_csv = PROJECT_ROOT / "data" / "person_info_government.csv"
    cleaned_csv = PROJECT_ROOT / "data_cleaned" / "person_info_government_clean.csv"

    if not raw_csv.exists():
        print(f"[ERROR] 原始数据文件不存在: {raw_csv}")
        sys.exit(1)

    # 1. 清洗前探查
    before_report = run_explore("清洗前 (raw)", raw_csv, prefix_suffix="before")

    # 2. 执行清洗
    run_clean()

    # 3. 清洗后探查（基于清洗后的 CSV）
    if not cleaned_csv.exists():
        print(f"[WARN] 未找到清洗后的文件: {cleaned_csv}，将继续对原始文件做探查。")
        after_report = run_explore("清洗后 (fallback: raw)", raw_csv, prefix_suffix="after_raw")
    else:
        after_report = run_explore("清洗后 (cleaned)", cleaned_csv, prefix_suffix="after_cleaned")

    print("=" * 80)
    print("[Summary] 最小化全流程结束")
    print(f"  清洗前探查报告: {before_report}")
    print(f"  清洗后探查报告: {after_report}")
    print("=" * 80)


if __name__ == "__main__":
    main()


