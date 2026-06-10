/**
 * HRSSC FAQ 前端工具 - 主逻辑
 * 纯前端运行，无后端依赖
 */

// ===== Utility =====
const $ = sel => document.querySelector(sel);
const $$ = sel => document.querySelectorAll(sel);

function copyToClipboard(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
        return navigator.clipboard.writeText(text);
    }
    // Fallback
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    document.body.removeChild(ta);
    return Promise.resolve();
}

function downloadFile(content, filename, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

function formatDate(d) {
    if (!d) return '';
    const date = new Date(d);
    if (isNaN(date)) return d;
    const y = date.getFullYear();
    const m = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    return `${y}${m}${day}`;
}

// ===== Tab Switching =====
$$('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        $$('.tab-btn').forEach(b => b.classList.remove('active'));
        $$('.panel').forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        $(`#${btn.dataset.tab}-panel`).classList.add('active');
    });
});

// =================================================================
//  Skill 2: 文档转 FAQ
// =================================================================

// --- 文件上传 ---
const s2UploadArea = $('#s2-upload-area');
const s2FileInput = $('#s2-file-input');
const s2FileInfo = $('#s2-file-info');
const s2TextInput = $('#s2-text-input');
let s2FileContent = '';
let s2FileExt = '';  // 'docx' | 'xlsx' | 'txt' | 'md'

s2UploadArea.addEventListener('click', () => s2FileInput.click());
s2UploadArea.addEventListener('dragover', e => {
    e.preventDefault();
    s2UploadArea.classList.add('dragover');
});
s2UploadArea.addEventListener('dragleave', () => s2UploadArea.classList.remove('dragover'));
s2UploadArea.addEventListener('drop', e => {
    e.preventDefault();
    s2UploadArea.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length) handleS2File(files[0]);
});
s2FileInput.addEventListener('change', e => {
    if (e.target.files.length) handleS2File(e.target.files[0]);
});

async function handleS2File(file) {
    s2FileInfo.classList.remove('hidden');
    s2FileInfo.innerHTML = `<span>📄 ${file.name} (${(file.size / 1024).toFixed(1)} KB)</span>
        <span class="remove-file" title="移除">✕</span>`;
    s2FileInfo.querySelector('.remove-file').addEventListener('click', () => {
        s2FileContent = '';
        s2FileInfo.classList.add('hidden');
        s2FileInput.value = '';
    });

    const ext = file.name.split('.').pop().toLowerCase();
    s2FileExt = ext;  // 记录文件类型，生成提示词时使用
    try {
        if (ext === 'docx') {
            const arr = await file.arrayBuffer();
            const result = await mammoth.extractRawText({ arrayBuffer: arr });
            s2FileContent = result.value;
            s2TextInput.value = s2FileContent;
        } else if (ext === 'xlsx' || ext === 'xls') {
            const arr = await file.arrayBuffer();
            const workbook = XLSX.read(arr, { type: 'array' });
            const firstSheet = workbook.Sheets[workbook.SheetNames[0]];
            
            // 先读取为 JSON 做清洗（过滤空行）
            const rows = XLSX.utils.sheet_to_json(firstSheet, { header: 1, defval: '' });
            const cleanRows = rows.filter(row => row.some(cell => String(cell).trim() !== ''));
            const cleanSheet = XLSX.utils.aoa_to_sheet(cleanRows);
            
            // s2FileContent 只保存干净的 CSV（用于提示词）
            s2FileContent = XLSX.utils.sheet_to_csv(cleanSheet);
            // s2TextInput 显示带元数据的预览（仅用户查看）
            s2TextInput.value = `[已加载 Excel 文件：${file.name}，共 ${workbook.SheetNames[0]} 工作表，有效数据 ${cleanRows.length - 1} 行]\n\n${s2FileContent.substring(0, 5000)}${s2FileContent.length > 5000 ? '\n\n...（内容已截断，完整数据将在提示词中发送）' : ''}`;
            
            // 自动识别 Excel 中的适用平台
            autoDetectPlatformsFromExcel(firstSheet);
            
            s2FileInfo.innerHTML += ' <span style="color:#27ae60">（Excel 已解析，已自动识别适用平台）</span>';
        } else if (ext === 'txt' || ext === 'md') {
            s2FileContent = await file.text();
            s2TextInput.value = s2FileContent;
        } else {
            s2FileInfo.innerHTML += ' <span style="color:#c62828">（不支持的格式，请手动粘贴文本）</span>';
        }
    } catch (err) {
        alert('文件解析失败：' + err.message);
    }
}

