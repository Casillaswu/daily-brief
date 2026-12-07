#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_headline_len.py — 标题长度与孤行预测（_design-notes.md §7.19 / §7.21）

2026-09-06（W36）改版：旧版只查「最大当量」，且 EN 上限 col=64 当量（=128 字元）
比实际容量宽了一倍，结果 W36 EN 43 个标题有 39 个排成三行却回报「全部合格」。
新版改用 Chrome 线上实测的每行容量做换行模拟，同时挡「太长」与「孤行」。

实测基准（GitHub Pages 线上页、viewport 1163px、桌面三栏）：
  区块         卡宽      字级      CN 每行     EN 每行
  lead h3      1050px    17px      61 全角字   125 字元
  signal h4     504px    14.5px    34 全角字    51 字元
  col h4        318px    14.5px    21 全角字    36 字元

全角当量：ASCII 0.5、中文 1。孤行定义（§7.21）：占 >=2 行且末行宽度 < 38%。

用法：python3 scripts/check_headline_len.py weekly-2026-09-06.html [more.html ...]
exit 0 = 全过；exit 1 = 有超标或孤行
"""
import math
import re
import sys
from pathlib import Path

# 每行容量（全角当量）。EN 由「字元数 x 0.5」换算而来。
# 2026-09-14（W37）線上實測修正：viewport 1163px、桌面三欄
#   lead h3 1050px / signal h4 504px / col h4 318px / x-pulse h4 504px（與 signal 同寬）
#   EN signal 舊值 25 當量（=50 字元）比實測 65-70 字元低一倍，等於逼標題砍進 71-83 字元的孤行區
CAP_CN = {'lead': 61, 'signal': 34, 'col': 21, 'xpulse': 34}
# 2026-10-04 W40 线上实测：EN col 18→22 当量。330px 卡宽单行实测约 44 字元（38-41 字元单行占 83-90%），
#   旧值 18（=36 字元）把 50-56 字元标题判成「两行饱满」，线上实际末行只剩 12-22%（W40 EN 5 个孤行）
CAP_EN = {'lead': 62, 'signal': 34, 'col': 22, 'xpulse': 34}
MAX_LINES = {'lead': 1, 'signal': 2, 'col': 2, 'xpulse': 2}
# col2 / col1：区块只有 2 张或 1 张卡时的实际卡宽（见 check() 内说明、_design-notes §7.27）
for _c in (CAP_CN, CAP_EN):
    _c['col2'] = _c['signal']; _c['col1'] = _c['lead']
MAX_LINES.update({'col2': 2, 'col1': 2})
MIN_LAST_FILL = 0.38  # 末行至少要填满这个比例，否则算孤行


def width(s: str) -> float:
    return sum(0.5 if ord(ch) < 128 else 1 for ch in s)


def txt(x: str) -> str:
    return re.sub(r'<[^>]+>', '', x).strip()


def target(kind: str, cap: float) -> str:
    """给出该区块的建议长度区间（当量）。"""
    lo2 = cap * (1 + MIN_LAST_FILL)
    if MAX_LINES[kind] == 1:
        return f"<= {cap:.0f}（单行）"
    return f"<= {cap:.0f}（单行）或 {lo2:.0f}-{cap * 2:.0f}（两行饱满）"


def check(path: Path) -> int:
    c = path.read_text(encoding='utf-8')
    is_en = path.name.endswith('-en.html')
    caps = CAP_EN if is_en else CAP_CN
    rows = []
    for x in re.findall(r'<h3>(.+?)</h3>', c, re.DOTALL):
        rows.append(('lead', txt(x)))
    for x in re.findall(r'<div class="signal-card">.*?<h4>(.+?)</h4>', c, re.DOTALL):
        rows.append(('signal', txt(x)))
    # §9 的卡雖然 class 是 .card，但在 .x-pulse 兩欄格線裡實際寬 504px（與 signal 同寬），
    # 吃 col 的 318px 門檻會放行真孤行（W37 §9 巴西卡實測末行 9% 卻被判合格）。
    xp = re.search(r'<div class="x-pulse">(.*?)</div>\s*</section>', c, re.DOTALL)
    if xp:
        for x in re.findall(r'<h4>(.+?)</h4>', xp.group(1), re.DOTALL):
            rows.append(('xpulse', txt(x)))
        c = c[:xp.start()] + c[xp.end():]
    # 2026-12-07（W49）：.grid-auto 是 repeat(auto-fit, minmax(340px, 1fr))，卡数决定卡宽——
    #   >=3 张 → 三栏 318px（col）；刚好 2 张 → 两栏 504px（与 signal 同宽，记 col2）；只有 1 张 → 整行约 1050px（记 col1）。
    #   W49 §3、§8 各 2 张卡，标题吃 col 的 318px 门槛被判「两行饱满」，线上实测是单行加末行 6–9% 的孤行。
    for sec in re.split(r'(?=<section class="section")', c):
        hs = re.findall(r'<div class="card[^"]*">.*?<h4>(.+?)</h4>', sec, re.DOTALL)
        kind = 'col' if ('grid-auto' not in sec or len(hs) >= 3) else ('col2' if len(hs) == 2 else 'col1')
        for x in hs:
            rows.append((kind, txt(x)))

    bad = []
    for kind, s in rows:
        cap = caps[kind]
        w = width(s)
        lines = max(1, math.ceil(w / cap))
        last_fill = (w - (lines - 1) * cap) / cap
        if lines > MAX_LINES[kind]:
            bad.append((kind, s, w, cap, f"{lines} 行（上限 {MAX_LINES[kind]} 行）"))
        else:
            # §7.23：EN col 孤行下限放宽到 30%（318-330px 卡宽、英文断在单字边界，38% 实务上达不到）
            th = 0.30 if (is_en and kind == 'col') else MIN_LAST_FILL
            if lines >= 2 and last_fill < th:
                bad.append((kind, s, w, cap, f"孤行：末行仅 {last_fill * 100:.0f}%（需 >= {th * 100:.0f}%）"))

    lang = 'EN' if is_en else 'CN'
    print(f"\n{'=' * 60}\n📏 {path.name}（{lang}·每行容量 lead/signal/col/xpulse = "
          f"{caps['lead']}/{caps['signal']}/{caps['col']}/{caps['xpulse']} 当量）— 共 {len(rows)} 个标题\n{'=' * 60}")
    if not bad:
        print("  ✓ 全部单行或两行饱满、无孤行")
        return 0
    for kind, s, w, cap, why in bad:
        print(f"  ✗ [{kind}] {w:.1f} 当量 · {why}")
        print(f"      建议 {target(kind, cap)}")
        print(f"      {s}")
    return len(bad)


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python3 scripts/check_headline_len.py <file.html> [...]", file=sys.stderr)
        sys.exit(2)
    total = 0
    for a in sys.argv[1:]:
        p = Path(a)
        if not p.exists():
            print(f"⚠️  跳过（不存在）: {a}", file=sys.stderr)
            continue
        total += check(p)
    print(f"\n{'=' * 60}")
    if total:
        print(f"❌ 共 {total} 个标题超行数或有孤行——砍到单行，或补实质资讯把末行填到 38% 以上")
        sys.exit(1)
    print("✅ 标题长度与孤行全部合格")
    sys.exit(0)


if __name__ == '__main__':
    main()
