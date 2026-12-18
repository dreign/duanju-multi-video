#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多维短剧框架 v2.6 · 评分与取舍

三种模式：
  sign   多 skill 双签合并（默认）：同一稿多人打分 → PASS / 返修 / 仲裁 / 换主笔
  bench  多稿同题横向比较：逐维打分 → 加权总分 / 短板 / 融合方案 / 结论
  pick   skill、模型、工具选型：能力维度对照 → 强项短板 / 推荐组合

用法:
    python score.py --scores 评分/
    python score.py --scores a.json b.json --json 验收汇总.json
    python score.py --mode bench --bench 评分/bench-EP001.json --json 择优报告.json
    python score.py --mode pick  --bench 评分/pick-三仓库.json

sign 模式输入格式（每个文件）:
    {"项目":"三途","记录":[
        {"维度":"D4","集号":1,"评分人":"short-drama-review","分":8.0,"扣分项":["场景超5"]},
        {"维度":"D4","集号":1,"评分人":"screenwriter-skill","分":6.5,"扣分项":["钩子偏弱"]}
    ]}

bench / pick 输入格式:
    {"题面":"EP001 单集剧本","候选项":[
        {"名":"A-short-drama-write","来源":"short-drama-write",
         "分":{"hook_payoff":12,"causality":10,"character":9,"dialogue_action":11,
               "visual_drama":7,"pacing":7,"fidelity":7,"genre_fit":6,"delivery":3,"continuity":2},
         "过拟合":["forced_deadline"],
         "证据":{"hook_payoff":"开场三秒只给一只悬空的手"}}
    ]}