// Excel 中的平台关键词 → 前端复选框值映射
const EXCEL_PLATFORM_MAP = {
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
    '宏信建发': '宏信建发',
    '佰昆健康': '佰昆健康',
    '健康总部': '宏信健康',
    '健康平台公司': '宏信健康平台公司',
    '成员医院': '宏信健康成员医院',
    '健康（所有）': '宏信健康',
    '物业后勤': '柏悦物业',
};

function parsePlatformsFromExcelCell(cellValue) {
    if (!cellValue) return [];
    const text = String(cellValue).trim();
    if (!text) return [];
    
    const platforms = [];
    const parts = text.split(',').map(p => p.trim()).filter(p => p);
    
    for (const part of parts) {
        if (part.includes('（所有）') || part.includes('(所有)')) {
            const base = part.replace('（所有）', '').replace('(所有)', '').trim();
            if (base === '海外业务') {
                platforms.push('海外业务部大陆', '海外业务部香港');
            } else if (base === '企业家服务中心' || base === '企服中心') {
                platforms.push('企服大陆', '企服香港');
            } else if (base === '宏连投资') {
                platforms.push('管理总部大陆', '管理总部香港');
            } else if (base === '健康') {
                platforms.push('宏信健康');
            } else {
                const mapped = EXCEL_PLATFORM_MAP[base] || base;
                if (mapped) platforms.push(mapped);
            }
        } else {
            const mapped = EXCEL_PLATFORM_MAP[part] || part;
            if (mapped) platforms.push(mapped);
        }
    }
    // 过滤掉不需要拆分的平台（无RAG数据）
    const FILTERED_PLATFORMS = ['宏信建发', '宏信健康', '宏信健康平台公司', '宏信健康成员医院'];  // 无RAG数据的平台
    return [...new Set(platforms)].filter(p => !FILTERED_PLATFORMS.includes(p));
}

function autoDetectPlatformsFromExcel(sheet) {
    // 读取为 JSON（第一行作为表头）
    const rows = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '' });
    if (rows.length < 1) return;
    
    const headers = rows[0].map(h => String(h).trim());
    const platformColIdx = headers.indexOf('适用平台');
    if (platformColIdx === -1) return; // 没有适用平台列，不自动识别
    
    const allPlatforms = new Set();
    for (let i = 1; i < rows.length; i++) {
        const cellValue = rows[i][platformColIdx];
        const platforms = parsePlatformsFromExcelCell(cellValue);
        platforms.forEach(p => allPlatforms.add(p));
    }
    
    const detected = Array.from(allPlatforms).filter(p => p);
    if (detected.length === 0) return;
    
    // 自动勾选对应平台
    $$('#s2-platforms input').forEach(cb => {
        cb.checked = detected.includes(cb.value);
    });
    
    // 显示识别结果
    const checkboxes = $('#s2-platforms');
    let infoEl = checkboxes.parentElement.querySelector('.platform-auto-info');
    if (!infoEl) {
        infoEl = document.createElement('div');
        infoEl.className = 'platform-auto-info';
        infoEl.style.cssText = 'margin-top:8px;padding:8px 10px;background:#e8f5e9;border-radius:4px;font-size:12px;color:#2e7d32;';
        checkboxes.parentElement.insertBefore(infoEl, checkboxes.nextSibling);
    }
    infoEl.textContent = `✅ 已从Excel自动识别适用平台：${detected.join('、')}（可手动调整）`;
}

// --- 平台多选 ---
$('#s2-select-all').addEventListener('click', () => {
    $$('#s2-platforms input').forEach(cb => cb.checked = true);
});
$('#s2-clear-all').addEventListener('click', () => {
    $$('#s2-platforms input').forEach(cb => cb.checked = false);
});

// --- 生效日期默认今天 ---
$('#s2-effective-date').valueAsDate = new Date();

// --- 提示词生成 ---
let s2PromptText = '';

