# -*- coding: utf-8 -*-
"""
FAQ 政策文档 LLM 拆解脚本 (Skill 3: hrssc-faq-decompose)

将非结构化政策文本通过 LLM 自动拆解为标准 FAQ 格式，
按平台拆分，输出 19 列标准 CSV。

支持多种 LLM 后端:
  - anthropic (Claude)
  - openai   (GPT-4o / 阿里通义千问 / DeepSeek 等 OpenAI 兼容接口)
  - 自动检测: 有 ANTHROPIC_API_KEY 用 anthropic，否则尝试 openai

用法:
  python faq_decompose.py --input policy.txt --platforms "A,B,C" --output out.csv
  python faq_decompose.py --text "政策内容..." --platforms "A,B" --backend openai
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

# ---- 引入共享模块 ----
_SHARED_DIR = Path(__file__).resolve().parent.parent.parent / 'hrssc-faq-shared' / 'scripts'
if str(_SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(_SHARED_DIR))

import pandas as pd

try:
    from faq_shared import OUTPUT_COLUMNS, CATEGORY_TO_TEAM, TEAM_TO_OWNER
except ImportError:
    OUTPUT_COLUMNS = [
        '一级问题分类', '二级问题分类', '三级问题分类', '四级问题分类',
        '问题', '答案', '适用平台', '状态', 'RAG是否需要更新',
        'chunkid', '知识库更新时间', '知识库隶属小组', '知识库维护负责人',
        '云文档知识库是否需要更新', '知识库更新类型', '适用人群',
        '生效日期', '失效日期', '备注',
    ]
    CATEGORY_TO_TEAM = {
        '薪酬': '薪税支持', '员工关系': '基础人事', '培训': '集中运营',
        '绩效': '集中运营', '干部管理': '集中运营', '招聘': '招聘推进',
        '其他': '集中运营',
    }
    TEAM_TO_OWNER = {
        '基础人事': 'SSC人事组长', '招聘推进': 'SSC招聘组长',
        '集中运营': 'SSC运营组长', '薪税支持': 'SSC薪税组长',
    }


# ====================================================================
#  LLM 后端抽象层 — 支持多提供商
# ====================================================================

class LLMBackend:
    """LLM 调用抽象基类。"""

    def __init__(self, model, api_key=None, base_url=None):
        self.model = model
        self.api_key = api_key
        self.base_url = base_url

    def chat(self, system_prompt, user_prompt, max_tokens=8192):
        """发送请求，返回 (response_text, usage_dict)。子类必须实现。"""
        raise NotImplementedError


class AnthropicBackend(LLMBackend):
    """Anthropic Claude API 后端。"""

    def __init__(self, model="claude-sonnet-4-6", api_key=None, base_url=None):
        if api_key is None:
            api_key = os.environ.get('ANTHROPIC_API_KEY') or os.environ.get('LLM_API_KEY')
        super().__init__(model, api_key, base_url)

    def chat(self, system_prompt, user_prompt, max_tokens=8192):
        from anthropic import Anthropic
        client = Anthropic(api_key=self.api_key)
        resp = client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        usage = {
            'input_tokens': resp.usage.input_tokens,
            'output_tokens': resp.usage.output_tokens,
        }
        return resp.content[0].text, usage


class OpenAIBackend(LLMBackend):
    """OpenAI 及兼容接口后端（GPT-4o / 通义千问 / DeepSeek / Kimi API 等）。"""

    def __init__(self, model="gpt-4o", api_key=None, base_url=None):
        if api_key is None:
            api_key = (os.environ.get('OPENAI_API_KEY') or
                       os.environ.get('LLM_API_KEY') or
                       os.environ.get('OPENAI_API_KEY'))
        if base_url is None:
            base_url = os.environ.get('LLM_BASE_URL')
        super().__init__(model, api_key, base_url)

    def chat(self, system_prompt, user_prompt, max_tokens=8192):
        from openai import OpenAI
        kwargs = {'api_key': self.api_key}
        if self.base_url:
            kwargs['base_url'] = self.base_url
        client = OpenAI(**kwargs)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        resp = client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.3,
        )
        usage = {
            'input_tokens': resp.usage.prompt_tokens,
            'output_tokens': resp.usage.completion_tokens,
        }
        return resp.choices[0].message.content, usage


def detect_backend(model=None, api_key=None, backend=None):
    """自动检测并创建 LLM 后端实例。

    优先级: 显式 backend 参数 > 环境变量 ANTHROPIC_API_KEY > 默认 openai
    """
    if backend == 'anthropic':
        return AnthropicBackend(
            model=model or 'claude-sonnet-4-6', api_key=api_key)
    elif backend == 'openai':
        return OpenAIBackend(
            model=model or 'gpt-4o', api_key=api_key)
    elif backend:
        raise ValueError(f"不支持的后端: {backend}。可选: anthropic, openai")

    # 自动检测
    if os.environ.get('ANTHROPIC_API_KEY'):
        return AnthropicBackend(
            model=model or 'claude-sonnet-4-6', api_key=api_key)
    if os.environ.get('OPENAI_API_KEY') or os.environ.get('LLM_API_KEY'):
        return OpenAIBackend(
            model=model or 'gpt-4o', api_key=api_key)

    raise ValueError(
        "未找到 API Key。请设置 ANTHROPIC_API_KEY、OPENAI_API_KEY 或 LLM_API_KEY 环境变量，"
        "或通过 --api-key 参数传入。")


# ====================================================================
#  Prompt 构建
# ====================================================================

def build_decompose_prompt(policy_text, platforms, doc_type="政策文件"):
    """构建 FAQ 拆解的 system + user prompt。

    Args:
        policy_text: 政策文档全文
        platforms: 适用平台列表
        doc_type: 文档类型标签

    Returns:
        (system_prompt, user_prompt)
    """
    platform_names = '、'.join(platforms)
    platform_list = '\n'.join([f'  - {p}' for p in platforms])

    system_prompt = """你是一名资深的 HRSSC（人力资源共享服务中心）知识库管理员。
