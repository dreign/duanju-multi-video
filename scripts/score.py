#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多维短剧框架 v2 · 多 skill 评分合并（双签 / 极差 / 仲裁）

把不同校验 skill 的独立打分合并，按双签规则判定每集每维是否过闸，
并列出需要仲裁或返修的条目。

用法:
    python score.py --scores 评分/
    python score.py --scores a.json b.json --json 验收汇总.json
    python score.py --scores 评分/ --threshold 7 --fail-threshold 5 --spread 2

输入格式（每个文件）:
    {"项目":"三途","记录":[
        {"维度":"D4","集号":1,"评分人":"short-drama-review","分":8.0,"扣分项":["场景超5"]},
        {"维度":"D4","集号":1,"评分人":"screenwriter-skill","分":6.5,"扣分项":["钩子偏弱"]}
    ]}
也接受顶层直接是记录数组，或 {"记录": [...]} 单条。

退出码: 0 = 全部 PASS; 1 = 存在返修 / 仲裁 / 换主笔 / 单签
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", nargs="+", required=True, help="评分 JSON 文件或目录")
    ap.add_argument("--threshold", type=float, default=7.0)
    ap.add_argument("--fail-threshold", type=float, default=5.0)
    ap.add_argument("--spread", type=float, default=2.0)
    ap.add_argument("--json", default="")
    args = ap.parse_args()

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


if __name__ == "__main__":
    sys.exit(main())
