#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多维短剧框架 · 机检闸门（D6）

用法:
    python gate.py 剧本/ --episodes 100 --json 闸门报告.json
    python gate.py 剧本/EP001.md --episodes 1

输入支持两种形态:
    1) 一个目录，目录下每集一个 .md，集号从文件名或正文标题里取
    2) 一个 .md，用 "## 第N集" / "### EP01" 之类的标题分集

退出码: 0 = 通过或仅告警; 1 = 存在 FAIL
"""
import argparse
import json
import re
import sys
from pathlib import Path

CJK = re.compile(r"[\u4e00-\u9fff]")
EP_TITLE = re.compile(
    r"^[ \t]*(?:#{1,4}[ \t]*)?(?:第[ \t]*([0-9一二三四五六七八九十百零两]+)[ \t]*集|EP[ \t]*0*([0-9]{1,4}))",
    re.M,
)
FILE_EP = re.compile(r"(?:EP|ep|第)?[ \t]*0*([0-9]{1,4})")
SCENE = re.compile(
    r"^[ \t]*(?:【?[ \t]*场景[ \t]*[0-9一二三四五六七八九十]*|内景|外景|INT\.|EXT\.|[0-9]{1,2}[ \t]*[、.][ \t]*场)",
    re.M | re.I,
)
# 强卡点：单集断点上；两集一单元写法里"卡点：上"同样是硬断点
CARD = re.compile(r"卡点[ \t]*[：:][ \t]*(是|有|真|上)")
# 闭合点：两集一单元的下集收口，不算硬断点，单独计
CARD_DOWN = re.compile(r"卡点[ \t]*[：:][ \t]*(下|闭合|收口)")
# 断点类型学：身份 / 情感 / 认知，三选一，连续三集同类型视为套路化
HOOK_TYPE = re.compile(r"(?:钩子|钉子|断点|卡点)[ \t]*[·・:：\-—|｜]?[ \t]*(身份|情感|认知)")
# 单集五拍标记：【拍1】…【拍5】或 [拍3] 或 拍2｜
BEAT = re.compile(r"【?[ \t]*拍[ \t]*([1-5])[ \t]*】?")
SPEAKER = re.compile(r"^[ \t]*([\u4e00-\u9fff]{2,6})[ \t]*(?:（[^）]{0,20}）)?[ \t]*[：:]")
META = {
    "钩子", "卡点", "人物", "人物表", "场景", "地点", "时间", "道具",
    "备注", "音效", "字幕", "旁白", "画外音", "上一集", "本集", "标题",
}
DEFAULT_REDLINE = [
    "转世灵童", "灌顶", "双修", "人皮唐卡", "活祭", "献祭婴儿", "开光法会",
]
# 创作规则词表：命中即视为心理叙述/抽象感受，来自实战写作指南
PSY_WORDS = [
    "心中", "内心", "心底", "心里", "脑海", "思绪", "百感交集", "五味杂陈",
    "不禁", "仿佛", "涌起", "暗自", "感慨", "心潮", "情绪翻涌",
]
END_PSY = ["不知道", "何去何从", "迷茫", "忐忑", "说不出话", "百感交集"]
# 心象线视觉锚词（用于估算双线篇幅，做不到精确，只做趋势）
MIND_WORDS = ["墨黑", "朱红"]
# 心象/幻想段落的识别词（判锚点用）
FANTASY_WORDS = ["心象", "幻境", "幻象", "幻觉", "墨黑", "朱红"]
# 现实动作锚点（进出现实必须挂一个，否则观众分不清哪层是真的）
ANCHOR_WORDS = ["低头", "抬头", "闭眼", "睁眼", "水面", "指尖", "伸手", "碰到",
                "按住", "擦在", "擦了", "抬起", "踩住", "贴住", "摸到"]
# 主角"看清了"式解说句（小说体里每集应 ≤1 次，且必须能改写成动作）
CLEAR_PAT = r"(?:他|她|我)看清了[：:]"
OWNER = {
    "红线词": "D1 设定（改设定，别在台词里绕）",
    "角色名一致": "D3 人物表",
    "场景数": "D4 单集（合并场景）",
    "禁用词": "D6 生产（按交付约束清掉）",
    "汉字数": "D4 单集（补戏或删水）",
    "台词行占比": "D4 单集（调动作与台词配比）",
    "集末断点": "D4 单集（重写结尾）",
    "结尾心理化": "D4 单集（改成可视画面收尾）",
    "旁白开场": "D4 单集（改动作开场）",
    "超长台词": "D4 单集（拆气口，单句≤20字）",
    "长句气口": "D4 单集（拆气口，整句≤42字）",
    "动作行": "D4 单集（补可拍动作，情绪外化）",
    "对话回合": "D4 单集（补齐发难—反问—顶回去）",
    "心理词": "D4 单集（心理降级为动作或台词）",
    "印刷文字": "D5 分镜（让角色念出来，别拍纸面）",
    "未标引语": "D4 单集（补说话人署名，配音归属）",
    "解说句": "D4 单集（把结论改成可见动作）",
    "心象行占比": "D4 单集（补心象线或合并到相邻集）",
    "心象锚点": "D4 单集（补现实动作进出锚点）",
    "台词字占比": "D4 单集（提台词密度，降到 30% 以内）",
    "断点类型": "D2 结构（钩子类型轮换：身份/情感/认知）",
    "五拍覆盖": "D4 单集（按五拍重排：钩子—立注—转折—升级—卡点）",
}

CN_DIGIT = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
            "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def to_int(text):
    text = text.strip()
    if text.isdigit():
        return int(text)
    section, cur = 0, 0
    for ch in text:
        if ch in CN_DIGIT:
            cur = CN_DIGIT[ch]
        elif ch == "十":
            section += (cur or 1) * 10
            cur = 0
        elif ch == "百":
            section += (cur or 1) * 100
            cur = 0
    return section + cur


def split_episodes(text):
    # 优先：标题行里带 EP 编号（兼容"第一章　桥上没人（EP001　仁·上）"这类小说体章名）
    marks, pos = [], 0
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("#"):
            m = re.search(r"EP[ \t]*0*([0-9]{1,4})", line, re.I)
            if m:
                marks.append((int(m.group(1)), pos))
        pos += len(line)
    if marks:
        out = []
        for i, (num, start) in enumerate(marks):
            end = marks[i + 1][1] if i + 1 < len(marks) else len(text)
            out.append((num, text[start:end]))
        return out
    # 回退：正文里 "第N集" / "EP01" 标题
    marks = []
    for m in EP_TITLE.finditer(text):
        raw = m.group(1) or m.group(2)
        marks.append((to_int(raw), m.start()))
    if not marks:
        return [(1, text)]
    out = []
    for i, (num, start) in enumerate(marks):
        end = marks[i + 1][1] if i + 1 < len(marks) else len(text)
        out.append((num, text[start:end]))
    return out


def load(path):
    p = Path(path)
    if p.is_dir():
        eps = []
        for f in sorted(p.glob("*.md")):
            m = FILE_EP.search(f.stem)
            num = int(m.group(1)) if m else len(eps) + 1
            eps.append((num, f.read_text(encoding="utf-8", errors="ignore")))
        return eps
    return split_episodes(p.read_text(encoding="utf-8", errors="ignore"))


def analyse(num, body, cfg):
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    # 拍号是标记行（【拍3 转折】），不计入字数、台词行与账本，只用来数覆盖面
    beats = sorted({int(x) for x in BEAT.findall(body)})
    lines = [ln for ln in lines if not BEAT.match(ln)]
    body_no_title = "\n".join(lines[1:]) if lines and EP_TITLE.match(lines[0]) else "\n".join(lines)
    han = len(CJK.findall(body_no_title))
    scenes = len(SCENE.findall(body_no_title))

    speakers, declared, dial = [], set(), 0
    for ln in lines:
        if ln.startswith(("人物：", "人物:")):
            for name in re.split(r"[、，,/\s]+", ln.split("：", 1)[-1].split(":", 1)[-1]):
                name = name.strip()
                if 1 < len(name) <= 6 and CJK.search(name):
                    declared.add(name)
        m = SPEAKER.match(ln)
        if m:
            name = m.group(1)
            if name in META:
                continue
            dial += 1
            if name not in speakers:
                speakers.append(name)

    tail = [ln for ln in lines
            if not ln.startswith(("人物：", "人物:"))
            and not re.fullmatch(r"[-—*_=·\s]{3,}", ln)]
    last = tail[-1] if tail else ""
    hook = not (
        not last
        or len(CJK.findall(last)) < 2
        or re.search(r"(本集完|完$|剧终|全剧终|下一集见)", last)
    )
    opening = tail[0] if tail else ""
    narration_open = opening.startswith(("旁白", "画外音", "（旁白"))

    hits = [w for w in cfg["redline"] if w in body_no_title]
    forbids = [w for w in cfg.get("forbid", []) if w and w in body_no_title]
    ratio = dial / max(1, len(lines))

    # --- 创作规则项（实战写作指南：单句≤22字 / 动作外化 / 回合感 / 心理减法 / 可视化收尾）---
    action_lines = [ln for ln in lines if ln.startswith("（") and ln.rstrip().endswith("）")]
    clauses, sents = [], []
    for ln in lines:
        m = SPEAKER.match(ln)
        if not m or m.group(1) in META:
            continue
        txt = re.split(r"[：:]", ln, maxsplit=1)[-1]
        for s in re.split(r"[。！？]+", txt):
            s = s.strip()
            if s and CJK.search(s):
                sents.append(s)
        for c in re.split(r"[。！？；，、…\s]+", txt):
            c = c.strip()
            if c and CJK.search(c):
                clauses.append(c)
    longest = max((len(CJK.findall(c)) for c in clauses), default=0)
    longest_sent = max((len(CJK.findall(s)) for s in sents), default=0)

    psych = sum(body_no_title.count(w) for w in PSY_WORDS)
    # 逐行取引号内文字，非贪婪且不跨行，避免两句短引号被连成一段"长印刷文字"
    quoted = []
    for ln in lines:
        quoted += re.findall(r"[“\"「『]([^”\"」』\n]{2,}?)[”\"」』]", ln)
    long_quote = [q for q in quoted if len(CJK.findall(q)) >= cfg["max_quote"]]

    turns, cur = 0, 0
    for ln in lines:
        if SCENE.match(ln) or ln.startswith(("钩子", "卡点", "人物")):
            cur = 0
            continue
        m = SPEAKER.match(ln)
        if m and m.group(1) not in META:
            cur += 1
            turns = max(turns, cur)
        elif ln.startswith("（"):
            continue
        else:
            cur = 0

    end_psych = any(w in last for w in PSY_WORDS + END_PSY)

    # 断点类型与五拍覆盖（2026-12 增）：类型靠作者在钩子行标注，机检只认标出来的
    ht = HOOK_TYPE.search(body_no_title)
    hook_type = ht.group(1) if ht else ""

    # --- 形态判定：小说体（母本）与剧本体用两套阈值，避免形态错配式的"全红" ---
    dial_han = 0
    for ln in lines:
        m = SPEAKER.match(ln)
        if m and m.group(1) not in META:
            dial_han += len(CJK.findall(re.split(r"[：:]", ln, maxsplit=1)[-1]))
    mind_lines = sum(1 for ln in lines if any(k in ln for k in MIND_WORDS))
    clear_n = len(re.findall(CLEAR_PAT, body_no_title))
    unmarked = 0
    for ln in lines:
        if (re.search(r"[“\"「『][^”\"」』]{2,}", ln) and not SPEAKER.match(ln)
                and not ln.startswith(("——", "——"))):
            unmarked += 1
    dial_rate = dial_han / max(1, han)
    mind_rate = mind_lines / max(1, len(lines))
    form = cfg["form"]
    if form == "auto":
        # 没有场次标注、且台词字占比低于 35% → 判为母本小说
        form = "novel" if (scenes == 0 and dial_rate < 0.35) else "script"

    # 心象进出锚点：只在剧本形态判（母本无场次标记，段落切不开，机器判不准）
    anchor_bad = 0
    anchor_na = True
    f_idx = [i for i, ln in enumerate(lines) if any(w in ln for w in FANTASY_WORDS)]
    if f_idx and form == "script":
        anchor_na = False
        back = "\n".join(lines[max(0, f_idx[0] - 6):min(len(lines), f_idx[0] + 4)])
        fwd = "\n".join(lines[f_idx[-1]:min(len(lines), f_idx[-1] + 7)])
        if not any(a in back for a in ANCHOR_WORDS):
            anchor_bad += 1
        if not any(a in fwd for a in ANCHOR_WORDS):
            anchor_bad += 1
    # 账本数字：只清单不判定，供人工核对金钱/物件/伤情/时间/称谓五项
    ledger = re.findall(r"[0-9]+(?:\.[0-9]+)?\s*(?:万|千)?\s*(?:块|元)?", body_no_title)
    ledger += re.findall(r"[一二三四五六七八九十百千万两]+(?:块|元|万)", body_no_title)
    ledger = [x.strip() for x in ledger if x.strip() and x.strip() not in {"0"}][:12]

    rows, fails, warns = [], 0, 0

    def add(item, value, rule, ok, level="FAIL"):
        nonlocal fails, warns
        if ok:
            verdict = "PASS"
        else:
            verdict = level
            if level == "FAIL":
                fails += 1
            else:
                warns += 1
        rows.append((item, value, rule, verdict))

    lo, hi = (cfg["novel_han"] if form == "novel" else (cfg["min_han"], cfg["max_han"]))
    add("汉字数", str(han), f"{lo}—{hi}", lo <= han <= hi,
        "WARN" if form == "novel" else ("FAIL" if han < lo else "WARN"))

    if form == "novel":
        # 母本小说口径：看不出"可拍性"，只看"摊薄、解说、配音归属、双线配比"
        nlo, nhi = cfg["novel_dial"]
        add("台词字占比", f"{dial_rate:.0%}", f"{nlo:.0%}—{nhi:.0%}",
            nlo <= dial_rate <= nhi, "WARN")
        add("心象行占比", f"{mind_rate:.0%}", "1%—25%", 0.01 <= mind_rate <= 0.25, "WARN")
        add("解说句", f"{clear_n}次", "每集≤1", clear_n <= 1, "WARN")
        add("未标引语", f"{unmarked}处", "每集≤3", unmarked <= 3, "WARN")
    else:
        add("场景数", str(scenes), f"≤{cfg['max_scenes']}", scenes <= cfg["max_scenes"], "WARN")
        alo, ahi = cfg["dial_lines"]
        add("台词行占比", f"{ratio:.0%}", f"{alo:.0%}—{ahi:.0%}",
            alo <= ratio <= ahi, "WARN")
        add("动作行", str(len(action_lines)), f"≥{cfg['min_action']}行",
            len(action_lines) >= cfg["min_action"], "WARN")
        add("对话回合", str(turns), f"最长连续≥{cfg['min_turns']}",
            turns >= cfg["min_turns"], "WARN")
        add("旁白开场", "是" if narration_open else "否", "不得旁白开场", not narration_open, "WARN")

    add("集末断点", "有" if hook else "无", "必须未解决", hook)
    if form == "script":
        add("断点类型", hook_type or "未标", "身份/情感/认知 标一类", bool(hook_type), "WARN")
        add("五拍覆盖", f"{len(beats)}/5", "拍1—5 至少 4 拍", len(beats) >= 4, "WARN")
    if not anchor_na:
        add("心象锚点", f"缺{anchor_bad}处" if anchor_bad else "齐", "进出各一个动作",
            anchor_bad == 0, "WARN")
    add("红线词", "、".join(hits) if hits else "无", "零命中", not hits)
    if cfg.get("forbid"):
        add("禁用词", "、".join(forbids) if forbids else "无", "零命中", not forbids)
    unknown = [s for s in speakers if declared and s not in declared]
    add("角色名一致", "、".join(unknown) if unknown else "一致", "说话人须在人物表", not unknown, "WARN")

    ms = cfg["max_sentence"]
    if longest > ms + 8:
        add("超长台词", f"{longest}字", f"单句≤{ms}字", False, "FAIL")
    elif longest > ms:
        add("超长台词", f"{longest}字", f"单句≤{ms}字", False, "WARN")
    else:
        add("超长台词", f"{longest}字", f"单句≤{ms}字", True)

    add("长句气口", f"{longest_sent}字", f"整句≤{cfg['max_sent_all']}字",
        longest_sent <= cfg["max_sent_all"], "WARN")

    if psych >= 5:
        add("心理词", str(psych), "≤2（3—4 告警）", False, "FAIL")
    elif psych >= 3:
        add("心理词", str(psych), "≤2（3—4 告警）", False, "WARN")
    else:
        add("心理词", str(psych), "≤2（3—4 告警）", True)

    add("结尾心理化", "是" if end_psych else "否", "收尾须可视化", not end_psych)
    if quoted:
        add("印刷文字", f"{len(long_quote)}处≥{cfg['max_quote']}字", "零长段", not long_quote, "WARN")

    return {
        "集号": num,
        "形态": form,
        "汉字数": han,
        "场景数": scenes,
        "台词行占比": round(ratio, 3),
        "台词字占比": round(dial_rate, 3),
        "心象行占比": round(mind_rate, 3),
        "解说句": clear_n,
        "未标引语": unmarked,
        "心象锚点缺失": anchor_bad,
        "账本数字": ledger,
        "断点": bool(hook),
        "断点类型": hook_type,
        "拍号": beats,
        "卡点": bool(CARD.search(body_no_title)),
        "闭合点": bool(CARD_DOWN.search(body_no_title)),
        "旁白开场": bool(narration_open),
        "红线命中": hits,
        "禁用词命中": forbids,
        "未登记说话人": unknown,
        "最长句": longest,
        "最长整句": longest_sent,
        "动作行": len(action_lines),
        "对话回合": turns,
        "心理词": psych,
        "结尾心理化": bool(end_psych),
        "判定": "FAIL" if any(r[3] == "FAIL" for r in rows) else ("WARN" if any(r[3] == "WARN" for r in rows) else "PASS"),
        "明细": [{"项": r[0], "实测": r[1], "阈值": r[2], "判定": r[3]} for r in rows],
    }, fails, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--episodes", type=int, default=0, help="执行单里的目标集数")
    ap.add_argument("--minutes", type=float, default=2.0, help="单集时长，用于推算字数区间")
    ap.add_argument("--form", default="auto", choices=["auto", "script", "novel"],
                    help="auto=逐集自动判定；script=剧本口径；novel=母本小说口径")
    ap.add_argument("--min-han", type=int, default=0, help="默认 200×分钟数")
    ap.add_argument("--max-han", type=int, default=0, help="默认 450×分钟数（2026-12 由 550 收紧）")
    ap.add_argument("--novel-han", default="700,1700", help="母本小说单集汉字区间")
    ap.add_argument("--novel-dial", default="0.08,0.30", help="母本小说台词字占比区间")
    ap.add_argument("--dial-lines", default="0.60,0.78", help="剧本台词行占比区间（2026-12 收紧）")
    ap.add_argument("--max-sent-all", type=int, default=42, help="整句汉字上限（2026-12 由 45 收紧）")
    ap.add_argument("--max-scenes", type=int, default=4, help="每集场景上限（2026-12 由 5 收紧）")
    ap.add_argument("--redline", default="", help="红线词文件，一行一个；留空用内置表")
    ap.add_argument("--forbid", default="", help="交付约束禁用词，逗号分隔，如：字幕,配乐,BGM")
    ap.add_argument("--max-sentence", type=int, default=20, help="单句台词汉字上限（2026-12 由 22 收紧）")
    ap.add_argument("--min-action", type=int, default=3, help="每集最少纯动作行")
    ap.add_argument("--min-turns", type=int, default=6, help="一场戏最少言语来回")
    ap.add_argument("--max-quote", type=int, default=40, help="引号内文字达到多少字算长段印刷文字")
    ap.add_argument("--paywall", type=int, default=0,
                    help="转化集集号（付费墙前最后一集/免费集末集），检查它有没有留住最强的钩子")
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    redline = DEFAULT_REDLINE
    if args.redline and Path(args.redline).exists():
        redline = [w.strip() for w in Path(args.redline).read_text(encoding="utf-8").splitlines() if w.strip()]

    cfg = {"min_han": args.min_han or int(200 * args.minutes),
           "max_han": args.max_han or int(450 * args.minutes),
           "max_scenes": args.max_scenes, "redline": redline,
           "max_sentence": args.max_sentence, "min_action": args.min_action,
           "min_turns": args.min_turns, "max_quote": args.max_quote,
           "form": args.form,
           "novel_han": tuple(int(x) for x in args.novel_han.split(",")),
           "novel_dial": tuple(float(x) for x in args.novel_dial.split(",")),
           "dial_lines": tuple(float(x) for x in args.dial_lines.split(",")),
           "max_sent_all": args.max_sent_all,
           "forbid": [w.strip() for w in args.forbid.split(",") if w.strip()]}

    eps = load(args.path)
    if not eps:
        print("没有读到任何一集，检查文件或标题格式（## 第1集 / EP01）。")
        return 1

    reports, fail_eps = [], []
    for num, body in eps:
        rep, fails, _ = analyse(num, body, cfg)
        reports.append(rep)
        if fails:
            fail_eps.append(num)

    nums = sorted(r["集号"] for r in reports)
    dup = sorted({n for n in nums if nums.count(n) > 1})
    gaps = []
    if args.episodes:
        gaps = [n for n in range(1, args.episodes + 1) if n not in set(nums)]

    card = [r for r in reports if r.get("卡点")]
    card_ratio = len(card) / len(reports)
    close = [r for r in reports if r.get("闭合点")]

    print(f"# 闸门报告\n")
    print(f"实测集数 **{len(reports)}**" + (f" / 目标 {args.episodes}" if args.episodes else ""))
    if dup:
        print(f"\n重复集号：{dup}")
    if gaps:
        print(f"\n缺集：{gaps[:20]}{' …' if len(gaps) > 20 else ''}")
    print("\n| 集 | 形态 | 汉字 | 场景 | 台词 | 心象 | 断点 | 最长句 | 动作 | 回合 | 心理 | 判定 |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in reports:
        novel = r["形态"] == "novel"
        scene = "—" if novel else str(r["场景数"])
        dial = f"字{r['台词字占比']:.0%}" if novel else f"{r['台词行占比']:.0%}"
        act = "—" if novel else str(r["动作行"])
        turn = "—" if novel else str(r["对话回合"])
        hook_cell = ("有·" + r["断点类型"]) if (r["断点"] and r["断点类型"]) else ("有" if r["断点"] else "无")
        if not novel and r["断点"] and not r["断点类型"]:
            hook_cell = "有·未标"
        print(f"| {r['集号']} | {'小说' if novel else '剧本'} | {r['汉字数']} | {scene} | {dial} | "
              f"{r['心象行占比']:.0%} | {hook_cell} | {r['最长句']}/{r['最长整句']} | "
              f"{act} | {turn} | {r['心理词']} | {r['判定']} |")

    bad = [r for r in reports if r["判定"] != "PASS"]
    if bad:
        print("\n## 需要返修")
        for r in bad:
            items = [d["项"] for d in r["明细"] if d["判定"] != "PASS"]
            owners = []
            for i in items:
                o = OWNER.get(i, "D4 单集")
                if o not in owners:
                    owners.append(o)
            print(f"- 第 {r['集号']} 集：{'、'.join(items)} → 回 {'；'.join(owners)}")

    led = [r for r in reports if r.get("账本数字")]
    if led:
        print("\n## 账本核对清单（机检只列不改，人工过一遍五项一致性）")
        for r in led:
            print(f"- 第 {r['集号']} 集：{'、'.join(r['账本数字'])}")

    print(f"\n## 汇总\n\n- FAIL 集：{fail_eps if fail_eps else '无'}")
    nv = sum(1 for r in reports if r["形态"] == "novel")
    if nv:
        print(f"- 形态分布：母本小说 {nv} 集 / 剧本 {len(reports) - nv} 集"
              + ("（小说体按 700—1700 字、台词 8%—30% 口径判，不判场景与动作）" if nv else ""))
    if len(reports) >= 10:
        print(f"- 强卡点集占比：{card_ratio:.0%}（目标 8%—20%；两集一单元制下按单元计，每单元 1 个）")
    else:
        print(f"- 强卡点集占比：{card_ratio:.0%}（样本 {len(reports)} 集，<10 集仅供参考）")
    if close:
        print(f"- 闭合集：{len(close)} 集（卡点：下，单元下集收口，不计入硬断点）")
    print(f"- 结论：{'不通过' if fail_eps or gaps else '通过'}")

    # --- 钩子类型轮换：连续三集同一类型 = 观众能预判，等于没钩子 ---
    typed = [r for r in reports if r["断点类型"]]
    runs, cur_run = [], []
    for r in sorted(typed, key=lambda x: x["集号"]):
        if cur_run and (r["断点类型"] != cur_run[-1]["断点类型"] or r["集号"] != cur_run[-1]["集号"] + 1):
            if len(cur_run) >= 3:
                runs.append(list(cur_run))
            cur_run = []
        cur_run.append(r)
    if len(cur_run) >= 3:
        runs.append(list(cur_run))
    if runs:
        print("\n## 钩子类型轮换告警（连续三集同型）")
        for run in runs:
            nums = f"{run[0]['集号']}—{run[-1]['集号']}"
            print(f"- 第 {nums} 集连续 {len(run)} 次「{run[0]['断点类型']}」型，换一类："
                  f"身份（有人不是他说的那个人）/ 情感（告白、拒绝、断裂）/ 认知（发现先前判断错了）")
    elif typed:
        print(f"\n- 钩子类型：{'、'.join(f'{r["集号"]}:{r["断点类型"]}' for r in typed[:20])}"
              + ("…" if len(typed) > 20 else "") + "（无连续三集同型）")

    # --- 转化集：付费墙/免费段末集，最强钩子必须落在它前一集 ---
    paywall_note = ""
    if args.paywall:
        target = args.paywall - 1
        prev = next((r for r in reports if r["集号"] == target), None)
        print(f"\n## 转化集检查（转化集 = 第 {args.paywall} 集）")
        if prev is None:
            print(f"- 第 {target} 集缺失，转化点无从检查：先补该集，再谈付费或追更设计。")
            paywall_note = f"缺第 {target} 集"
        else:
            strong = prev["断点"] and prev["断点类型"] in ("身份", "认知")
            print(f"- 第 {target} 集：断点 {'有' if prev['断点'] else '无'} · "
                  f"类型 {prev['断点类型'] or '未标'} · 判定 {'达标' if strong else '偏弱'}")
            if not prev["断点"]:
                print("- 无断点：观众到转化点没有必须点下一集的理由，回 D2 重排。")
                paywall_note = "前一集无断点"
            elif prev["断点类型"] not in ("身份", "认知"):
                print("- 类型偏弱：情感型适合中段，转化点优先用身份或认知型"
                      "（认知型最强，但要留可见证据给下一集）。")
                paywall_note = "前一集断点类型偏弱"
            else:
                print("- 达标：最强钩子落在转化集前一集，符合「卡在门刚推开」的位置要求。")
                paywall_note = "达标"

    if args.json:
        Path(args.json).write_text(json.dumps(
            {"集数": len(reports), "目标": args.episodes, "缺集": gaps, "重复": dup,
             "FAIL集": fail_eps, "卡点占比": round(card_ratio, 3),
             "转化集": args.paywall or None, "转化集检查": paywall_note,
             "钩子类型": {str(r["集号"]): r["断点类型"] for r in reports},
             "明细": reports},
            ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if (fail_eps or gaps) else 0


if __name__ == "__main__":
    sys.exit(main())
