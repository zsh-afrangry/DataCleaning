# 数据清洗项目 (Data Cleaning Project)

## 项目简介

本项目实现了一套完整的**两阶段数据质量保证框架**，严格区分**数据探查 (Explore)** 和 **数据清洗 (Clean)** 两个阶段，能够系统化地发现并修复各类数据质量问题。

## 核心原则

1.  **关注点分离**:
    *   **探查 (Explore)**: 只诊断问题，不修改数据，输出详细的“数据体检报告”。
    *   **清洗 (Clean)**: 只根据规则修复问题，输出干净的数据和错误清单。
2.  **可追溯性**:
    *   清洗过程不覆盖原始列，而是新增 `_clean` 和 `_is_valid` 列。
    *   所有被剔除或标记为错误的记录都会被导出到专门的 `errors` 目录中，确保没有数据被“悄悄”丢弃。
3.  **模块化设计**:
    *   提供了两种清洗模式的实现：**专用清洗脚本** (`clean_person_info_government.py`) 和 **可复用清洗器类** (`cleaners/`)，以展示不同的架构设计思路。

## 项目结构

```
DataCleaning/
├── data/                                      # 原始数据
│   └── person_info_government.csv
├── DataExport/                                # (可选) 数据导出模块
├── reports/                                   # 探查报告输出目录
├── data_cleaned/                              # 清洗结果输出目录
│   ├── person_info_government_clean.csv      # 干净数据
│   ├── person_info_government_full_cleaned.csv # 完整清洗数据 (含原列)
│   ├── cleaning_summary.txt                  # 清洗摘要
│   └── errors/                               # 错误数据清单
│       ├── invalid_idcard.csv
│       └── ...
├── explore_person_info_government.py          # [核心] 数据探查脚本
├── clean_person_info_government.py            # [核心] 数据清洗脚本 (函数式流程)
├── cleaners/                                  # (学习) 可复用的清洗器 (面向对象)
│   ├── temporal_cleaner.py
│   └── categorical_cleaner.py
└── demo/                                      # (学习) 清洗器的使用示例
    ├── demo_temporal_cleaner.py
    └── demo_categorical_cleaner.py
```

## 工作流

### 1. 数据探查 (Explore)

运行探查脚本，生成数据质量报告。

```bash
python explore_person_info_government.py
```

此脚本会：
1.  读取 `data/` 目录下的原始数据。
2.  进行全面的数据质量检查（缺失值、重复值、格式错误等）。
3.  **不修改任何数据**。
4.  在 `reports/` 目录下生成一份详细的文本报告，这份报告将是下一步清洗工作的依据。

### 2. 数据清洗 (Clean)

根据探查报告发现的问题，运行清洗脚本。

```bash
python clean_person_info_government.py
```

此脚本会：
1.  读取 `data/` 目录下的原始数据。
2.  应用一系列预定义的规则，清洗每个字段。
3.  在 `data_cleaned/` 目录下生成：
    *   一份**干净的数据** (`_clean.csv`)。
    *   一份**包含所有中间步骤的完整数据** (`_full_cleaned.csv`)。
    *   一份**清洗摘要** (`_summary.txt`)。
    *   一个 `errors/` 目录，其中包含所有被识别为有问题的数据。

## 设计模式学习 (可选)

本项目提供了两种不同的代码组织方式，用于学习和对比：

### 模式A：专用清洗脚本

-   **文件**: `clean_person_info_government.py`
-   **特点**:
    -   函数式、流程驱动。
    -   每个函数负责一个字段的清洗。
    -   简单直接，适合针对特定表格的一次性清洗任务。

### 模式B：可复用清洗器

-   **文件**: `cleaners/` 和 `demo/`
-   **特点**:
    -   面向对象 (OOP) 设计。
    -   每个类 (`TemporalCleaner`, `CategoricalCleaner`) 封装了一种**数据类型**的清洗逻辑。
    -   高度模块化，可轻松被其他脚本导入和复用。
    -   扩展性好，适合构建大型、可维护的数据清洗流水线。

## 技术栈

-   **数据处理**: Polars (高性能DataFrame库)
-   **核心库**: Python 3.10+