function buildS2Prompt() {
    // Excel模式：使用干净的 s2FileContent；文档模式：使用文本框内容
    const isExcelMode = s2FileExt === 'xlsx' || s2FileExt === 'xls';
    const docText = (isExcelMode ? s2FileContent.trim() : s2TextInput.value.trim()) || '';
    if (!docText) {
        alert('请先上传文件或粘贴文档内容');
        return null;
    }

    const docType = $('#s2-doc-type').value;
    const audience = $('#s2-audience').value;
    const platforms = Array.from($$('#s2-platforms input:checked')).map(cb => cb.value);
    
    // Excel表C模式：适用平台从Excel中自动识别，不需要强制勾选
    if (!isExcelMode && platforms.length === 0) {
        alert('请至少选择一个适用平台');
        return null;
    }
    
    const owner = $('#s2-owner').value;
    const effDate = $('#s2-effective-date').value;
    const effDateStr = effDate ? formatDate(effDate) : formatDate(new Date());
    const status = $('#s2-status').value;
    const expireDate = $('#s2-expire-date').value || '99991231';
    const ragUpdate = $('#s2-rag-update').value;
    const docUpdate = $('#s2-doc-update').value;
    const updateType = $('#s2-update-type').value;
    const updateTypeLine = updateType
        ? `知识库更新类型统一填写为"${updateType}"`
        : '知识库更新类型列留空（待人工确认后填写）';

    const ownerLine = owner ? `知识库负责人：${owner}` : '知识库负责人：请根据一级分类自动推断';

    // 构建通用提示词（不依赖特定 LLM 的 Skill 能力）
    if (s2FileExt === 'xlsx' || s2FileExt === 'xls') {
        // 表C（月度QA更新Excel）通用转换模式
        s2PromptText = `你是一名 HRSSC 知识库管理员。请将以下月度 QA 更新数据转换为标准 FAQ 格式。

【平台名称标准化映射】
输入数据中的适用平台可能使用以下名称，请统一转换为右侧的标准平台名：
- 远东租赁 → 远东租赁
- 普惠金融 → 普惠金融
- 宏信资产 → 宏信资产
- 远至资本 → 远至资本
- 远翼投资 → 远翼投资
- 远行基金 → 远行基金
- 海外业务（大陆）→ 海外业务部大陆
- 海外业务（香港）→ 海外业务部香港
- 企业家服务中心（大陆）/企服中心（大陆）→ 企服大陆
- 企业家服务中心（香港）/企服中心（香港）→ 企服香港
- 宏连投资（大陆）→ 管理总部大陆
- 宏连投资（香港）→ 管理总部香港
- 物业后勤 → 柏悦物业
- 宏信建发：无RAG数据，不需要拆分输出，直接过滤

【（所有）展开规则】
适用平台中出现"（所有）"时，按以下规则展开为多平台：
- 海外业务（所有）→ 海外业务部大陆, 海外业务部香港
- 企业家服务中心（所有）/企服中心（所有）→ 企服大陆, 企服香港
- 宏连投资（所有）→ 管理总部大陆, 管理总部香港
- 健康（所有）→ 宏信健康（宏信健康系列无RAG数据，不需要拆分输出）

【定制答案列名映射】
标准平台名对应的 CSV 列名如下：
- 普惠金融 → 普惠答案
- 宏信资产 → 宏信资产答案
- 远至资本 → 远至资本
- 海外业务部大陆 → 海外业务（大陆）答案
- 海外业务部香港 → 海外业务（香港）答案
- 企服大陆 → 企业家服务中心（大陆）/企服中心
- 企服香港 → 企业家服务中心（香港）/企服中心
- 管理总部大陆 → 宏连投资（大陆）
- 管理总部香港 → 宏连投资（香港）
- 佰昆健康 → 健康总部
- 柏悦物业 → 物业后勤
- 宏信建发、宏信健康系列：无RAG数据，不需要拆分输出，直接过滤
- 远东租赁/远翼投资/远行基金 → 标准答案

【核心拆解逻辑】
第一步：从"适用平台"列中确定所有"主平台"（展开"（所有）"后的具体平台名单）。主平台必须与标准答案一一对应输出。
第二步：对每个主平台，无论其定制答案列显示什么（即使显示"/"或"不涉及"），都输出一行：答案=标准答案，问题=标准问题。
第三步：检查所有非主平台（不在适用平台列中的平台）的定制答案列：
   - 定制答案有实质内容（非空、非"/"、非"不涉及"）：补充输出一行，答案=该定制答案
   - 定制答案="不涉及"：跳过，不输出
   - 定制答案="/"：【数据异常】不要兜底为标准答案。在返回结果的最前面，列出所有异常数据的清单（格式：第X行 - 平台Y - 问题Z - 异常：适用平台未列出但答案列为"/"），便于人工核查。

【重要】
- 主平台与标准答案严格一一对应，主平台的定制答案列内容不影响输出（只看标准答案）
- 非主平台的"/"绝对不允许兜底为标准答案
- 答案列中绝对不允许输出"不涉及"

【示例1：正常补充】
原始数据：适用平台=海外业务部大陆，海外业务（大陆）答案="/"，海外业务（香港）答案="入职流程A"，标准答案="通用流程B"
处理结果：
1. 海外业务部大陆（主平台）：答案="通用流程B"（标准答案，定制答案"/"不影响）
2. 海外业务部香港（非主平台）：定制答案="入职流程A"（有效）→ 补充输出，答案="入职流程A"

【示例2：数据异常】
原始数据：适用平台=海外业务部大陆，海外业务（香港）答案="/"，标准答案="通用流程B"
处理结果：
1. 海外业务部大陆（主平台）：答案="通用流程B"
2. 海外业务部香港（非主平台）：定制答案="/" → 【数据异常】，不输出。在异常清单中标注：第X行 - 海外业务部香港 - 异常：适用平台未列出但答案列为"/"

【示例3：不涉及跳过】
原始数据：适用平台=海外业务部大陆，海外业务（香港）答案="不涉及"，标准答案="通用流程B"
处理结果：
1. 海外业务部大陆（主平台）：答案="通用流程B"
2. 海外业务部香港（非主平台）：定制答案="不涉及" → 跳过，不输出

【输出要求】
1. 每行原始数据按平台展开为多行（一行一个平台）
2. 输出格式：CSV（逗号分隔，首行为表头，内容用双引号包裹）
3. 输出列严格按以下顺序（19列）：
   一级问题分类,二级问题分类,三级问题分类,四级问题分类,问题,答案,适用平台,状态,RAG是否需要更新,chunkid,知识库更新时间,知识库隶属小组,知识库维护负责人,云文档知识库是否需要更新,知识库更新类型,适用人群,生效日期,失效日期,备注
4. ${updateTypeLine}
5. 按以下默认值填充：状态=${status}，RAG是否需要更新=${ragUpdate}，适用人群=${audience}，生效日期=${effDateStr}，失效日期=${expireDate}，云文档知识库是否需要更新列留空
6. 一级问题分类、二级问题分类、三级问题分类、四级问题分类保留原值

【输入数据（CSV格式）】
${docText}`;
    } else {
        // ================================================================
        // 政策文档 LLM 拆解模式（Skill 3: hrssc-faq-decompose）
        // 将非结构化政策文本拆解为标准 FAQ，按平台拆分
        // ================================================================
        const platformNames = platforms.join('、');
        const platformListStr = platforms.map(p => `  - ${p}`).join('\n');

        s2PromptText = `你是一名资深的 HRSSC（人力资源共享服务中心）知识库管理员。请将以下${docType}拆解为标准 FAQ 格式。

## 适用平台
${platformListStr}

## 拆解要求

### 1. 知识点识别
仔细阅读全文，识别所有可作为 FAQ 的知识点，按类型拆解：
- **条款型**: 具体政策条款的问答（如"2025年度社保缴纳基数上限是多少？"）
- **步骤型**: 操作流程、办理步骤（如"如何申请社保基数调整？"）
- **对照型**: 不同情况/不同平台下的差异对比（如"北京和香港的公积金比例有何不同？"）
- **概念型**: 名词解释、基本概念（如"什么是社保缴纳基数？"）

### 2. 问题设计
- 从员工视角出发（"我"想知道什么）
- 一个问题只问一件事，不要复合问题
- 问题简洁明确，控制在 30 字以内为佳
- 对于同一知识点，可以从不同角度拆成多个 FAQ

### 3. 答案撰写
- 直接给出答案内容，不要出现"根据政策规定"等引述性文字
- 涉及金额、比例、日期的务必保留精确数字
- 如有条件限制（如"仅限大陆员工"），明确写出
- 政策中不同平台有不同规定时，在答案中体现差异化

### 4. 平台拆分规则
- 政策区分了不同平台规则 → 每个平台单独一行，答案体现差异
- 政策对所有平台统一 → 每个平台一行，答案相同
- 每条 FAQ 的"适用平台"字段填写单个平台名（${platformNames}之一）

### 5. 分类体系
请根据内容自动归入以下一级分类：

| 一级分类 | 典型内容范围 | 隶属小组 | 负责人 |
|---------|-------------|---------|--------|
| 薪酬 | 薪资发放、社保缴纳、公积金、个税、补贴津贴 | 薪税支持 | SSC薪税组长 |
| 员工关系 | 入离职手续、劳动合同、在职证明、人事档案 | 基础人事 | SSC人事组长 |
| 培训 | 培训报名、学习平台、证书认证、学分 | 集中运营 | SSC运营组长 |
| 绩效 | 绩效考核、目标设定、评估流程 | 集中运营 | SSC运营组长 |
| 干部管理 | 干部任命、晋升考核、干部档案 | 集中运营 | SSC运营组长 |
| 招聘 | 岗位发布、面试安排、offer发放 | 招聘推进 | SSC招聘组长 |
| 其他 | 无法归入以上分类的（IT支持、行政、差旅等） | 集中运营 | SSC运营组长 |

确定一级分类后，给出合理的二级、三级、四级细分。
例如: 薪酬 → 社保 → 养老保险 → 缴费基数

### 6. 覆盖检查
拆解完成后请自查：原文中每一个可量化的政策条款（含数字、比例、日期、条件的）是否都至少产生了 1 条 FAQ？

## 输出格式

严格按以下 JSON 格式输出（**不要包含任何其他文字、解释或 markdown 标记**）：

\`\`\`json
{
  "faqs": [
    {
      "一级问题分类": "薪酬",
      "二级问题分类": "社保",
      "三级问题分类": "养老保险",
      "四级问题分类": "缴费基数",
      "问题": "2025年度北京地区养老保险缴费基数上限是多少？",
      "答案": "2025年度北京地区企业职工养老保险缴费基数上限为35283元/月。",
      "适用平台": "企服大陆",
      "备注": ""
    }
  ]
}
\`\`\`

**重要**:
- 每条记录中，\`问题\` 和 \`答案\` 字段不能为空
- \`适用平台\` 必须是以下之一: ${platformNames}
- 每个平台 × 每个知识点 = 一条独立记录
- 涉及金额/比例/日期务必保留精确数字，不要四舍五入
- JSON 必须合法有效

【参数配置】
文档类型：${docType}
适用对象：${audience}
${ownerLine}
生效日期：${effDateStr}
状态：${status}
RAG是否需要更新：${ragUpdate}
失效日期：${expireDate}

## ${docType}全文

${docText}`;
    }

    return s2PromptText;
}

