# -*- coding: utf-8 -*-
"""
将表C（月度QA更新）转换为表A格式 - V5
业务逻辑（V5）：
1. 适用平台列中的平台（主平台）→ 必须使用标准答案输出，不看定制答案列
2. 非主平台的定制答案列：
   - 有实质内容 → 补充输出
   - "不涉及" → 跳过
   - "/" → 数据异常，不兜底，记录到异常清单
3. 无RAG数据平台（宏信建发/宏信健康系列）直接过滤不拆分
"""
import sys
from pathlib import Path

# 引入共享模块
_SHARED_PATH = Path(__file__).resolve().parent.parent.parent / 'hrssc-faq-shared' / 'scripts'
sys.path.insert(0, str(_SHARED_PATH))
from faq_shared import (
    PLATFORM_KEYWORD_MAP, PLATFORM_CUSTOM_COL,
    CATEGORY_TO_TEAM, TEAM_TO_OWNER,
    OUTPUT_COLUMNS, DEFAULTS,
    TABLE_C_PATH,
    parse_platforms_from_cell,
)

import pandas as pd
import os

# ---- 无RAG数据平台（集中定义，从共享模块的 PLATFORM_KEYWORD_MAP 中派生）----
NO_RAG_PLATFORMS = {'宏信建发', '宏信健康', '宏信健康平台公司', '宏信健康成员医院'}

# ---- 输出路径 ----
OUTPUT_DIR = os.path.dirname(TABLE_C_PATH)
OUTPUT_PATH = os.path.join(OUTPUT_DIR, 'C表_6月QA更新_已转换.csv')
ANOMALY_PATH = os.path.join(OUTPUT_DIR, 'C表_6月QA更新_异常清单.csv')


def get_cell_value(row, col_name):
    """获取单元格原始值（不做过滤）。"""
    if col_name not in row.index:
        return None
    val = row[col_name]
    if pd.isna(val):
        return None
    return str(val).strip()


def classify_custom_answer(val):
    """对定制答案列的值进行分类。

    Returns:
        ('valid', answer) | ('skip', None) | ('anomaly', None)
    """
    if val is None:
        return ('skip', None)
    if val == '不涉及':
        return ('skip', None)
    if val == '/':
        return ('anomaly', None)
    # 空字符串也视为空
    if val == '':
        return ('skip', None)
    return ('valid', val)


def build_record(question, answer, platform, level1, level2, level3, level4):
    """构建一条 19 列的标准记录。"""
    team = CATEGORY_TO_TEAM.get(level1, '未分类')
    owner = TEAM_TO_OWNER.get(team, '未配置')

    return {
        '问题': question,
        '答案': answer,
        '适用平台': platform,
        '状态': '生效',
        'RAG是否需要更新': '否',
        'chunkid': '',
        '知识库更新时间': '',
        '一级问题分类': level1,
        '二级问题分类': level2,
        '三级问题分类': level3,
        '四级问题分类': level4,
        '知识库隶属小组': team,
        '知识库维护负责人': owner,
        '云文档知识库是否需要更新': '',
        '知识库更新类型': '',
        '适用人群': DEFAULTS.get('适用人群', '通用'),
        '生效日期': DEFAULTS.get('生效日期', '20260401'),
        '失效日期': DEFAULTS.get('失效日期', '99991231'),
        '备注': '',
    }


def main():
    print("=" * 60)
    print("表C 月度QA更新转换 (V5)")
    print(f"输入: {TABLE_C_PATH}")
    print("=" * 60)

    # ---- 读取表C ----
    df_c = pd.read_excel(TABLE_C_PATH, sheet_name='6月QA更新')
    print(f"表C 总行数: {len(df_c)}")

    records = []
    anomalies = []

    for idx, row in df_c.iterrows():
        # 标准问题
        std_question = get_cell_value(row, '标准问题')
        if not std_question:
            continue

        # 四级分类
        level1 = get_cell_value(row, '一级问题分类') or ''
        level2 = get_cell_value(row, '二级问题分类') or ''
        level3 = get_cell_value(row, '三级问题分类') or ''
        level4 = get_cell_value(row, '四级问题分类') or ''

        # 标准答案
        std_answer = get_cell_value(row, '标准答案') or ''

        # === Step 1: 解析主平台（适用平台列） ===
        platforms_from_cell = parse_platforms_from_cell(row.get('适用平台', ''))

        # 过滤无RAG数据的平台（宏信建发/宏信健康系列）
        main_platforms = [p for p in platforms_from_cell if p not in NO_RAG_PLATFORMS]

        # === Step 2: 主平台 → 直接使用标准答案输出 ===
        for plat_name in main_platforms:
            records.append(build_record(
                std_question, std_answer, plat_name,
                level1, level2, level3, level4,
            ))

        # === Step 3: 非主平台 → 检查定制答案列 ===
        for plat_name, col_name in PLATFORM_CUSTOM_COL.items():
            # 跳过主平台（已在 Step 2 处理）
            if plat_name in main_platforms:
                continue
            # 跳过无RAG数据平台
            if plat_name in NO_RAG_PLATFORMS:
                continue

            custom_val = get_cell_value(row, col_name)
            verdict, answer = classify_custom_answer(custom_val)

            if verdict == 'valid':
                records.append(build_record(
                    std_question, answer, plat_name,
                    level1, level2, level3, level4,
                ))
            elif verdict == 'anomaly':
                anomalies.append({
                    '行号': idx + 2,  # Excel 行号（含表头）
                    '平台': plat_name,
                    '问题': std_question,
                    '异常原因': '适用平台未列出但答案列为"/"',
                })
            # 'skip' → 不处理

    # === 构建输出 DataFrame ===
    df_result = pd.DataFrame(records)

    # 去重
    before = len(df_result)
    df_result = df_result.drop_duplicates(subset=['问题', '适用平台'], keep='first')
    print(f"记录数: {before} → 去重后 {len(df_result)}")

    # 按 OUTPUT_COLUMNS 顺序排列
    df_result = df_result[[col for col in OUTPUT_COLUMNS if col in df_result.columns]]

    # 输出主结果
    df_result.to_csv(OUTPUT_PATH, index=False, encoding='utf-8-sig')
    print(f"\n✅ 主输出: {OUTPUT_PATH}")
    print(f"   总行数: {len(df_result)}")
    print(f"   平台分布:")
    for plat, count in df_result['适用平台'].value_counts().items():
        print(f"     - {plat}: {count} 条")

    # 输出异常清单
    if anomalies:
        print(f"\n⚠️ 发现 {len(anomalies)} 条数据异常（非主平台答案为'/'）：")
        for a in anomalies:
            print(f"   第{a['行号']}行 - {a['平台']} - {a['问题'][:40]}... - {a['异常原因']}")

        df_anomalies = pd.DataFrame(anomalies)
        df_anomalies.to_csv(ANOMALY_PATH, index=False, encoding='utf-8-sig')
        print(f"\n📋 异常清单: {ANOMALY_PATH}")
    else:
        print("\n✅ 未发现数据异常")

    print("=" * 60)
    print("转换完成")
    print("=" * 60)


if __name__ == '__main__':
    main()
