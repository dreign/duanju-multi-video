#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抽卡台账核算 · D6 必跑

抽卡（批量出视频/出图再筛）是短剧生产里最贵的环节：一条 15 秒约 20 元，
100 分钟正片约 400 条素材，废片也计费。没有台账，就等于不设预算。

本脚本读 CSV 台账，算命中率、废片成本、有效单条成本，并指出哪些镜头
应该退回 D5 改提示词，而不是继续抽。

CSV 表头（顺序不限，必须有前七列）:
    镜号,集号,模型,提示词版本,尝试次数,可用条数,单条成本,备注

用法:
    python shots.py 06-抽卡台账.csv --budget 30000 --out 06-抽卡核算.md
    python shots.py 06-抽卡台账.csv --min-hit 0.15 --json 抽卡核算.json

退出码: 0 PASS/WARN; 1 FAIL
"""
import argparse
import csv
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

COLS = ["镜号", "集号", "模型", "提示词版本", "尝试次数", "可用条数", "单条成本"]


def load(path):
    rows, bad = [], []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        head = [h.strip() for h in (rd.fieldnames or [])]
        lack = [c for c in COLS if c not in head]
        if lack:
            return [], [f"表头缺列：{'、'.join(lack)}"]
        for i, r in enumerate(rd, 2):
            r = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
            if not r.get("镜号"):
                continue
            try:
                try_n = int(float(r["尝试次数"] or 0))
                ok_n = int(float(r["可用条数"] or 0))
                cost = float(r["单条成本"] or 0)
            except ValueError:
                bad.append(f"第 {i} 行（{r.get('镜号')}）数字非法")
                continue
            if try_n < 0 or ok_n < 0 or cost < 0:
                bad.append(f"第 {i} 行（{r.get('镜号')}）出现负数")
                continue
            if ok_n > try_n:
                bad.append(f"第 {i} 行（{r.get('镜号')}）可用条数大于尝试次数")
                continue
            rows.append({
                "镜号": r["镜号"], "集号": r.get("集号", ""), "模型": r.get("模型", ""),
                "版本": r.get("提示词版本", ""), "尝试": try_n, "可用": ok_n,
                "单价": cost, "备注": r.get("备注", ""),
                "命中率": (ok_n / try_n) if try_n else 0.0,
                "花费": try_n * cost,
            })
    return rows, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ledger")
    ap.add_argument("--budget", type=float, default=0.0, help="本批预算（元），0 表示不判")
    ap.add_argument("--min-hit", type=float, default=0.125, help="最低命中率，默认 1/8")
    ap.add_argument("--max-tries", type=int, default=8,
                    help="单镜最大尝试次数，默认 8；0 表示不判")
    ap.add_argument("--out", default="")
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    p = Path(args.ledger)
    if not p.exists():
        print(f"台账不存在：{p}")
        return 1

    rows, bad = load(p)
    fails = list(bad)
    warns = []

    total_try = sum(r["尝试"] for r in rows)
    total_ok = sum(r["可用"] for r in rows)
    total_cost = sum(r["花费"] for r in rows)
    overall = (total_ok / total_try) if total_try else 0.0
    unit = (total_cost / total_ok) if total_ok else 0.0

    low = [r for r in rows if r["尝试"] and r["命中率"] < args.min_hit]
    idle = [r for r in rows if r["尝试"] == 0]
    gap = [r for r in rows if r["尝试"] > 0 and r["可用"] == 0]
    over = [r for r in rows if args.max_tries and r["尝试"] > args.max_tries]

    if not rows:
        fails.append("台账没有有效镜头行")
    if args.budget and total_cost > args.budget:
        fails.append(f"花费 {total_cost:.0f} 元超预算 {args.budget:.0f} 元")
    if over:
        fails.append(f"{len(over)} 个镜头超过单镜最大重试 {args.max_tries} 次："
                     + "、".join(f"{r['镜号']}({r['尝试']})" for r in over[:8])
                     + "；超限改剧本/机位，不加钱硬抽")
    if low:
        warns.append(f"{len(low)} 个镜头命中率低于 {args.min_hit:.1%}")
    if gap:
        warns.append(f"{len(gap)} 个镜头抽了但一条没用：{'、'.join(r['镜号'] for r in gap[:8])}")
    if idle:
        warns.append(f"{len(idle)} 个镜头尚未开工")

    verdict = "FAIL" if fails else ("WARN" if warns else "PASS")

    L = []
    L.append("# 抽卡核算 · D6")
    L.append("")
    L.append(f"> 台账：`{p.name}` · 判定：**{verdict}**")
    L.append("")
    L.append("## 汇总")
    L.append("")
    L.append("| 项 | 值 |")
    L.append("| --- | --- |")
    L.append(f"| 镜头数 | {len(rows)} |")
    L.append(f"| 总尝试 / 可用 | {total_try} / {total_ok} |")
    L.append(f"| 整体命中率 | {overall:.1%}（阈值 {args.min_hit:.1%}） |")
    L.append(f"| 累计花费 | {total_cost:.0f} 元"
             + (f"（预算 {args.budget:.0f} 元，占用 {total_cost/args.budget:.0%}）" if args.budget else "") + " |")
    L.append(f"| 有效单条成本 | {unit:.1f} 元 |")
    L.append(f"| 废片占比 | {(1 - overall):.1%} |")
    if args.max_tries:
        L.append(f"| 单镜最大重试 | {args.max_tries} 次，超限 {len(over)} 镜 |")
    L.append("")

    if low:
        L.append(f"## 退回 D5 改提示词（命中率 < {args.min_hit:.1%}）")
        L.append("")
        L.append("| 镜号 | 集 | 模型 | 版本 | 尝试 | 可用 | 命中率 | 花费 |")
        L.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for r in sorted(low, key=lambda x: x["命中率"]):
            L.append(f"| {r['镜号']} | {r['集号']} | {r['模型']} | {r['版本']} | "
                     f"{r['尝试']} | {r['可用']} | {r['命中率']:.2f} | {r['花费']:.0f} |")
        L.append("")
        L.append("这些镜头**先改分镜与提示词再抽**：加参考图、拆镜、换模型，都不如先把提示词写对。"
                 "同一镜头连续两版命中率仍低于阈值，回 D5 重排，不要加预算硬抽。")
        L.append("")

    if fails or warns:
        L.append("## 问题")
        L.append("")
        for f in fails:
            L.append(f"- FAIL：{f}")
        for w in warns:
            L.append(f"- WARN：{w}")
        L.append("")

    L.append("## 口径")
    L.append("")
    L.append("- 命中率 = 可用条数 / 尝试次数；废片同样计费。")
    L.append("- 有效单条成本 = 总花费 / 可用条数，这才是报价时该用的数字。")
    L.append("- 抽卡预算占制作总成本超过 40%，先回 D5 改分镜，不是加钱。")

    text = "\n".join(L) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"已生成核算报告：{args.out}")
    else:
        print(text)

    payload = {
        "verdict": verdict,
        "shots": len(rows),
        "attempts": total_try,
        "usable": total_ok,
        "hit_rate": round(overall, 4),
        "cost": round(total_cost, 2),
        "unit_cost": round(unit, 2),
        "budget": args.budget or None,
        "low_hit": [r["镜号"] for r in low],
        "fails": fails,
        "warns": warns,
    }
    if args.json:
        Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已生成 JSON：{args.json}")

    print(f"判定：{verdict}；镜头 {len(rows)}；整体命中率 {overall:.1%}；花费 {total_cost:.0f} 元")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