$('#s2-gen-prompt').addEventListener('click', () => {
    const prompt = buildS2Prompt();
    if (!prompt) return;
    $('#s2-prompt-preview').textContent = prompt;
    $('#s2-copy-prompt').disabled = false;
});

$('#s2-copy-prompt').addEventListener('click', () => {
    if (!s2PromptText) return;
    copyToClipboard(s2PromptText)
        .then(() => {
            const btn = $('#s2-copy-prompt');
            const old = btn.textContent;
            btn.textContent = '✅ 已复制';
            setTimeout(() => btn.textContent = old, 1500);
        })
        .catch(() => alert('复制失败，请手动复制'));
});

// --- 结果解析与表格渲染 ---
let s2TableData = [];
let s2TableHeaders = [];

function parseCSV(text) {
    // 解析简单 CSV（支持引号内逗号）
    const lines = text.split('\n').filter(l => l.trim());
    if (lines.length < 2) return null;
    
    function parseLine(line) {
        const cells = [];
        let cell = '';
        let inQuotes = false;
        for (let i = 0; i < line.length; i++) {
            const ch = line[i];
            if (ch === '"' && line[i+1] === '"') {
                cell += '"';
                i++;
            } else if (ch === '"') {
                inQuotes = !inQuotes;
            } else if (ch === ',' && !inQuotes) {
                cells.push(cell.trim());
                cell = '';
            } else {
                cell += ch;
            }
        }
        cells.push(cell.trim());
        return cells;
    }
    
    const headers = parseLine(lines[0]);
    const rows = lines.slice(1).map(parseLine);
    const validRows = rows.filter(row => row.some(c => c));
    if (validRows.length === 0) return null;
    return { headers, rows };
}

