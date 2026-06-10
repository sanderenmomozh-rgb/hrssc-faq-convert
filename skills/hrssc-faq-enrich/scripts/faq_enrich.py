# -*- coding: utf-8 -*-
"""
FAQ 知识库填充脚本（Skill 1）
将表A（QA知识库）与表B（按平台拆分的标准QA分类）进行匹配，
补充一级/二级/三级/四级问题分类、知识库隶属小组、知识库维护负责人等维度。
"""

import sys
from pathlib import Path

# 引入共享模块
_SHARED_PATH = Path(__file__).parent.parent.parent / 'hrssc-faq-shared' / 'scripts'
sys.path.insert(0, str(_SHARED_PATH))
from faq_shared import (
    PLATFORM_MAP, DEFAULTS, OUTPUT_COLUMNS,
    TABLE_A_PATH, TABLE_B_DIR,
    load_table_b, build_qa_dict, get_team_owner,
)

import pandas as pd
from datetime import datetime

OUTPUT_PATH = r'D:\pythontesting\FAQ填充-skills\A表_已填充.csv'


def main():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 开始处理 FAQ 填充")
    
    # 读取表A（输入可能为旧列名，读取时保持兼容）
    df_a = pd.read_csv(TABLE_A_PATH, low_memory=False)
    print(f"表A 总行数: {len(df_a)}")
    print(f"表A 平台分布: {df_a['适用平台'].value_counts().to_dict()}")
    
    # 列名兼容：将旧列名映射为新列名（如果输入是旧格式）
    col_rename = {
        '是否需要更新': 'RAG是否需要更新',
        '知识库是否需要更新': '云文档知识库是否需要更新',
    }
    for old_name, new_name in col_rename.items():
        if old_name in df_a.columns and new_name not in df_a.columns:
            df_a.rename(columns={old_name: new_name}, inplace=True)
    
    # 初始化新列（确保 OUTPUT_COLUMNS 中的列都存在）
    for col in OUTPUT_COLUMNS:
        if col not in df_a.columns:
            df_a[col] = ''
    
    # 设置默认值（仅对 DEFAULTS 中定义的列填充默认值）
    for k, v in DEFAULTS.items():
        if k in df_a.columns:
            df_a[k] = v
    
    # 按标准列顺序排列（便于与C表输出保持结构一致）
    df_a = df_a[OUTPUT_COLUMNS]
    
    # 按平台分组匹配
    total_matched = 0
    total_unmatched = 0
    
    for a_platform, b_platform in PLATFORM_MAP.items():
        mask = df_a['适用平台'] == a_platform
        subset = df_a[mask]
        if len(subset) == 0:
            continue
        
        print(f"\n处理平台: {a_platform} -> B表: {b_platform} (共 {len(subset)} 条)")
        
        df_b = load_table_b(b_platform, TABLE_B_DIR)
        if df_b is None:
            print(f"  跳过（无B表）")
            total_unmatched += len(subset)
            continue
        
        qa_dict = build_qa_dict(df_b)
        print(f"  B表标准问题数: {len(qa_dict)}")
        
        matched = 0
        for idx in subset.index:
            question = str(df_a.at[idx, '问题']).strip() if pd.notna(df_a.at[idx, '问题']) else ''
            if question in qa_dict:
                info = qa_dict[question]
                df_a.at[idx, '一级问题分类'] = info['一级问题分类']
                df_a.at[idx, '二级问题分类'] = info['二级问题分类']
                df_a.at[idx, '三级问题分类'] = info['三级问题分类']
                df_a.at[idx, '四级问题分类'] = info['四级问题分类']
                matched += 1
        
        unmatched = len(subset) - matched
        total_matched += matched
        total_unmatched += unmatched
        print(f"  匹配成功: {matched} | 未匹配: {unmatched}")
    
    # 对未匹配的记录，尝试跨所有B表全量精确匹配兜底
    # 策略：问题+答案必须完全一致才允许跨平台兜底
    unmatched_mask = (
        (df_a['一级问题分类'] == '') & 
        (df_a['适用平台'].isin(PLATFORM_MAP.keys()))
    )
    unmatched_df = df_a[unmatched_mask]
    if len(unmatched_df) > 0:
        print(f"\n跨平台兜底匹配（需问题+答案一致）: {len(unmatched_df)} 条")
        all_qa_dict = {}
        for b_platform in set(PLATFORM_MAP.values()):
            df_b = load_table_b(b_platform, TABLE_B_DIR)
            if df_b is not None:
                all_qa_dict.update(build_qa_dict(df_b, include_answer=True))
        
        cross_matched = 0
        answer_diff = 0
        for idx in unmatched_df.index:
            question = str(df_a.at[idx, '问题']).strip() if pd.notna(df_a.at[idx, '问题']) else ''
            a_answer = str(df_a.at[idx, '答案']).strip() if pd.notna(df_a.at[idx, '答案']) else ''
            if question in all_qa_dict:
                info = all_qa_dict[question]
                b_answer = info.get('标准答案', '')
                # 只有当答案一致时才允许跨平台兜底
                if a_answer == b_answer:
                    df_a.at[idx, '一级问题分类'] = info['一级问题分类']
                    df_a.at[idx, '二级问题分类'] = info['二级问题分类']
                    df_a.at[idx, '三级问题分类'] = info['三级问题分类']
                    df_a.at[idx, '四级问题分类'] = info['四级问题分类']
                    cross_matched += 1
                else:
                    answer_diff += 1
        
        total_matched += cross_matched
        total_unmatched -= cross_matched
        print(f"  兜底匹配成功: {cross_matched}")
        print(f"  问题匹配但答案不一致（留空待人工确认）: {answer_diff}")
    
    # 根据一级问题分类打标隶属小组和负责人
    print(f"\n打标知识库隶属小组和负责人...")
    for idx in df_a.index:
        level1 = str(df_a.at[idx, '一级问题分类']).strip() if pd.notna(df_a.at[idx, '一级问题分类']) else ''
        if level1:
            team, owner = get_team_owner(level1)
            df_a.at[idx, '知识库隶属小组'] = team
            df_a.at[idx, '知识库维护负责人'] = owner
        else:
            df_a.at[idx, '知识库隶属小组'] = '未分类'
            df_a.at[idx, '知识库维护负责人'] = '未配置'
    
    # 输出（严格按 OUTPUT_COLUMNS 顺序）
    df_a.to_csv(OUTPUT_PATH, index=False, encoding='utf-8-sig')
    print(f"\n{'='*60}")
    print(f"输出完成: {OUTPUT_PATH}")
    print(f"总记录: {len(df_a)}")
    print(f"匹配成功: {total_matched}")
    print(f"未匹配: {total_unmatched}")
    print(f"知识库隶属小组分布:")
    print(df_a['知识库隶属小组'].value_counts().to_string())
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
