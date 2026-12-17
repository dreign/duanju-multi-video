#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多维短剧框架 v2 · 复合执行单生成器

把一个项目拆成八维任务，每维给出一条 skill 复合链（接力 / 扇出）、
两名双签校验、一名仲裁，并检查这些 skill 在本机是否存在、缺了拿什么替。

用法:
    python plan.py --project assets/project.example.json --out 执行单.md
    python plan.py --idea "牧女替嫁入宫" --mode 试水 --episodes 3 --minutes 2
    python plan.py --mode 批产 --episodes 100 --deliver "到出片" --out 执行单.md
"""
import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 维度定义：write 是用 → / ‖ 连起来的复合链，check 是双签，arb 是仲裁
DIMS = [
    {
        "id": "D0", "name": "采风与对标",
        "goal": "对标样本、数据口径、可迁移点、不可迁移点、同尺比对",
        "write": "sd-recon-engine → short-drama-breakdown",
        "check": ["short-drama-develop", "short-drama-review"],
        "arb": "sd-decision-engine",
        "out": "00-对标情报卡.md",
        "gate": "≥3 条对标，可迁移与不可迁移各写清",
        "owner": "D0 采风（重做情报卡）",
    },
    {
        "id": "D1", "name": "定位与命题",
        "goal": "一句话卖点（谁要什么/被谁拦/付什么）、金手指一句话、赛道、装置、情绪回报、来源授权、命题",
        "write": "short-drama-develop ‖ doubao-novel-writing",
        "check": ["short-drama-breakdown", "short-drama-review"],
        "arb": "sd-recon-engine",
        "out": "01-定位与命题.md",
        "gate": "两句话硬测过：卖点三十秒说完、金手指一句话能演",
        "owner": "D1 设定（改设定，别在台词里绕）",
    },
    {
        "id": "D2", "name": "结构与分集",
        "goal": "幕结构、分集目录、卡点位置、转化集、钩子类型轮换、每十集升级点、集末欠账",
        "write": "sd-script-engine → short-drama-develop",
        "check": ["short-drama-review", "screenwriter-skill"],
        "arb": "sd-qc-engine",
        "out": "02-分集大纲.md",
        "gate": "卡点 8%—20%；转化集前一集最强钩子；连续三集不同型",
        "owner": "D2 结构（重排卡点、转化集与升级点）",
    },
    {
        "id": "D3", "name": "人物与关系",
        "goal": "欲望句、缺陷损失、关系三角、反派账本（欠揍不该死/冲突私人化/每集取物）、设计图先行、视觉与声线",
        "write": "novel-characters ‖ sd-script-engine → short-drama-assets",
        "check": ["short-drama-review", "sd-asset-engine"],
        "arb": "novel-outline",
        "out": "03-人物圣经.md",
        "gate": "每人一句『我要__，否则__』；反派每集拿走一样可数东西；设计图未定不开批量",
        "owner": "D3 人物表（改圣经，再往后重跑）",
    },
    {
        "id": "D4", "name": "单集剧本",
        "goal": "五拍（钩子/立注/转折/升级/卡点）、转折在中段、三十秒一翻、场景经济、集末断点带类型",
        "write": "short-drama-write → humanizer",
        "check": ["short-drama-review", "screenwriter-skill"],
        "arb": "sd-script-engine",
        "out": "04-剧本/EP001-标题.md",
        "gate": "gate.py 零 FAIL（含五拍与断点类型），双签各 ≥7",
        "owner": "D4 单集（重写该集，不修句子）",
    },
    {
        "id": "D5", "name": "分镜与提示词",
        "goal": "一镜一事、段缝可接、资产编号、机位有理由、时长可控",
        "write": "sd-decision-engine → short-drama-storyboard ‖ sd-storyboard-engine → sd-feed-engine",
        "check": ["sd-qc-engine", "short-drama-review"],
        "arb": "short-drama-storyboard",
        "out": "05-分镜/",
        "gate": "出口帧=下段入口帧，资产编号全覆盖，单段 ≤15s",
        "owner": "D5 分镜（按编号重排，不打补丁）",
    },
    {
        "id": "D6", "name": "视听生产",
        "goal": "图号对齐、单条可投喂、素材形态、成本确认、抽卡台账、声音方案",
        "write": "short-drama-image-prompts → short-drama-video-prompts → short-drama-produce",
        "check": ["sd-qc-engine", "short-drama-edit"],
        "arb": "seedance-25",
        "out": "06-生产台账.md + 06-抽卡台账.csv",
        "gate": "每条有产物路径或『未生成』；`shots.py` 非 FAIL，命中率 ≥1/8",
        "owner": "D6 生产（重建接线单）",
    },
    {
        "id": "D7", "name": "合规与成片验证",
        "goal": "红线、真实指向、群体形象、去 AI 味、双签齐备、连戏台账、备案与 AI 标识",
        "write": "short-drama-review → gate.py → compliance.py",
        "check": ["score.py", "人工五问"],
        "arb": "用户本人",
        "out": "07-验收报告.md + 07-合规报告.json",
        "gate": "零 FAIL、无未仲裁分歧、人工五问 ≥8；`compliance.py` 非 FAIL",
        "owner": "D7 验收（出问题单，不改稿）",
    },
]

MODES = {
    "试水": {
        "dims": ["D0", "D1", "D2", "D4", "D7"],
        "note": "只验链路，不碰 D5/D6，省成本。目标：三天内拿到一集能给人看的稿。",
    },
    "精修": {
        "dims": ["D3", "D4", "D5", "D7"],
        "note": "按问题单归维启用，未涉及的维度不跑。修完必须重跑双签与机检。",
    },
    "批产": {
        "dims": ["D0", "D1", "D2", "D3", "D4", "D5", "D7"],
        "note": "每五集一批，批批留台账。D6 按交付形态决定是否开启。",
    },
    "全链": {
        "dims": ["D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7"],
        "note": "到出片。D6 必须写台账，第 1 集先做样片过闸，再谈批量。",
    },
}

DEFAULT_ROOTS = [
    os.path.expandvars(r"%USERPROFILE%\.agents\skills"),
    os.path.expandvars(r"%USERPROFILE%\Doubao\skills"),
    os.path.expandvars(r"%LOCALAPPDATA%\Doubao\User Data\Profile 5\.doubao\agent_mode\workspace\.skills"),
    os.path.expandvars(r"%LOCALAPPDATA%\Doubao\User Data\Profile 5\.doubao\agent_mode\workspace\.user_skills"),
]

EXTERNAL = {
    "humanizer": "80.8k★ blader/humanizer · 26 类 AI 痕迹，去 AI 味双签候选",
    "shuorenhua": "1.9k★ 中文去 AI 味，210+ 短语 + 120 条评测集",
    "screenwriter-skill": "132★ 红果 Top100 蒸馏 38 条审稿规则",
    "short-drama-factory": "809★ 一句创意→60—100 集带卡点 + 机检规则",
    "novel-outline": "7.7k★ shuohao-skills · 改编大纲五件套，14 道脚本门",
    "forest-laoli-h3": "131★ 漫剧老李 H3 版，三字段/六段式投喂稿",
}

ALTERNATIVE = {
    "short-drama-develop": "sd-script-engine",
    "sd-script-engine": "short-drama-develop",
    "short-drama-review": "sd-qc-engine",
    "sd-qc-engine": "short-drama-review",
    "short-drama-storyboard": "sd-storyboard-engine",
    "sd-storyboard-engine": "short-drama-storyboard",
    "short-drama-breakdown": "sd-recon-engine",
    "sd-recon-engine": "short-drama-breakdown",
    "humanizer": "shuorenhua",
    "shuorenhua": "humanizer",
    "doubao-novel-writing": "short-drama-develop",
    "novel-characters": "short-drama-assets",
    "short-drama-assets": "novel-characters",
    "sd-asset-engine": "short-drama-assets",
    "screenwriter-skill": "short-drama-review",
    "sd-feed-engine": "short-drama-video-prompts",
    "short-drama-video-prompts": "sd-feed-engine",
    "short-drama-image-prompts": "novel-art",
    "novel-art": "short-drama-image-prompts",
    "short-drama-edit": "sd-qc-engine",
    "seedance-25": "short-drama-video-prompts",
    "novel-outline": "short-drama-develop",
    "short-drama-produce": "short-drama-video-prompts",
    "sd-decision-engine": "short-drama-storyboard",
    "gate.py": "scripts/gate.py",
    "score.py": "scripts/score.py",
}

CHAIN_SPLIT = re.compile(r"\s*(?:→|‖)\s*")


def classify(special, inv, is_ai):
    """按《微短剧发展管理办法》口径判类：特殊题材一律一类，其余看投资额与制作方式。"""
    if special:
        return 1, "特殊题材（" + "、".join(special) + "）一律一类，与投资额无关"
    if not inv:
        return 0, "投资额未填，立项即判"
    if is_ai:
        if inv >= 80:
            return 1, f"AI 剧 {inv:.0f} 万 ≥80 万"
        if inv >= 30:
            return 2, f"AI 剧 {inv:.0f} 万（30—80 万）"
        return 3, f"AI 剧 {inv:.0f} 万（<30 万）"
    if inv >= 300:
        return 1, f"真人剧 {inv:.0f} 万 ≥300 万"
    if inv >= 100:
        return 2, f"真人剧 {inv:.0f} 万（100—300 万）"
    return 3, f"真人剧 {inv:.0f} 万（<100 万）"

# 这些不是可安装的 skill，是方法或人，可用性检查跳过
NON_SKILL = {"人工五问", "用户本人", "gate.py", "score.py", "compliance.py", "shots.py",
             "scripts/gate.py", "scripts/score.py", "scripts/compliance.py", "scripts/shots.py"}


def inventory(roots):
    found = {}
    for root in roots:
        rp = Path(root)
        if not rp.is_dir():
            continue
        for d in rp.iterdir():
            if d.is_dir() and (d / "SKILL.md").exists():
                found.setdefault(d.name, str(d))
    return found


def tokens(dim):
    names = CHAIN_SPLIT.split(dim["write"])
    return [n.strip() for n in names if n.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--idea", default="（待填）一句话故事")
    ap.add_argument("--mode", default="试水", choices=list(MODES))
    ap.add_argument("--dims", default="",
                    help="自定义维度链，如 D1,D4,D7；给了就覆盖模式默认维度")
    ap.add_argument("--episodes", type=int, default=0)
    ap.add_argument("--minutes", type=float, default=2.0)
    ap.add_argument("--format", default="竖屏短剧")
    ap.add_argument("--deliver", default="剧本 + 分镜")
    ap.add_argument("--source", default="原创")
    ap.add_argument("--genre", default="（待填）")
    ap.add_argument("--model", default="（待填）")
    ap.add_argument("--look", default="（待填）")
    ap.add_argument("--platform", default="（待填）")
    ap.add_argument("--paywall", type=int, default=0, help="转化集集号（付费墙前最后一集/免费段末集）")
    ap.add_argument("--special-theme", default="", help="特殊题材，逗号分隔，如：民族,宗教")
    ap.add_argument("--investment-wan", type=float, default=0, help="投资额（万元）")
    ap.add_argument("--ai", dest="is_ai", action="store_true", help="AI 生成内容为主")
    ap.add_argument("--roots", nargs="*", default=None)
    ap.add_argument("--project", default="")
    ap.add_argument("--out", default="执行单.md")
    args = ap.parse_args()

    cfg = vars(args).copy()
    if args.project and Path(args.project).exists():
        cfg.update(json.loads(Path(args.project).read_text(encoding="utf-8")))

    mode = cfg.get("mode") or "试水"
    if mode not in MODES:
        mode = "试水"
    keep = set(MODES[mode]["dims"])
    if cfg.get("deliver") and "出片" in str(cfg.get("deliver")):
        keep.add("D6")
    if str(cfg.get("dims") or "").strip():
        want = {x.strip().upper() for x in str(cfg["dims"]).replace("，", ",").split(",") if x.strip()}
        valid = {d["id"] for d in DIMS}
        unknown = sorted(want - valid)
        if unknown:
            print("未知维度：%s（可用：%s）" % ("、".join(unknown), "、".join(sorted(valid))))
            return 2
        keep = want

    roots = cfg.get("roots") or DEFAULT_ROOTS
    have = inventory(roots)
    dims = [d for d in DIMS if d["id"] in keep]

    missing = {}  # skill -> 首次出现的维度
    for d in dims:
        for s in tokens(d) + d["check"] + [d["arb"]]:
            if s in NON_SKILL:
                continue
            if s not in have and s not in missing:
                missing[s] = d["id"]

    episodes = cfg.get("episodes") or 0
    minutes = cfg.get("minutes") or 2.0
    total_min = episodes * minutes

    L = []
    L.append(f"# 执行单 · {cfg.get('idea')}")
    L.append("")
    mode_label = ("自定义链 " + ",".join(sorted(keep))) if str(cfg.get("dims") or "").strip() else mode
    L.append(f"> 模式：**{mode_label}** · 生成日期：{date.today().isoformat()} · "
             f"本机已登记 skill：{len(have)}（含非短剧）")
    L.append(f"> {MODES[mode]['note']}")
    L.append("")

    L.append("## 0 参数锁（缺一项不许开工）")
    L.append("")
    L.append("| 参数 | 值 |")
    L.append("| --- | --- |")
    rows = [("形态", cfg.get("format")), ("集数", episodes or None),
            ("单集时长", f"{minutes} 分钟"), ("交付到哪一步", cfg.get("deliver")),
            ("素材来源", cfg.get("source")), ("目标模型", cfg.get("model")),
            ("画风锁", cfg.get("look")), ("题材", cfg.get("genre"))]
    for k, v in rows:
        flag = "" if v not in (None, "", "（待填）") else " ⚠ 未定"
        L.append(f"| {k} | {v}{flag} |")
    L.append(f"| 成片体量 | 约 {total_min:.0f} 分钟 |")
    L.append(f"| 发行平台（上线闸用） | {cfg.get('platform')}"
             + (" ⚠ 未定" if cfg.get("platform") in (None, "", "（待填）") else "") + " |")

    raw_theme = cfg.get("special_theme") or []
    special = ([t.strip() for t in raw_theme.split(",") if t.strip()]
               if isinstance(raw_theme, str) else [str(t) for t in raw_theme])
    cat, basis = classify(special, float(cfg.get("investment_wan") or 0), bool(cfg.get("is_ai")))
    L.append("| 分类（题材 × 投资额） | "
             + (f"第 {cat} 类 · {basis}" if cat else f"⚠ 未判 · {basis}") + " |")
    paywall = cfg.get("paywall") or 0
    L.append("| 转化集 | "
             + (f"第 {paywall} 集（最强钩子落第 {paywall - 1} 集）"
                if paywall else "⚠ 未定（付费剧 8—15 集；免费剧按第 1 集完播/第 5 集追更）") + " |")
    L.append("")

    L.append(f"## 1 复合总览（{len(dims)} 维）")
    L.append("")
    L.append("| 维度 | 目标 | 主笔复合链 | 双签 | 仲裁 | 产出 | 过闸标准 |")
    L.append("| --- | --- | --- | --- | --- | --- | --- |")
    for d in dims:
        L.append(f"| {d['id']} {d['name']} | {d['goal']} | `{d['write']}` | "
                 f"{' / '.join('`'+c+'`' for c in d['check'])} | `{d['arb']}` | "
                 f"{d['out']} | {d['gate']} |")
    L.append("")
    L.append("`→` 接力：后一棒只补层不重写。`‖` 扇出：两版各出，按检查项打分择优或融合。")
    L.append("")

    L.append("## 2 依赖与批次")
    L.append("")
    deps = []
    if "D0" in keep and "D1" in keep:
        deps.append("D0 对标卡定稿 → D1 命题。")
    follow = [d for d in ("D2", "D3") if d in keep]
    if "D1" in keep and follow:
        deps.append("D1 定稿 → " + "、".join(follow) + " 可并行。")
    if "D3" in keep and "D4" in keep:
        deps.append("D3 人物编号定稿是 D4 的输入；D3 未定不许写第一集。")
    elif "D3" in keep:
        deps.append("D3 人物编号是本模式唯一硬产出，定稿后再判断要不要往下走。")
    if "D4" in keep:
        deps.append("D4 按五集一批推进，每批收尾跑 `gate.py` + 双签 + 资产抽查。")
    if "D5" in keep:
        deps.append("D5 只对已过闸的集做" + ("；D6 只对 D5 定稿的段做。" if "D6" in keep else "。"))
    elif "D6" in keep:
        deps.append("D6 只对已定稿的分镜做，每条产物写进台账；第 1 集先出样片过闸四a，再进批量。")
    if mode == "批产":
        deps.append("批产产能口径：一条线常态为写 10—15 集/天、修 15—20 集/天；"
                    "两条线并行前，D2 与 D3 必须定稿，否则返工量翻倍。")
    deps.append("D7 全程回环，红线命中即刻停写。")
    for i, line in enumerate(deps, 1):
        L.append(f"{i}. {line}")
    L.append("")

    L.append("## 3 五道闸")
    L.append("")
    L.append("| 闸 | 时点 | 判定 |")
    L.append("| --- | --- | --- |")
    L.append("| 闸一 入口锁 | 开工前 | 七项参数有值；两句话硬测过（卖点/金手指）；已判类；转化集已定；每维有主笔链、双签、仲裁 |")
    L.append("| 闸二 维度互检 | D0—D3 各一次 | 致命项 0，一般项 ≤3 |")
    L.append("| 闸三 片段闸 | 每五集 | `gate.py` 零 FAIL（含五拍、断点类型、`--paywall`）+ 双签各 ≥7（极差 ≤2）+ 资产抽查 |")
    L.append("| 闸四a 样片闸 | 第 1 集成片后 | 机检 + 双签 + `shots.py` 非 FAIL + 完整包装 + 送审结论 |")
    L.append("| 闸四b 成片闸 | 交付前 | 全量机检 + `score.py` 无未仲裁 + 人工五问 ≥8 + 台账齐 |")
    L.append("| 闸五 上线闸 | 提交平台前 | `compliance.py` 非 FAIL：备案、AI 标识、规格、授权链、红线 |")
    L.append("")
    L.append("**4a 不过，不许开 4b。** 样片阶段省的钱，会在正片翻倍还回去。")
    L.append("")

    L.append("## 4 Skill 可用性")
    L.append("")
    if not missing:
        L.append("本模式所需主笔、双签、仲裁在本机全部可用。")
    else:
        L.append("| 缺失 skill | 首现维度 | 说明 | 替代 |")
        L.append("| --- | --- | --- | --- |")
        for s, dim in sorted(missing.items()):
            note = EXTERNAL.get(s, "本机未发现，需安装或换链")
            alt = ALTERNATIVE.get(s, "同维其他主笔")
            L.append(f"| `{s}` | {dim} | {note} | `{alt}` |")
        L.append("")
        L.append("替换后必须回到本执行单改链，不许临时口头换 skill。")
    L.append("")

    L.append("## 5 交付物清单")
    L.append("")
    for d in dims:
        L.append(f"- {d['id']} {d['out']}")
    L.append("- 闸门报告（`gate.py --json`）")
    L.append("- 验收汇总（`score.py --json`）")
    if "D6" in keep:
        L.append("- 抽卡台账与核算（`06-抽卡台账.csv` + `shots.py --out`）")
    if "D7" in keep:
        L.append("- 合规报告（`compliance.py --json`）")
    L.append("")
    L.append("少一件都算未完成。只给剧本不给报告的，视为未交付。")
    L.append("")

    L.append("## 6 交接卡模板（每棒必填）")
    L.append("")
    L.append("```")
    L.append("【交接卡】{维度} / {集号或文件名}")
    L.append("输入：{上游文件 + 版本日期}")
    L.append("本棒只做：{一句话}")
    L.append("禁改：{编号 / 设定 / 上集结尾状态}")
    L.append("未决：{等谁确认什么}")
    L.append("交给：{下一棒 skill} → {闸门}")
    L.append("```")
    L.append("")
    L.append("缺交接卡的复合视为无效，事后查不出是谁改坏了哪一条。")

    text = "\n".join(L) + "\n"
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"已生成执行单：{args.out}")
    print(f"模式：{mode}；启用维度：{len(dims)}；本机可用 skill：{len(have)}")
    if missing:
        print("缺失：" + "、".join(f"{k}({v})" for k, v in sorted(missing.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