function parseJsonFAQ(text) {
    // 解析 LLM 返回的 JSON FAQ 格式（Skill 3 输出格式）
    // 支持: {"faqs": [{...}, ...]} 或直接数组 [{...}, ...]
    let jsonStr = text.trim();

    // 去除 markdown 代码块包裹
    if (jsonStr.startsWith('```json')) {
        jsonStr = jsonStr.slice(7);
        if (jsonStr.endsWith('```')) jsonStr = jsonStr.slice(0, -3);
    } else if (jsonStr.startsWith('```')) {
        jsonStr = jsonStr.slice(3);
        if (jsonStr.endsWith('```')) jsonStr = jsonStr.slice(0, -3);
    }
    jsonStr = jsonStr.trim();

    try {
        let faqs = null;
        const parsed = JSON.parse(jsonStr);
        if (parsed.faqs && Array.isArray(parsed.faqs)) {
            faqs = parsed.faqs;
        } else if (Array.isArray(parsed) && parsed.length > 0 && typeof parsed[0] === 'object') {
            faqs = parsed;
        }
        if (!faqs) return null;

        // 提取表头（从第一条 FAQ 的 keys）
        const headers = Object.keys(faqs[0]);
        const rows = faqs.map(f => headers.map(h => String(f[h] ?? '')));
        return { headers, rows };
    } catch (e) {
        return null;
    }
}