你的任务是将政策文档拆解为标准 FAQ（常见问题）格式。
你的产出将直接进入企业 RAG 知识库供员工查询，请确保：
- 问题从员工视角出发（"我"想知道什么）
- 答案准确、完整，保留原政策中的具体数字和条件
- 不编造任何原文中没有的信息"""

    user_prompt = f"""请将以下{ doc_type }拆解为标准 FAQ 格式。

## 适用平台
{ platform_list }

## 拆解要求

### 1. 知识点识别
仔细阅读全文，识别所有可作为 FAQ 的知识点，按类型拆解：
- **条款型**: 具体政策条款的问答（如"2025年度社保缴纳基数上限是多少？"）
- **步骤型**: 操作流程、办理步骤（如"如何申请社保基数调整？"）
- **对照型**: 不同情况/不同平台下的差异对比（如"北京和香港的公积金比例有何不同？"）
- **概念型**: 名词解释、基本概念（如"什么是社保缴纳基数？"）

### 2. 问题设计
- 使用用户视角的自然语言（模拟员工会怎么提问）
- 一个问题只问一件事，不要复合问题
- 问题简洁明确，控制在 30 字以内为佳

### 3. 答案撰写
- 直接给出答案内容，不要出现"根据政策规定"等引述性文字
- 涉及金额、比例、日期的务必保留精确数字
- 如有条件限制（如"仅限大陆员工"），明确写出
- 政策中不同平台有不同规定时，在答案中体现差异化

### 4. 平台拆分
- 政策区分了不同平台规则 → 每个平台单独一行，答案体现差异
- 政策对所有平台统一 → 每个平台一行，答案相同
- 每条 FAQ 的"适用平台"字段填写单个平台名（{ platform_names }之一）

### 5. 分类归入

| 一级分类 | 典型内容范围 |
|---------|-------------|
| 薪酬 | 薪资发放、社保缴纳、公积金、个税、补贴津贴 |
| 员工关系 | 入离职手续、劳动合同、在职证明、人事档案 |
| 培训 | 培训报名、学习平台、证书认证、学分 |
| 绩效 | 绩效考核、目标设定、评估流程 |
| 干部管理 | 干部任命、晋升考核、干部档案 |
| 招聘 | 岗位发布、面试安排、offer发放 |
| 其他 | 无法归入以上分类的（IT支持、行政、差旅等） |