退出码: 0 = 全部 PASS / 有明确优选; 1 = 存在返修 / 仲裁 / 换主笔 / 单签 / 短板未补
"""
import argparse
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ORDER = {f"D{i}": i for i in range(8)}

# 质量维度（eval-matrix.md 第一节），满分合计 100
Q_DIMS = [
    ("hook_payoff", 15, "钩子与回报"),
    ("causality", 15, "因果与代价"),
    ("character", 12, "人物与关系"),
    ("dialogue_action", 15, "台词与动作"),
    ("visual_drama", 10, "可拍性"),
    ("pacing", 10, "节奏与留存"),
    ("fidelity", 8, "题面保真"),
    ("genre_fit", 8, "题材适配"),
    ("delivery", 4, "台词投喂度"),
    ("continuity", 3, "连戏与锚定"),
]
# 选型维度（第七节）
P_DIMS = [
    ("coverage", 20, "覆盖阶段"),
    ("contract", 15, "产出契约"),
    ("judgeable", 15, "可判定性"),
    ("composable", 15, "组合性"),
    ("anti_drift", 15, "抗漂移"),
    ("cost", 10, "成本"),
    ("maintain", 10, "可维护"),
]
OVERFIT_PENALTY = 2          # 每个过拟合标签扣分
SHORT_BOARD = 0.5            # 低于满分的 50% 判短板
FUSE_GAIN = 3.0              # 融合收益门槛
TIE_GAP = 3.0                # 总分差小于此判平

ROUTE = {
    "hook_payoff": "D2 结构 / D4 单集 · sd-script-engine 重排钩子，short-drama-write 重写开场三秒",
    "causality": "D3 人物 + D2 · sd-script-engine 补动机与代价账本",
    "character": "D3 · novel-characters ‖ sd-script-engine 扇出",
    "dialogue_action": "D4 · short-drama-write → humanizer 去 AI 味",
    "visual_drama": "D5 · sd-storyboard-engine 改机位，把信息换成可见动作",
    "pacing": "D2 · sd-decision-engine 重排节拍，砍重复信息",
    "fidelity": "第 0 步 · 回锁参数，题面与禁区重写",
    "genre_fit": "D1/D2 · 换题材契约写法，参照 craft-rules.md 钩子类型学",
    "delivery": "D4 · 拆气口砍字，按帧重算语速",
    "continuity": "D3/D5 · 补资产锚定句，回造型锁定句",
}



def load_records(paths):
    records, sources = [], []
    for p in paths:
        path = Path(p)
        files = sorted(path.glob("*.json")) if path.is_dir() else [path]
        for f in files:
            if not f.exists():
                print(f"[跳过] 找不到 {f}")
                continue
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                print(f"[跳过] {f} 不是合法 JSON：{e}")
                continue
            items = data.get("记录") if isinstance(data, dict) else data
            if isinstance(items, dict):
                items = [items]
            if not isinstance(items, list):
                print(f"[跳过] {f} 结构不认识")
                continue
            for it in items:
                if isinstance(it, dict) and "分" in it:
                    it = dict(it)
                    it.setdefault("来源文件", f.name)
                    records.append(it)
            sources.append(str(f))
    return records, sources


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def judge(scores, threshold, fail_threshold, spread):
    if len(scores) < 2:
        return "单签（不合格）", "补第二名校验独立打分，不许同一 skill 打两次"
    lo, hi = min(scores), max(scores)
    if lo < fail_threshold:
        return "换主笔", "有签 <5，整维换主笔重写，不复用旧稿段落"
    if lo < threshold:
        return "返修", "低分方复检：修完只回给打低分的那一方"
    if hi - lo > spread:
        return "仲裁", "两签都过但极差 >2，交仲裁 skill 三选一裁决"
    return "PASS", "—"


def run_sign(args):
    records, sources = load_records(args.scores)
    if not records:
        print("没有读到任何评分记录。检查 --scores 路径与 JSON 结构。")
        return 1

    groups = {}
    dropped = []
    for r in records:
        dim = str(r.get("维度", "")).strip()
        ep = r.get("集号")
        who = str(r.get("评分人", "")).strip()
        score = num(r.get("分"))
        if not dim or ep is None or not who or score is None:
            dropped.append(r)
            continue
        key = (dim, ep)
        slot = groups.setdefault(key, {"分": {}, "扣分项": {}, "细项": {}})
        if who in slot["分"]:
            dropped.append({"原因": "重复评分人，取后者", **r})
        slot["分"][who] = score
        slot["扣分项"][who] = r.get("扣分项") or []
        if r.get("细项"):
            slot["细项"][who] = r["细项"]

    rows, need_arb, need_fix, need_swap, single = [], [], [], [], []
    for (dim, ep) in sorted(groups, key=lambda k: (ORDER.get(k[0], 99), str(k[1]))):
        slot = groups[(dim, ep)]
        scores = list(slot["分"].values())
        verdict, action = judge(scores, args.threshold, args.fail_threshold, args.spread)
        avg = sum(scores) / len(scores)
        gap = (max(scores) - min(scores)) if len(scores) > 1 else 0.0
        items = []
        for who, lst in slot["扣分项"].items():
            for it in lst:
                if it not in items:
                    items.append(it)
        rows.append({
            "维度": dim, "集号": ep,
            "各签": {k: round(v, 1) for k, v in slot["分"].items()},
            "均值": round(avg, 2), "极差": round(gap, 1),
            "判定": verdict, "动作": action, "扣分项": items,
        })
        if verdict == "仲裁":
            need_arb.append((dim, ep))
        elif verdict == "返修":
            need_fix.append((dim, ep))
        elif verdict == "换主笔":
            need_swap.append((dim, ep))
        elif verdict.startswith("单签"):
            single.append((dim, ep))

    total = len(rows)
    passed = sum(1 for r in rows if r["判定"] == "PASS")

    print("# 验收汇总\n")
    print(f"评分文件：{len(sources)} 份 · 评分记录：{len(records)} 条 · 组合：{total} 个\n")
    print("| 维度 | 集 | 各签 | 均值 | 极差 | 判定 |")
    print("| --- | --- | --- | --- | --- | --- |")
    for r in rows:
        sign = " / ".join(f"{k} {v}" for k, v in r["各签"].items())
        print(f"| {r['维度']} | {r['集号']} | {sign} | {r['均值']} | {r['极差']} | {r['判定']} |")

    if need_arb or need_fix or need_swap or single:
        print("\n## 待处理\n")
        for r in rows:
            if r["判定"] == "PASS":
                continue
            label = (f"{r['维度']} 第 {r['集号']} 集"
                     if isinstance(r["集号"], int) else f"{r['维度']} {r['集号']}")
            print(f"- **{label}** → {r['判定']}：{r['动作']}")
            if r["扣分项"]:
                print(f"  - 扣分项：{'、'.join(r['扣分项'])}")

    if dropped:
        print("\n## 被剔除的记录\n")
        for d in dropped[:10]:
            print(f"- {json.dumps(d, ensure_ascii=False)[:160]}")

    print("\n## 汇总\n")
    print(f"- PASS：{passed}/{total}（{passed/max(1,total):.0%}）")
    print(f"- 待仲裁：{len(need_arb)}；返修：{len(need_fix)}；换主笔：{len(need_swap)}；单签：{len(single)}")
    verdict = "通过" if passed == total else "不通过"
    print(f"- 结论：{verdict}")

    if args.json:
        Path(args.json).write_text(json.dumps({
            "阈值": {"双签下限": args.threshold, "换主笔线": args.fail_threshold, "极差上限": args.spread},
            "组合数": total, "PASS": passed,
            "待仲裁": need_arb, "返修": need_fix, "换主笔": need_swap, "单签": single,
            "明细": rows, "剔除": dropped,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写出：{args.json}")

    return 0 if passed == total else 1


def load_bench(path):
    p = Path(path)
    if p.is_dir():
        cands = sorted(p.glob("*.json"))
        if not cands:
            raise SystemExit(f"{path} 里没有 json")
        p = cands[0]
    if not p.exists():
        raise SystemExit(f"找不到 {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    items = data.get("候选项") or data.get("candidates") or data
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list) or not items:
        raise SystemExit("bench 文件里没有候选项")
    return data, items


def run_matrix(args):
    """bench / pick 共用：多候选 × 多维矩阵 → 总分 / 短板 / 融合 / 结论。"""
    dims = Q_DIMS if args.mode == "bench" else P_DIMS
    total_full = sum(w for _, w, _ in dims)
    data, items = load_bench(args.bench)

    rows = []
    for it in items:
        name = str(it.get("名") or it.get("name") or "?").strip()
        raw = it.get("分") or it.get("scores") or {}
        scores, missing, bad = {}, [], []
        for code, full, _ in dims:
            v = num(raw.get(code))
            if v is None:
                missing.append(code)
                scores[code] = 0.0
            elif v < 0 or v > full:
                bad.append(f"{code}={v}")
                scores[code] = max(0.0, min(v, full))
            else:
                scores[code] = v
        flags = it.get("过拟合") or it.get("overfit") or []
        flags = [f for f in flags if isinstance(f, str)]
        sub = sum(scores.values())
        penalty = OVERFIT_PENALTY * len(flags)
        total = round(sub - penalty, 1)
        shorts = [c for c, full, _ in dims if scores[c] < full * SHORT_BOARD]
        rows.append(dict(name=name, src=str(it.get("来源", "")), scores=scores,
                         sub=round(sub, 1), penalty=penalty, total=total,
                         flags=flags, shorts=shorts, missing=missing, bad=bad,
                         evidence=it.get("证据") or {}))

    rows.sort(key=lambda r: -r["total"])
    head = "# " + ("择优报告" if args.mode == "bench" else "选型报告") + "\n"
    print(head)
    print(f"题面：{data.get('题面', '—')}　候选：{len(rows)}　维度：{len(dims)}（满分 {total_full}）\n")

    print("## 逐维对照\n")
    print("| 维度 | 满分 | " + " | ".join(r["name"] for r in rows) + " | 最优 |")
    print("| --- | ---: | " + " | ".join("---:" for _ in rows) + " | --- |")
    best = {}
    for code, full, label in dims:
        vals = [r["scores"][code] for r in rows]
        top = max(vals)
        winners = [r["name"] for r in rows if r["scores"][code] == top]
        best[code] = (top, winners, full)
        cells = " | ".join(f"{v:g}" if v != top else f"**{v:g}**" for v in vals)
        flat = "平" if len(winners) > 1 else winners[0]
        print(f"| {label} `{code}` | {full} | {cells} | {flat} |")

    print("\n## 总分\n")
    print("| 候选 | 来源 | 维度小计 | 过拟合扣分 | 总分 | 短板 |")
    print("| --- | --- | ---: | ---: | ---: | --- |")
    for r in rows:
        print(f"| {r['name']} | {r['src'] or '—'} | {r['sub']} | -{r['penalty']} | **{r['total']}** | "
              f"{'、'.join(r['shorts']) if r['shorts'] else '无'} |")

    if any(r["missing"] or r["bad"] for r in rows):
        print("\n### 数据问题\n")
        for r in rows:
            if r["missing"]:
                print(f"- {r['name']} 缺维度（按 0 计）：{'、'.join(r['missing'])}")
            if r["bad"]:
                print(f"- {r['name']} 分数越界已夹紧：{'、'.join(r['bad'])}")

    if len(rows) > 1:
        fuse = sum(best[c][0] for c, _, _ in dims)
        top_total = rows[0]["total"]
        gain = round(fuse - top_total, 1)
        pick = args.mode == "pick"
        print("\n## " + ("推荐组合" if pick else "融合方案") + "\n")
        print(f"逐维取优理论分：**{fuse:g}**；最优单项 {top_total:g}；"
              f"{'组合' if pick else '融合'}收益 **{gain:g}**\n")
        picks = []
        for code, full, label in dims:
            top, winners, _ = best[code]
            if len(winners) == 1 and winners[0] != rows[0]["name"]:
                picks.append(f"- {label}取 **{winners[0]}**（{top:g}/{full}）")
        if picks:
            print("可从其他候选取的强项：")
            print("\n".join(picks))
        else:
            print(f"{rows[0]['name']} 在每一维都不落后，没有可取的强项。")
        print()
        if pick:
            print(f"**建议组合**：收益 {gain:g}。按「谁强在哪用谁」配班——主笔取覆盖与契约高的，"
                  f"校验取可判定性高的，锚定取抗漂移高的。")
        elif gain >= FUSE_GAIN and not any(r["shorts"] for r in rows):
            print(f"**建议融合**：收益 {gain:g} ≥ {FUSE_GAIN:g} 且两稿均无短板，拼完必须整稿复检接口处。")
        elif gain >= FUSE_GAIN:
            print(f"**先补短板再谈融合**：收益够（{gain:g}），但有候选存在短板，短板不过关的稿不许参与融合。")
        else:
            print(f"**不建议融合**：收益 {gain:g} < {FUSE_GAIN:g}，拼接风险大于收益，直接用最高分稿。")

    print("\n## 结论\n")
    if len(rows) > 1 and rows[0]["total"] - rows[1]["total"] < TIE_GAP:
        print(f"前两名分差 {round(rows[0]['total'] - rows[1]['total'], 1)} < {TIE_GAP:g}，判 **TIE**，"
              f"不硬选：{rows[0]['name']} / {rows[1]['name']} 需换位复评一次再定。")
    else:
        print(f"优选 **{rows[0]['name']}**（{rows[0]['total']:g} 分）。")

    shorts = [(r["name"], c) for r in rows for c in r["shorts"]]
    if shorts:
        print("\n### 短板回填\n")
        seen = set()
        for name, c in shorts:
            if (name, c) in seen:
                continue
            seen.add((name, c))
            label = next(l for code, _, l in dims if code == c)
            print(f"- **{name}** 的 {label} `{c}` 低于该维 50% → 回 {ROUTE.get(c, '对应工序维')}")
        print("\n短板优先于取优：一稿有短板，另一稿的强项也救不了它。同一维连续 2 轮补不上即熔断换主笔。")
    else:
        print("\n无短板项。")

    if args.json:
        Path(args.json).write_text(json.dumps({
            "模式": args.mode, "题面": data.get("题面", ""),
            "维度": [{"代码": c, "满分": w, "名": l} for c, w, l in dims],
            "候选": [{"名": r["name"], "来源": r["src"], "分": r["scores"],
                      "小计": r["sub"], "过拟合扣分": r["penalty"], "总分": r["total"],
                      "短板": r["shorts"], "过拟合": r["flags"]} for r in rows],
            "优选": rows[0]["name"], "融合收益": round(sum(best[c][0] for c, _, _ in dims) - rows[0]["total"], 1),
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写出：{args.json}")

    return 0 if not shorts else 1


def main():
    ap = argparse.ArgumentParser(description="多维短剧框架 · 评分与取舍")
    ap.add_argument("--mode", choices=["sign", "bench", "pick"], default="sign",
                    help="sign 双签合并 / bench 多稿比较 / pick 选型")
    ap.add_argument("--scores", nargs="+", help="sign 模式：评分 JSON 文件或目录")
    ap.add_argument("--bench", default="", help="bench / pick 模式：候选矩阵 JSON")
    ap.add_argument("--threshold", type=float, default=7.0)
    ap.add_argument("--fail-threshold", type=float, default=5.0)
    ap.add_argument("--spread", type=float, default=2.0)
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    if args.mode in ("bench", "pick"):
        if not args.bench:
            ap.error("--mode %s 需要 --bench" % args.mode)
        return run_matrix(args)
    if not args.scores:
        ap.error("sign 模式需要 --scores")
    return run_sign(args)


if __name__ == "__main__":
    sys.exit(main())
