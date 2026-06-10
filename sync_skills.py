# -*- coding: utf-8 -*-
"""
HRSSC Skills 同步脚本

将 skills/ 目录下的 Skills 同步到目标目录:
  1. ~/.config/agents/skills/ (Claude Code 等 coding agent 的 skills 目录)
  2. 项目根目录（用于 convert_table_c.py 最新版副本）

用法:
    python sync_skills.py              # skills/ → agents + 项目根目录
    python sync_skills.py --pull       # agents → skills/（反向同步）
    python sync_skills.py --dry-run    # 预览，不实际写入

适配任意 coding agent:
    修改 AGENTS_SKILLS_DIR 为目标 agent 的 skills 目录即可。
"""

import shutil
import sys
from pathlib import Path

# ========== 路径配置 ==========
SCRIPT_DIR = Path(__file__).resolve().parent
SKILLS_DIR = SCRIPT_DIR / 'skills'

# 目标: coding agent 的 skills 目录（按实际环境修改）
AGENTS_SKILLS_DIR = Path.home() / '.config' / 'agents' / 'skills'

# 项目根目录
PROJECT_ROOT = SCRIPT_DIR

# ========== 同步映射: (源, 目标) ==========
SYNC_TARGETS = [
    # --- Skill 1: FAQ 结构化维护 ---
    (SKILLS_DIR / 'hrssc-faq-enrich' / 'SKILL.md',
     AGENTS_SKILLS_DIR / 'hrssc-faq-enrich' / 'SKILL.md'),
    (SKILLS_DIR / 'hrssc-faq-enrich' / 'scripts' / 'faq_enrich.py',
     AGENTS_SKILLS_DIR / 'hrssc-faq-enrich' / 'scripts' / 'faq_enrich.py'),

    # --- Skill 2: 月度QA更新表转换 ---
    (SKILLS_DIR / 'hrssc-faq-convert' / 'SKILL.md',
     AGENTS_SKILLS_DIR / 'hrssc-faq-convert' / 'SKILL.md'),
    (SKILLS_DIR / 'hrssc-faq-convert' / 'scripts' / 'convert_table_c.py',
     AGENTS_SKILLS_DIR / 'hrssc-faq-convert' / 'scripts' / 'convert_table_c.py'),

    # --- Skill 3: 政策文档 LLM 拆解 (NEW) ---
    (SKILLS_DIR / 'hrssc-faq-decompose' / 'SKILL.md',
     AGENTS_SKILLS_DIR / 'hrssc-faq-decompose' / 'SKILL.md'),
    (SKILLS_DIR / 'hrssc-faq-decompose' / 'scripts' / 'faq_decompose.py',
     AGENTS_SKILLS_DIR / 'hrssc-faq-decompose' / 'scripts' / 'faq_decompose.py'),

    # --- 共享模块 ---
    (SKILLS_DIR / 'hrssc-faq-shared' / 'scripts' / 'faq_shared.py',
     AGENTS_SKILLS_DIR / 'hrssc-faq-shared' / 'scripts' / 'faq_shared.py'),

    # --- Skill 2 脚本 → 项目根目录（供前端开发参考） ---
    (SKILLS_DIR / 'hrssc-faq-convert' / 'scripts' / 'convert_table_c.py',
     PROJECT_ROOT / 'convert_table_c_v4.py'),
]


def sync_file(src, dst, dry_run=False):
    """同步单个文件: 比较内容后按需复制。

    Returns: 'synced' | 'skipped' | 'target_newer' | 'error'
    """
    if not src.exists():
        print(f'  [跳过] 源文件不存在: {src}')
        return 'error'

    if not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)

    if dst.exists():
        try:
            if src.read_bytes() == dst.read_bytes():
                return 'skipped'
            if dst.stat().st_mtime > src.stat().st_mtime:
                if dry_run:
                    print(f'  [目标更新] {dst.name} （目标较新，将跳过）')
                else:
                    print(f'  [目标更新] {dst.name} （跳过以保护本地修改）')
                return 'target_newer'
        except (OSError, PermissionError) as e:
            print(f'  [错误] {e}')
            return 'error'

    if dry_run:
        print(f'  [将同步] {src.name} → {dst}')
        return 'synced'

    try:
        shutil.copy2(src, dst)
        print(f'  [同步 OK] {src.name} → {dst}')
        return 'synced'
    except (OSError, PermissionError) as e:
        print(f'  [失败] {e}')
        return 'error'


def sync_all(dry_run=False):
    """skills/ → agents + 项目根目录"""
    print('=' * 60)
    print('HRSSC Skills 同步')
    print(f'源: {SKILLS_DIR}')
    print(f'目标: {AGENTS_SKILLS_DIR}')
    if dry_run:
        print('模式: --dry-run (仅预览)')
    print('=' * 60)

    stats = {'synced': 0, 'skipped': 0, 'target_newer': 0, 'error': 0}
    for src, dst in SYNC_TARGETS:
        result = sync_file(src, dst, dry_run=dry_run)
        stats[result] += 1

    print('=' * 60)
    print(f'完成 | 同步: {stats["synced"]} | 一致: {stats["skipped"]} | '
          f'目标更新: {stats["target_newer"]} | 错误: {stats["error"]}')
    print('=' * 60)


def pull_from_agents(dry_run=False):
    """agents → skills/（反向同步）"""
    print('=' * 60)
    print('反向同步: agents → skills/')
    if dry_run:
        print('模式: --dry-run (仅预览)')
    print('=' * 60)

    stats = {'synced': 0, 'skipped': 0, 'target_newer': 0, 'error': 0}
    for src, dst in SYNC_TARGETS:
        result = sync_file(dst, src, dry_run=dry_run)
        stats[result] += 1

    print('=' * 60)
    print(f'完成 | 同步: {stats["synced"]} | 一致: {stats["skipped"]} | '
          f'目标更新: {stats["target_newer"]} | 错误: {stats["error"]}')
    print('=' * 60)


if __name__ == '__main__':
    dry_run = '--dry-run' in sys.argv
    if '--pull' in sys.argv:
        pull_from_agents(dry_run=dry_run)
    else:
        sync_all(dry_run=dry_run)