function parseMarkdownTable(md) {
    // 提取表格部分（| ... | ... |）
    const lines = md.split('\n').map(l => l.trim()).filter(l => l.startsWith('|'));
    if (lines.length < 2) return null;

    // 解析表头
    const headers = lines[0].split('|').map(h => h.trim()).filter(h => h);
    // 跳过分隔线
    const dataLines = lines.slice(2);
    const rows = dataLines.map(line => {
        const cells = line.split('|').map(c => c.trim()).filter((c, i, arr) => {
            // 过滤掉首尾的空白单元格（由 | 开头/结尾产生的）
            if (i === 0 && c === '') return false;
            if (i === arr.length - 1 && c === '') return false;
            return true;
        });
        // 如果 cells 比 headers 多（因为 | 开头和结尾各产生一个空串）
        // 上面的 filter 已经处理了大部分情况
        return cells;
    }).filter(row => row.length > 0);

    return { headers, rows };
}

function renderEditableTable(wrapperId, tableId, headers, rows) {
    const wrapper = $(wrapperId);
    const table = $(tableId);
    const thead = table.querySelector('thead');
    const tbody = table.querySelector('tbody');

    // 表头
    thead.innerHTML = '<tr>' +
        headers.map(h => `<th>${h}</th>`).join('') +
        '<th class="col-actions">操作</th></tr>';

    // 数据行
    tbody.innerHTML = rows.map((row, idx) => {
        const cells = row.map((cell, ci) =>
            `<td contenteditable="true" data-col="${headers[ci] || ci}">${cell}</td>`
        ).join('');
        return `<tr data-index="${idx}">${cells}<td class="col-actions">
            <button class="btn-del" title="删除">🗑</button>
        </td></tr>`;
    }).join('');

    // 删除按钮事件
    tbody.querySelectorAll('.btn-del').forEach(btn => {
        btn.addEventListener('click', e => {
            const tr = e.target.closest('tr');
            tr.remove();
            updateRowCount(wrapperId, tbody);
        });
    });

    wrapper.classList.remove('hidden');
    updateRowCount(wrapperId, tbody);
}

function updateRowCount(wrapperId, tbody) {
    const count = tbody.querySelectorAll('tr').length;
    const labelId = wrapperId.replace('-table-wrapper', '-row-count');
    $(labelId).textContent = `${count} 条记录`;
}

function getTableData(tableId) {
    const table = $(tableId);
    const headers = Array.from(table.querySelectorAll('thead th')).slice(0, -1).map(th => th.textContent);
    const rows = Array.from(table.querySelectorAll('tbody tr')).map(tr => {
        return Array.from(tr.querySelectorAll('td')).slice(0, -1).map(td => td.textContent);
    });
    return { headers, rows };
}

$('#s2-parse-result').addEventListener('click', () => {
    const input = $('#s2-result-input').value.trim();
    if (!input) {
        alert('请先粘贴 LLM 返回的结果（CSV / Markdown表格 / JSON）');
        return;
    }

    // 优先尝试 JSON（Skill 3 新格式），然后 CSV，最后 Markdown 表格
    let parsed = parseJsonFAQ(input);
    if (!parsed) {
        parsed = parseCSV(input);
    }
    if (!parsed) {
        parsed = parseMarkdownTable(input);
    }
    if (!parsed) {
        alert('未能解析到有效数据。支持的格式：JSON FAQ / CSV / Markdown 表格\n\n'
            + '提示：如果 LLM 返回了 JSON，请确保粘贴完整（包含 { 和 } 括号）。');
        return;
    }
    s2TableHeaders = parsed.headers;
    s2TableData = parsed.rows;
    renderEditableTable('#s2-table-wrapper', '#s2-result-table', s2TableHeaders, s2TableData);
});

$('#s2-add-row').addEventListener('click', () => {
    const tbody = $('#s2-result-table tbody');
    const headers = Array.from($('#s2-result-table thead th')).slice(0, -1).map(th => th.textContent);
    const emptyCells = headers.map(h => `<td contenteditable="true" data-col="${h}"></td>`).join('');
    const tr = document.createElement('tr');
    tr.innerHTML = emptyCells + '<td class="col-actions"><button class="btn-del" title="删除">🗑</button></td>';
    tr.querySelector('.btn-del').addEventListener('click', e => {
        tr.remove();
        updateRowCount('#s2-table-wrapper', tbody);
    });
    tbody.appendChild(tr);
    updateRowCount('#s2-table-wrapper', tbody);
});