确定一级分类后，给出合理的二级、三级、四级细分。
例如: 薪酬 → 社保 → 养老保险 → 缴费基数

### 6. 覆盖检查
拆解完成后自查：原文中每一个可量化的政策条款（含数字、比例、日期、条件的）
是否都至少产生了 1 条 FAQ？

## 输出格式

严格按以下 JSON 格式输出，**不要包含任何其他文字、解释或 markdown 标记**:

```json
{{
  "faqs": [
    {{
      "一级问题分类": "薪酬",
      "二级问题分类": "社保",
      "三级问题分类": "养老保险",
      "四级问题分类": "缴费基数",
      "问题": "2025年度北京地区养老保险缴费基数上限是多少？",
      "答案": "2025年度北京地区企业职工养老保险缴费基数上限为35283元/月。",
      "适用平台": "企服大陆",
      "备注": ""
    }}
  ]
}}
```

**重要**:
- `问题` 和 `答案` 字段不能为空
- `适用平台` 必须是: { platform_names } 之一
- 每个平台 × 每个知识点 = 一条独立记录
- JSON 必须合法，可被 Python json.loads() 直接解析

## 政策文档全文

{ policy_text }"""

    return system_prompt, user_prompt


# ====================================================================
#  LLM 响应解析
# ====================================================================

def parse_llm_response(response_text):
    """解析 LLM 返回文本，提取 FAQ JSON 列表。多层容错。"""
    text = response_text.strip()

    # 去除 markdown 代码块包裹
    for prefix in ['```json', '```']:
        if text.startswith(prefix):
            text = text[len(prefix):]
            if text.endswith('```'):
                text = text[:-3]
            text = text.strip()
            break

    # 尝试 1: 直接 JSON 解析
    try:
        data = json.loads(text)
        return data.get('faqs', [])
    except json.JSONDecodeError:
        pass

    # 尝试 2: 正则定位含 "faqs" 键的完整 JSON 对象
    match = re.search(r'\{\s*"faqs"\s*:\s*\[', text)
    if match:
        start = match.start()
        depth = 0
        end = start
        for i, ch in enumerate(text[start:], start):
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if end > start:
            try:
                data = json.loads(text[start:end])
                return data.get('faqs', [])
            except json.JSONDecodeError:
                pass

    # 尝试 3: 查找任何 JSON 数组（最后手段）
    arr_match = re.search(r'\[\s*\{.*\}\s*\]', text, re.DOTALL)
    if arr_match:
        try:
            data = json.loads(arr_match.group())
            if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                return data
        except json.JSONDecodeError:
            pass

    return []


# ====================================================================
#  记录补全与校验
# ====================================================================

def enrich_faq_record(record, defaults=None):
    """将 LLM 返回字段补全为 19 列标准格式。

    自动处理:
    - 默认值填充（适用人群/生效日期/失效日期/状态等）
    - 一级分类 → 隶属小组 → 负责人映射
    """
    if defaults is None:
        defaults = {}

    all_defaults = {
        '状态': '生效',
        'RAG是否需要更新': '否',
        'chunkid': '',
        '知识库更新时间': '',
        '云文档知识库是否需要更新': '',
        '知识库更新类型': '',
        '备注': '',
        '适用人群': '通用',
        '生效日期': '20260401',
        '失效日期': '99991231',
        **defaults,
    }

    full_record = {col: '' for col in OUTPUT_COLUMNS}
    for key, val in all_defaults.items():
        if key in full_record:
            full_record[key] = val
    for key, val in record.items():
        if key in full_record:
            full_record[key] = str(val).strip() if val else ''

    # 分类 → 小组 → 负责人
    level1 = full_record.get('一级问题分类', '').strip()
    team = CATEGORY_TO_TEAM.get(level1, '未分类' if level1 else '')
    owner = TEAM_TO_OWNER.get(team, '未配置' if team else '')
    full_record['知识库隶属小组'] = team
    full_record['知识库维护负责人'] = owner

    return full_record


def validate_faq_records(records, valid_platforms):
    """校验 FAQ 记录: 必填字段检查 + 平台名模糊匹配纠错。

    Returns:
        (valid_records, warnings)
    """
    valid = []
    warnings = []

    for i, rec in enumerate(records):
        question = (rec.get('问题') or '').strip()
        answer = (rec.get('答案') or '').strip()
        platform = (rec.get('适用平台') or '').strip()

        if not question:
            warnings.append(f"第 {i+1} 条: 问题为空，已跳过")
            continue
        if not answer:
            warnings.append(f"第 {i+1} 条「{question[:30]}」: 答案为空，已跳过")
            continue
        if not platform:
            warnings.append(f"第 {i+1} 条「{question[:30]}」: 适用平台为空，已跳过")
            continue

        # 平台名模糊匹配纠错
        if platform not in valid_platforms:
            matched = None
            plat_lower = platform.lower().replace(' ', '')
            for vp in valid_platforms:
                vp_lower = vp.lower().replace(' ', '')
                if vp_lower in plat_lower or plat_lower in vp_lower:
                    matched = vp
                    break
            if matched:
                rec['适用平台'] = matched
                warnings.append(
                    f"第 {i+1} 条: 平台名已自动修正 '{platform}' → '{matched}'")
            else:
                warnings.append(
                    f"第 {i+1} 条「{question[:30]}」: 平台名 '{platform}' "
                    f"不在列表中 ({valid_platforms})，已跳过")
                continue

        valid.append(rec)

    return valid, warnings


# ====================================================================
#  主入口
# ====================================================================

def decompose_policy(
    policy_text,
    platforms,
    output_path=None,
    doc_type="政策文件",
    backend="auto",
    model=None,
    api_key=None,
    base_url=None,
    effective_date=None,
    audience=None,
    verbose=True,
):
    """将政策文本拆解为按平台拆分的标准 FAQ CSV（Skill 3 核心函数）。

    Args:
        policy_text:   政策文档全文
        platforms:     适用平台列表
        output_path:   输出 CSV 路径（可选）
        doc_type:      文档类型标签
        backend:       LLM 后端: "anthropic" | "openai" | "auto"
        model:         模型 ID（默认根据后端自动选择）
        api_key:       API Key（默认读环境变量）
        base_url:      自定义 API Base URL
        effective_date: 生效日期
        audience:      适用人群
        verbose:       是否打印详细日志

    Returns:
        pd.DataFrame | None
    """
    # 参数校验
    if not policy_text or not policy_text.strip():
        raise ValueError("policy_text 不能为空")
    if not platforms:
        raise ValueError("platforms 不能为空")

    policy_text = policy_text.strip()
    platforms = list(dict.fromkeys(platforms))  # 去重保序

    custom_defaults = {}
    if effective_date:
        custom_defaults['生效日期'] = effective_date
    if audience:
        custom_defaults['适用人群'] = audience

    # 创建 LLM 后端
    llm = detect_backend(model=model, api_key=api_key, backend=backend)

    if verbose:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 开始 FAQ 拆解")
        print(f"  后端: {llm.__class__.__name__} | 模型: {llm.model}")
        print(f"  文档长度: {len(policy_text)} 字符")
        print(f"  适用平台: {platforms}")

    # 构建 prompt 并调用
    system_prompt, user_prompt = build_decompose_prompt(policy_text, platforms, doc_type)

    response_text, usage = llm.chat(system_prompt, user_prompt)

    if verbose:
        print(f"  LLM 响应长度: {len(response_text)} 字符")
        print(f"  Token: 输入 {usage.get('input_tokens','?')} + 输出 {usage.get('output_tokens','?')}")

    # 解析
    faqs = parse_llm_response(response_text)
    if not faqs:
        if verbose:
            print("⚠️ LLM 未返回有效 FAQ JSON，原始响应前 500 字符:")
            print(response_text[:500])
        return None
    if verbose:
        print(f"  LLM 返回 {len(faqs)} 条 FAQ（校验前）")

    # 补全与校验
    records = [enrich_faq_record(faq, custom_defaults) for faq in faqs]
    records, warnings = validate_faq_records(records, platforms)

    for w in warnings:
        if verbose:
            print(f"  ⚠ {w}")

    if not records:
        if verbose:
            print("❌ 校验后无有效记录")
        return None
    if verbose:
        print(f"  校验后有效: {len(records)} 条")

    # DataFrame
    df = pd.DataFrame(records)
    df = df[[col for col in OUTPUT_COLUMNS if col in df.columns]]

    # 去重
    before = len(df)
    df = df.drop_duplicates(subset=['问题', '适用平台'], keep='first')
    if verbose and before != len(df):
        print(f"  去重: {before} → {len(df)} 条")

    # 输出
    if output_path:
        df.to_csv(output_path, index=False, encoding='utf-8-sig')
        if verbose:
            print(f"\n✅ 输出: {output_path}")
            print(f"   总行数: {len(df)}")
            for plat, count in df['适用平台'].value_counts().items():
                print(f"     - {plat}: {count} 条")

    return df


# ====================================================================
#  CLI
# ====================================================================

def main():
    parser = argparse.ArgumentParser(
        description='HRSSC FAQ 政策文档 LLM 拆解 (Skill 3)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从文件读取 (自动检测后端)
  python faq_decompose.py -i 社保政策.txt -p "企服大陆,企服香港" -o out.csv

  # 直接传文本
  python faq_decompose.py -t "2025年社保基数..." -p "企服大陆" -o out.csv

  # 指定 OpenAI 后端 (GPT-4o / 通义千问 / DeepSeek 等)
  python faq_decompose.py -i policy.txt -p "A,B" --backend openai --model gpt-4o

  # 自定义 API 地址 (如阿里云百炼)
  python faq_decompose.py -i policy.txt -p "A,B" --backend openai \\
      --model qwen-plus --base-url https://dashscope.aliyuncs.com/compatible-mode/v1
        """)

    inp = parser.add_mutually_exclusive_group(required=True)
    inp.add_argument('--input', '-i', type=str, help='政策文档文件路径 (.txt/.md)')
    inp.add_argument('--text', '-t', type=str, help='直接输入政策文本')

    parser.add_argument('--platforms', '-p', type=str, required=True,
                        help='适用平台，逗号分隔')
    parser.add_argument('--output', '-o', type=str, default=None,
                        help='输出 CSV 路径')
    parser.add_argument('--doc-type', '-d', type=str, default='政策文件',
                        choices=['政策文件', 'SOP', '系统手册', '迭代说明', '综合通知'])
    parser.add_argument('--backend', '-b', type=str, default='auto',
                        choices=['auto', 'anthropic', 'openai'],
                        help='LLM 后端 (默认: auto)')
    parser.add_argument('--model', '-m', type=str, default=None,
                        help='模型 ID (默认根据后端自动选择)')
    parser.add_argument('--api-key', type=str, default=None,
                        help='API Key (默认读环境变量)')
    parser.add_argument('--base-url', type=str, default=None,
                        help='自定义 API Base URL')
    parser.add_argument('--effective-date', type=str, default=None)
    parser.add_argument('--audience', type=str, default=None)

    args = parser.parse_args()

    # 读取输入
    if args.input:
        p = Path(args.input)
        if not p.exists():
            print(f"❌ 文件不存在: {args.input}")
            sys.exit(1)
        policy_text = p.read_text(encoding='utf-8')
        if args.output is None:
            args.output = str(p.parent / f"{p.stem}_已拆解.csv")
    else:
        policy_text = args.text
        if args.output is None:
            args.output = f"FAQ_已拆解_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    platforms = [x.strip() for x in args.platforms.split(',') if x.strip()]
    if not platforms:
        print("❌ --platforms 不能为空")
        sys.exit(1)

    try:
        df = decompose_policy(
            policy_text=policy_text,
            platforms=platforms,
            output_path=args.output,
            doc_type=args.doc_type,
            backend=args.backend,
            model=args.model,
            api_key=args.api_key,
            base_url=args.base_url,
            effective_date=args.effective_date,
            audience=args.audience,
        )
        if df is None:
            print("\n❌ 拆解失败，未能生成有效 FAQ")
            sys.exit(1)
    except ValueError as e:
        print(f"❌ 参数错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 执行错误: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
