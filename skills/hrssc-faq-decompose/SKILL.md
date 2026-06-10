# Skill: hrssc-faq-decompose (HRSSC 政策文档 LLM 拆解为 FAQ)

**触发条件**: 用户需要将非结构化政策文本/SOP/通知等文档拆解为标准 FAQ 格式，按平台拆分输出结构化 CSV 时激活。

**适用场景**:
- 收到一份新的政策通知/社保调整文件，需要转化为知识库 FAQ
- 需要将 SOP 操作手册拆解为分步骤的 QA 对
- 批量处理多个政策文档生成结构化 FAQ

**输入**: 政策文档全文（纯文本） + 适用平台列表
**输出**: 19 列标准 CSV（符合 HRSSC FAQ 知识库规范）

---

## 与已有 Skill 的定位

| Skill | 输入 | 处理 | 输出 |
|-------|------|------|------|
| enrich (1) | 已有 FAQ + 分类表 | 规则匹配 | 补齐分类的 FAQ |
| convert (2) | 已结构的月度更新表 | 规则展开 | 按平台展开的 FAQ |
| **decompose (3)** | **非结构化政策文本** | **LLM 理解拆解** | **从零生成的结构化 FAQ** |

---

## 执行方式

### 方式 A: Python 脚本（直接调用 LLM API）

```bash
cd scripts
pip install anthropic pandas openai

# 从文件读取
python faq_decompose.py --input 社保政策2025.txt \
  --platforms "企服大陆,企服香港,管理总部大陆,管理总部香港" \
  --output 社保FAQ.csv

# 直接传文本
python faq_decompose.py --text "2025年北京社保基数调整为..." \
  --platforms "企服大陆,企服香港" --output out.csv

# 使用 OpenAI 兼容后端
python faq_decompose.py --input policy.txt \
  --platforms "企服大陆,企服香港" \
  --backend openai --model gpt-4o --api-key sk-xxx
```

### 方式 B: 前端界面（推荐给非技术用户）

1. 打开 `hrssc-faq-frontend/index.html`
2. 切换到 **Skill 2: 文档转FAQ** Tab
3. 上传政策文档（.docx / .txt / .md）或粘贴文本
4. 勾选适用平台
5. 点击 **生成执行指令** → 复制提示词
6. 粘贴到任意 LLM（Kimi / Claude / GPT / Qwen 等）
7. LLM 返回 CSV 后粘贴回前端 → 预览 → 下载

### 方式 C: Coding Agent 自动调用

在任意支持 skill 机制的 coding agent 中，告诉 agent：
> "使用 hrssc-faq-decompose skill，将这份社保政策文档拆解为 FAQ，适用平台为企服大陆和企服香港"

Agent 会自动执行 `scripts/faq_decompose.py`。

---

## 拆解逻辑

1. **LLM 理解**: 将全文发送给 LLM，识别所有知识点（条款型/步骤型/对照型/概念型）
2. **按平台拆分**: 如果政策有平台差异 → 每平台独立行；统一适用 → 每平台复制相同答案
3. **自动分类**: 归入薪酬/员工关系/培训/绩效/干部管理/招聘/其他 → 细分二级/三级/四级
4. **结构化补全**: 一级分类 → 隶属小组 → 负责人映射 + 默认值填充
5. **去重输出**: 按 (问题, 适用平台) 去重，19 列 CSV

---

## 分类体系

| 一级分类 | 典型内容 | 隶属小组 | 负责人 |
|---------|---------|---------|--------|
| 薪酬 | 薪资/社保/公积金/个税 | 薪税支持 | SSC薪税组长 |
| 员工关系 | 入离职/合同/证明/档案 | 基础人事 | SSC人事组长 |
| 培训 | 培训/学习/考证 | 集中运营 | SSC运营组长 |
| 绩效 | 绩效/考核 | 集中运营 | SSC运营组长 |
| 干部管理 | 干部任命/晋升 | 集中运营 | SSC运营组长 |
| 招聘 | 招聘/面试/offer | 招聘推进 | SSC招聘组长 |
| 其他 | IT/行政/差旅等 | 集中运营 | SSC运营组长 |

---

## 输出列规范（19 列）

```
一级问题分类, 二级问题分类, 三级问题分类, 四级问题分类,
问题, 答案, 适用平台, 状态, RAG是否需要更新,
chunkid, 知识库更新时间, 知识库隶属小组, 知识库维护负责人,
云文档知识库是否需要更新, 知识库更新类型, 适用人群,
生效日期, 失效日期, 备注
```

默认值: 适用人群=通用, 生效日期=20260401, 失效日期=99991231, 状态=生效, RAG是否需要更新=否

---

## 依赖

- Python 3.8+
- `anthropic` 或 `openai` SDK（根据后端选择）
- `pandas`
- 共享模块: `../hrssc-faq-shared/scripts/faq_shared.py`

## 环境变量

| 变量 | 说明 | 后端 |
|------|------|------|
| `ANTHROPIC_API_KEY` | Anthropic API Key | anthropic |
| `OPENAI_API_KEY` | OpenAI API Key | openai |
| `LLM_API_KEY` | 通用 API Key（fallback） | 全部 |
| `LLM_BASE_URL` | 自定义 API Base URL | 全部 |