// --- CSV 导出 ---
function escapeCsvCell(cell) {
    const s = String(cell ?? '').replace(/\r?\n/g, '\\n');
    if (s.includes(',') || s.includes('"') || s.includes('\n')) {
        return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
}

function toCSV(headers, rows) {
    const lines = [
        headers.map(escapeCsvCell).join(','),
        ...rows.map(row => row.map(escapeCsvCell).join(','))
    ];
    return '\uFEFF' + lines.join('\n'); // BOM for Excel
}

$('#s2-download-csv').addEventListener('click', () => {
    const { headers, rows } = getTableData('#s2-result-table');
    if (rows.length === 0) return;
    const csv = toCSV(headers, rows);
    const docType = $('#s2-doc-type').value;
    const dateStr = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    downloadFile(csv, `FAQ_${docType}_${dateStr}.csv`, 'text/csv;charset=utf-8');
});

// --- 飞书格式复制 ---
$('#s2-copy-feishu').addEventListener('click', () => {
    const { headers, rows } = getTableData('#s2-result-table');
    if (rows.length === 0) return;
    // 飞书表格使用制表符分隔
    const lines = [
        headers.join('\t'),
        ...rows.map(row => row.join('\t'))
    ];
    copyToClipboard(lines.join('\n'))
        .then(() => {
            const btn = $('#s2-copy-feishu');
            const old = btn.textContent;
            btn.textContent = '✅ 已复制飞书格式';
            setTimeout(() => btn.textContent = old, 1500);
        })
        .catch(() => alert('复制失败'));
});

// --- Markdown 下载 ---
$('#s2-download-md').addEventListener('click', () => {
    const { headers, rows } = getTableData('#s2-result-table');
    if (rows.length === 0) return;
    const mdLines = [
        '| ' + headers.join(' | ') + ' |',
        '| ' + headers.map(() => '---').join(' | ') + ' |',
        ...rows.map(row => '| ' + row.join(' | ') + ' |')
    ];
    const md = mdLines.join('\n');
    const docType = $('#s2-doc-type').value;
    const dateStr = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    downloadFile(md, `FAQ_${docType}_${dateStr}.md`, 'text/markdown;charset=utf-8');
});

// =================================================================
//  Skill 1: FAQ 维护
// =================================================================

const s1UploadArea = $('#s1-upload-area');
const s1FileInput = $('#s1-file-input');
const s1FileInfo = $('#s1-file-info');
const s1ColumnCheck = $('#s1-column-check');
let s1FileData = null;
let s1FileName = '';

s1UploadArea.addEventListener('click', () => s1FileInput.click());
s1UploadArea.addEventListener('dragover', e => {
    e.preventDefault();
    s1UploadArea.classList.add('dragover');
});
s1UploadArea.addEventListener('dragleave', () => s1UploadArea.classList.remove('dragover'));
s1UploadArea.addEventListener('drop', e => {
    e.preventDefault();
    s1UploadArea.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length) handleS1File(files[0]);
});
s1FileInput.addEventListener('change', e => {
    if (e.target.files.length) handleS1File(e.target.files[0]);
});

async function handleS1File(file) {
    s1FileName = file.name;
    s1FileInfo.classList.remove('hidden');
    s1FileInfo.innerHTML = `<span>📄 ${file.name} (${(file.size / 1024).toFixed(1)} KB)</span>
        <span class="remove-file" title="移除">✕</span>`;
    s1FileInfo.querySelector('.remove-file').addEventListener('click', () => {
        s1FileData = null;
        s1FileInfo.classList.add('hidden');
        s1ColumnCheck.classList.add('hidden');
        s1FileInput.value = '';
        $('#s1-gen-prompt').disabled = true;
    });

    const ext = file.name.split('.').pop().toLowerCase();
    try {
        const arr = await file.arrayBuffer();
        let workbook;
        if (ext === 'csv') {
            const text = new TextDecoder('utf-8').decode(arr);
            workbook = XLSX.read(text, { type: 'string' });
        } else {
            workbook = XLSX.read(arr, { type: 'array' });
        }
        const firstSheet = workbook.Sheets[workbook.SheetNames[0]];
        s1FileData = XLSX.utils.sheet_to_json(firstSheet, { header: 1 });

        if (s1FileData.length > 0) {
            checkS1Columns(s1FileData[0]);
        }
    } catch (err) {
        alert('文件解析失败：' + err.message);
    }
}

const REQUIRED_COLS = ['问题', '答案', '适用平台'];
const OPTIONAL_COLS = ['一级问题分类', '二级问题分类', '三级问题分类', '四级问题分类', '状态', 'RAG是否需要更新', 'chunkid', '知识库更新时间', '知识库隶属小组', '知识库维护负责人', '云文档知识库是否需要更新', '知识库更新类型', '适用人群', '生效日期', '失效日期', '备注'];

