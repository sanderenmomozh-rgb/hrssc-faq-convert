# HRSSC FAQ Toolkit

HRSSC（人力资源共享服务中心）FAQ 知识库的标准化生产工具集。覆盖 FAQ 全生命周期：从政策文档自动拆解生成 FAQ（从 0 到 1），到存量 FAQ 分类补齐、月度更新按平台拆分（从 1 到 N）。

## 解决的问题

| 痛点 | 方案 |
|------|------|
| 收到政策通知后手工编写 FAQ，质量不一 | **Skill 3**: LLM 自动拆解 → 人工审核 → 入库 |
| 7,000+ 条存量 FAQ 缺失分类、负责人 | **Skill 1**: 自动匹配 18 个平台分类表补齐 |
| 月度 QA 更新表一行多平台，手工拆分易出错 | **Skill 2**: V5 规则自动展开 + 异常检测 |
| 非技术同事无法使用 Python 脚本 | **前端界面**: 上传文件 → 填参数 → 复制提示词 → 粘贴结果 |

## 项目结构

```
hrssc-faq-toolkit/
├── skills/                       # Skills（可加载到任意 coding agent）
│   ├── hrssc-faq-enrich/         # Skill 1: 存量 FAQ 分类补齐
│   ├── hrssc-faq-convert/        # Skill 2: 月度更新表按平台展开
│   ├── hrssc-faq-decompose/      # Skill 3: 政策文档 LLM 拆解
│   └── hrssc-faq-shared/         # 共享模块（映射规则 · 输出规范 · 工具函数）
│
├── hrssc-faq-frontend/           # 前端界面（纯 HTML/CSS/JS，浏览器即用）
│   ├── index.html
│   ├── css/style.css
│   └── js/app.js
│
├── USER_GUIDE.md                 # 用户操作手册
├── plan_frontend.md              # 前端开发计划
├── PROJECT_BOARD.md              # 项目进度看板
├── requirements.txt              # Python 依赖
├── sync_skills.py                # Skills 同步脚本
└── convert_table_c_v4.py         # Skill 2 根目录副本
```

## 三个 Skill

| | Skill 1: enrich | Skill 2: convert | Skill 3: decompose |
|---|---|---|---|
| **做什么** | 存量 FAQ 分类补齐 | 月度更新按平台展开 | 政策文档 → FAQ |
| **输入** | 已有 FAQ CSV + 分类表 | 结构化 Excel | 非结构化文本 |
| **处理方式** | 规则匹配 | 规则展开 | LLM 理解拆解 |
| **脚本** | `faq_enrich.py` | `convert_table_c.py` | `faq_decompose.py` |
| **前端模式** | Skill 1 Tab | Skill 2 Excel 模式 | Skill 2 文档模式 |

## 快速开始

### 非技术用户

```bash
# 1. 启动前端
cd hrssc-faq-frontend
python -m http.server 8080

# 2. 浏览器打开 http://localhost:8080
# 3. 详见 USER_GUIDE.md
```

### 技术用户

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 设置 LLM API Key（Skill 3 需要）
export ANTHROPIC_API_KEY=sk-ant-...

# 3. 运行 Skill 3 拆解
python skills/hrssc-faq-decompose/scripts/faq_decompose.py \
  -i policy.txt -p "企服大陆,企服香港" -o out.csv
```

### Coding Agent

将 `skills/` 目录同步到 agent 的 skills 目录，然后直接对 agent 说：

> "使用 hrssc-faq-decompose 把这份社保政策拆解为 FAQ，适用平台为企服大陆和企服香港"

## 平台与分类

### 14 个核心平台

远东租赁 · 佰昆健康 · 宏信资产 · 普惠金融 · 柏悦物业 · 企服大陆 · 企服香港 · 海外业务部大陆 · 海外业务部香港 · 管理总部大陆 · 管理总部香港 · 远翼投资 · 远至资本 · 远行基金

### 分类 → 负责人

| 分类 | 小组 | 负责人 |
|------|------|--------|
| 薪酬 | 薪税支持 | SSC薪税组长 |
| 员工关系 | 基础人事 | SSC人事组长 |
| 培训 / 绩效 / 干部管理 / 其他 | 集中运营 | SSC运营组长 |
| 招聘 | 招聘推进 | SSC招聘组长 |

## 输出规范

所有 Skill 统一输出 19 列标准 CSV：

```
一级问题分类, 二级问题分类, 三级问题分类, 四级问题分类,
问题, 答案, 适用平台, 状态, RAG是否需要更新,
chunkid, 知识库更新时间, 知识库隶属小组, 知识库维护负责人,
云文档知识库是否需要更新, 知识库更新类型, 适用人群,
生效日期, 失效日期, 备注
```

## 文档

| 文档 | 说明 |
|------|------|
| [USER_GUIDE.md](USER_GUIDE.md) | 用户操作手册（三个完整场景） |
| [plan_frontend.md](plan_frontend.md) | 前端界面开发计划 |
| [PROJECT_BOARD.md](PROJECT_BOARD.md) | 项目进度看板 |
| `skills/*/SKILL.md` | 各 Skill 技术文档 |

## License

Internal use — HRSSC Team
