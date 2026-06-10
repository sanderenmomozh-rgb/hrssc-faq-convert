# -*- coding: utf-8 -*-
"""
HRSSC FAQ 共享模块
供 hrssc-faq-enrich、hrssc-faq-convert、hrssc-faq-decompose 共同引用。

路径配置优先级:
  1. 环境变量 HRSSC_DATA_DIR
  2. 默认值: 项目根目录下的 data/ 目录（从本文件位置向上 4 级）

单文件也可独立使用: 不需要整个 skills 目录，直接把 faq_shared.py 放到项目里即可。
"""

import pandas as pd
import os
from pathlib import Path

# ========== 路径配置 ==========
# 数据目录可通过环境变量 HRSSC_DATA_DIR 覆盖
_DATA_DIR = os.environ.get('HRSSC_DATA_DIR', None)
if _DATA_DIR:
    BASE_DIR = _DATA_DIR
else:
    # 默认: 从本文件向上 4 级（skills/hrssc-faq-shared/scripts/ → 项目根目录）
    BASE_DIR = str(Path(__file__).resolve().parent.parent.parent.parent)

TABLE_A_PATH = os.path.join(BASE_DIR, 'A表远东人力咨询服务QA知识库_人力QA知识库_生效数据.csv')
TABLE_B_DIR = os.path.join(BASE_DIR, 'B表QA（按平台拆分）-CSV')
TABLE_C_PATH = os.path.join(BASE_DIR, 'C表_6月QA更新.xlsx')


# ========== Skill 1: 平台映射（表A 适用平台 → B表文件名中的平台名）==========
PLATFORM_MAP = {
    '企服大陆': '企服（大陆）',
    '企服香港': '企服（香港）',
    '佰昆健康': '佰昆',
    '宏信资产': '宏信资产',
    '普惠金融': '普惠金融',
    '柏悦物业': '物业后勤',
    '海外业务部大陆': '海外（大陆）',
    '海外业务部香港': '海外（香港）',
    '管理总部大陆': '宏连（大陆）',
    '管理总部香港': '宏连（香港）',
    '远东租赁': '远东租赁',
    '远翼投资': '远翼',
    '远至资本': '远至资本',
    '远行基金': '远行',
}


# ========== Skill 2: C表关键词 → 表A标准平台名 ==========
PLATFORM_KEYWORD_MAP = {
    '远东租赁': '远东租赁',
    '普惠金融': '普惠金融',
    '宏信资产': '宏信资产',
    '远至资本': '远至资本',
    '远翼投资': '远翼投资',
    '远行基金': '远行基金',
    '海外业务（大陆）': '海外业务部大陆',
    '海外业务（香港）': '海外业务部香港',
    '企业家服务中心（大陆）': '企服大陆',
    '企服中心（大陆）': '企服大陆',
    '企业家服务中心（香港）': '企服香港',
    '企服中心（香港）': '企服香港',
    '宏连投资（大陆）': '管理总部大陆',
    '宏连投资（香港）': '管理总部香港',
    '佰昆健康': '佰昆健康',
    '宏信建发': '宏信建发',
    '健康总部': '宏信健康',
    '健康平台公司': '宏信健康平台公司',
    '成员医院': '宏信健康成员医院',
    '健康（所有）': '宏信健康',
    '物业后勤': '柏悦物业',
}


# ========== Skill 2: 表A平台名 → C表定制答案列名 ==========
PLATFORM_CUSTOM_COL = {
    '普惠金融': '普惠答案',
    '宏信资产': '宏信资产答案',
    '远至资本': '远至资本',
    '海外业务部大陆': '海外业务（大陆）答案',
    '海外业务部香港': '海外业务（香港）答案',
    '企服大陆': '企业家服务中心（大陆）/企服中心',
    '企服香港': '企业家服务中心（香港）/企服中心',
    '管理总部大陆': '宏连投资（大陆）',
    '管理总部香港': '宏连投资（香港）',
    '佰昆健康': '健康总部',
    '柏悦物业': '物业后勤',
}


# ========== 无RAG数据平台（Skill 2 和 Skill 3 共用）==========
NO_RAG_PLATFORMS = {'宏信建发', '宏信健康', '宏信健康平台公司', '宏信健康成员医院'}


# ========== 分类 → 小组 → 负责人 映射 ==========
CATEGORY_TO_TEAM = {
    '薪酬': '薪税支持',
    '员工关系': '基础人事',
    '培训': '集中运营',
    '绩效': '集中运营',
    '干部管理': '集中运营',
    '招聘': '招聘推进',
    '其他': '集中运营',
}

TEAM_TO_OWNER = {
    '基础人事': 'SSC人事组长',
    '招聘推进': 'SSC招聘组长',
    '集中运营': 'SSC运营组长',
    '薪税支持': 'SSC薪税组长',
}