function checkS1Columns(headers) {
    const missing = REQUIRED_COLS.filter(c => !headers.includes(c));
    const hasOptional = OPTIONAL_COLS.filter(c => headers.includes(c));

    let html = `<div><strong>列检查：</strong></div>`;
    if (missing.length === 0) {
        html += `<div class="ok">✅ 必需列齐全（问题、答案、适用平台）</div>`;
        $('#s1-gen-prompt').disabled = false;
    } else {
        html += `<div class="missing">❌ 缺少必需列：${missing.join('、')}</div>`;
        $('#s1-gen-prompt').disabled = true;
    }
    html += `<div style="margin-top:6px;color:#666">检测到 ${headers.length} 列：${headers.join('、')}</div>`;
    s1ColumnCheck.innerHTML = html;
    s1ColumnCheck.classList.remove('hidden');
}

// --- 提示词生成 ---
let s1PromptText = '';

$('#s1-gen-prompt').addEventListener('click', () => {
    if (!s1FileData) return;
    const mode = document.querySelector('input[name="s1-mode"]:checked').value;

    // 生成一个提示词，告诉用户把文件内容粘贴到 Kimi
    s1PromptText = `请执行 hrssc-faq-enrich skill。

执行模式：${mode}

请将以下 FAQ 数据（CSV 格式）粘贴给 Kimi，或告诉 Kimi 文件路径：
D:\\pythontesting\\FAQ填充-skills\\${s1FileName}

要求：
1. 补齐一级/二级/三级/四级问题分类
2. 映射知识库隶属小组和负责人
3. 推断适用人群（通用/仅HR）
4. ${mode === '完整维护' ? '识别需更新项（时效性/年份/政策周期）并生成飞书提醒 Markdown' : '仅做指定操作'}
5. 输出：补齐后的 CSV（UTF-8）`;

    if (mode === '仅生成提醒') {
        s1PromptText += '\n\n注：本次只需输出飞书提醒 Markdown，不需要输出完整 CSV。';
    }

    $('#s1-prompt-preview').textContent = s1PromptText;
    $('#s1-copy-prompt').disabled = false;
});

$('#s1-copy-prompt').addEventListener('click', () => {
    if (!s1PromptText) return;
    copyToClipboard(s1PromptText)
        .then(() => {
            const btn = $('#s1-copy-prompt');
            const old = btn.textContent;
            btn.textContent = '✅ 已复制';
            setTimeout(() => btn.textContent = old, 1500);
        })
        .catch(() => alert('复制失败'));
});

// --- 结果解析 ---
let s1TableData = [];

$('#s1-parse-result').addEventListener('click', () => {
    const input = $('#s1-result-input').value.trim();
    if (!input) {
        alert('请先粘贴 Kimi 返回的结果');
        return;
    }

    // 尝试解析 Markdown 表格
    let parsed = parseMarkdownTable(input);

    // 如果不是 Markdown 表格，尝试解析 CSV
    if (!parsed && input.includes(',')) {
        const lines = input.split('\n').filter(l => l.trim());
        if (lines.length >= 1) {
            const headers = lines[0].split(',').map(h => h.trim());
            const rows = lines.slice(1).map(line => {
                // 简单 CSV 解析（不考虑引号内逗号）
                return line.split(',').map(c => c.trim());
            });
            parsed = { headers, rows };
        }
    }

    if (!parsed || parsed.rows.length === 0) {
        alert('未能解析到表格数据，请检查格式');
        return;
    }

    s1TableData = parsed.rows;
    renderEditableTable('#s1-table-wrapper', '#s1-result-table', parsed.headers, parsed.rows);
});

// --- Skill 1 导出 ---
$('#s1-download-csv').addEventListener('click', () => {
    const { headers, rows } = getTableData('#s1-result-table');
    if (rows.length === 0) return;
    const csv = toCSV(headers, rows);
    const dateStr = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    downloadFile(csv, `FAQ_结构化_${dateStr}.csv`, 'text/csv;charset=utf-8');
});

$('#s1-download-md').addEventListener('click', () => {
    // 下载飞书提醒 Markdown（如果结果里有 Markdown 就原样下载，否则提示）
    const input = $('#s1-result-input').value.trim();
    if (!input) {
        alert('没有内容可下载');
        return;
    }
    const dateStr = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    downloadFile(input, `FAQ更新提醒_${dateStr}.md`, 'text/markdown;charset=utf-8');
});

// =================================================================
//  初始化
// =================================================================
console.log('HRSSC FAQ 工具已加载');