# ========== 默认值 ==========
DEFAULTS = {
    '适用人群': '通用',
    '生效日期': '20260401',
    '失效日期': '99991231',
}


# ========== 标准输出列顺序（全部 Skill 共用）==========
OUTPUT_COLUMNS = [
    '一级问题分类',
    '二级问题分类',
    '三级问题分类',
    '四级问题分类',
    '问题',
    '答案',
    '适用平台',
    '状态',
    'RAG是否需要更新',
    'chunkid',
    '知识库更新时间',
    '知识库隶属小组',
    '知识库维护负责人',
    '云文档知识库是否需要更新',
    '知识库更新类型',
    '适用人群',
    '生效日期',
    '失效日期',
    '备注',
]


# ========== 工具函数 ==========

def load_table_b(platform_name, table_b_dir=None):
    """加载指定平台的B表。

    Args:
        platform_name: B表文件名中的平台名（如 '企服（大陆）'）
        table_b_dir: B表目录路径（默认 TABLE_B_DIR）

    Returns:
        DataFrame | None
    """
    if table_b_dir is None:
        table_b_dir = TABLE_B_DIR
    filename = f'QA（按平台拆分) - {platform_name}.csv'
    filepath = os.path.join(table_b_dir, filename)
    if not os.path.exists(filepath):
        print(f"  [警告] B表不存在: {filepath}")
        return None
    df = pd.read_csv(filepath, low_memory=False)
    df = df.drop_duplicates(subset=['标准问题'], keep='first')
    return df


def build_qa_dict(df_b, include_answer=False):
    """构建标准问题 → 分类字典。

    Args:
        df_b: B表 DataFrame
        include_answer: 是否包含标准答案（跨平台兜底匹配时需要）

    Returns:
        dict: {标准问题: {一级分类, 二级分类, 三级分类, 四级分类, [标准答案]}}
    """
    qa_dict = {}
    for _, row in df_b.iterrows():
        std_q = str(row['标准问题']).strip() if pd.notna(row['标准问题']) else ''
        if not std_q:
            continue
        info = {
            '一级问题分类': str(row.get('一级问题分类', '')) if pd.notna(row.get('一级问题分类')) else '',
            '二级问题分类': str(row.get('二级问题分类', '')) if pd.notna(row.get('二级问题分类')) else '',
            '三级问题分类': str(row.get('三级问题分类', '')) if pd.notna(row.get('三级问题分类')) else '',
            '四级问题分类': str(row.get('四级问题分类', '')) if pd.notna(row.get('四级问题分类')) else '',
        }
        if include_answer:
            ans = row.get('标准答案', '')
            info['标准答案'] = str(ans).strip() if pd.notna(ans) else ''
        qa_dict[std_q] = info
    return qa_dict


def parse_platforms_from_cell(platform_str):
    """从适用平台单元格解析平台列表，支持（所有）自动展开。

    注意: 此函数不过滤无RAG数据平台，过滤由调用方负责。
    """
    if pd.isna(platform_str) or str(platform_str).strip() == '':
        return []

    platforms = []
    parts = [p.strip() for p in str(platform_str).split(',')]

    for part in parts:
        if '（所有）' in part or '(所有)' in part:
            base = part.replace('（所有）', '').replace('(所有)', '')
            if base == '海外业务':
                platforms.extend(['海外业务部大陆', '海外业务部香港'])
            elif base in ['企业家服务中心', '企服中心']:
                platforms.extend(['企服大陆', '企服香港'])
            elif base == '宏连投资':
                platforms.extend(['管理总部大陆', '管理总部香港'])
            elif base == '健康':
                platforms.extend(['宏信健康'])
            else:
                mapped = PLATFORM_KEYWORD_MAP.get(base, base)
                platforms.append(mapped)
        else:
            mapped = PLATFORM_KEYWORD_MAP.get(part, part)
            platforms.append(mapped)

    return list(set(platforms))


def get_answer(row, col_name):
    """获取答案单元格值，自动过滤无效占位符。

    Returns:
        str | None: 有效答案文本，或 None（表示空//不涉及/列不存在）
    """
    if col_name not in row.index:
        return None
    val = row[col_name]
    if pd.isna(val):
        return None
    s = str(val).strip()
    if s in ['', '/', '不涉及']:
        return None
    return s


def get_team_owner(level1):
    """根据一级问题分类获取知识库隶属小组和负责人。

    Returns:
        (team: str, owner: str)
    """
    team = CATEGORY_TO_TEAM.get(level1, '未分类')
    owner = TEAM_TO_OWNER.get(team, '未配置')
    return team, owner
