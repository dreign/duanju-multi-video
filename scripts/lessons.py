# -*- coding: utf-8 -*-
"""经验库：把反复出现且已验证解决的问题沉淀成技能资产。

数据文件：lessons/lessons.tsv（UTF-8，制表符分隔）
字段：id date domain symptom cause fix verify scope status hits source

用法：
  python scripts/lessons.py list
  python scripts/lessons.py list --domain prompt --status confirmed
  python scripts/lessons.py add --domain prompt --symptom "..." --cause "..." --fix "..." \
         --verify "..." --scope "..." --source "三途/EP002/2026-12-19"
  python scripts/lessons.py hit --id L-0006
  python scripts/lessons.py promote --id L-0006
  python scripts/lessons.py rules
  python scripts/lessons.py stats
  python scripts/lessons.py check
  python scripts/lessons.py export
"""
import argparse
import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "lessons", "lessons.tsv")
MD = os.path.join(ROOT, "lessons", "经验库.md")

FIELDS = ["id", "date", "domain", "symptom", "cause", "fix", "verify", "scope", "status", "hits", "source"]
DOMAINS = ["prompt", "asset", "pipeline", "script", "check"]
STATUSES = ["candidate", "confirmed", "rule", "promoted"]
MAXLEN = {"symptom": 120, "cause": 200, "fix": 240, "verify": 160, "scope": 160}


def load():
    if not os.path.exists(DATA):
        return []
    rows = []
    with open(DATA, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.split("\t")
            if parts and parts[0] == "id":
                continue
            if len(parts) < len(FIELDS):
                parts += [""] * (len(FIELDS) - len(parts))
            rows.append(dict(zip(FIELDS, parts)))
    return rows


def save(rows):
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    with open(DATA, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(FIELDS) + "\n")
        for r in rows:
            f.write("\t".join(str(r.get(k, "")).replace("\t", " ").replace("\n", " ") for k in FIELDS) + "\n")


def next_id(rows):
    n = 0
    for r in rows:
        try:
            n = max(n, int(r["id"].split("-")[1]))
        except Exception:
            pass
    return f"L-{n + 1:04d}"


def fmt(rows, cols=("id", "domain", "status", "hits", "symptom")):
    if not rows:
        return "（空）"
    w = {c: max(len(c), *(len(str(r.get(c, ""))) for r in rows)) for c in cols}
    out = ["  ".join(c.ljust(w[c]) for c in cols)]
    for r in rows:
        out.append("  ".join(str(r.get(c, ""))[:60].ljust(w[c]) for c in cols))
    return "\n".join(out)


def cmd_add(a):
    rows = load()
    for k in ("symptom", "cause", "fix", "verify", "scope"):
        if not getattr(a, k):
            print(f"缺少 --{k}（七字段缺一不入库，见 references/self-learning.md）", file=sys.stderr)
            return 2
        if len(getattr(a, k)) > MAXLEN[k]:
            print(f"--{k} 超过 {MAXLEN[k]} 字，先压缩再入库", file=sys.stderr)
            return 2
    if a.domain not in DOMAINS:
        print(f"--domain 必须是 {'/'.join(DOMAINS)}", file=sys.stderr)
        return 2
    sig = a.symptom.strip().lower()
    for r in rows:
        if sig and sig in r["symptom"].strip().lower():
            print(f"疑似重复：{r['id']}  {r['symptom'][:60]}\n确属新的就换个 symptom 描述，或直接 hit --id {r['id']}", file=sys.stderr)
            return 3
    row = {
        "id": next_id(rows), "date": dt.date.today().isoformat(), "domain": a.domain,
        "symptom": a.symptom, "cause": a.cause, "fix": a.fix, "verify": a.verify,
        "scope": a.scope, "status": "candidate", "hits": "1", "source": a.source or "-",
    }
    rows.append(row)
    save(rows)
    export(rows)
    print(f"已入库 {row['id']}（candidate）。第 2 次出现时跑：lessons.py hit --id {row['id']}")
    return 0


def cmd_hit(a):
    rows = load()
    for r in rows:
        if r["id"] == a.id:
            r["hits"] = str(int(r["hits"] or 1) + 1)
            if r["status"] == "candidate" and int(r["hits"]) >= 2:
                r["status"] = "confirmed"
                print(f"{r['id']} 复发第 {r['hits']} 次 → confirmed（可以写进 D5/D6 的执行单约束）")
            else:
                print(f"{r['id']} hits={r['hits']} status={r['status']}")
            save(rows)
            export(rows)
            return 0
    print("no such id", file=sys.stderr)
    return 2


def cmd_promote(a):
    rows = load()
    for r in rows:
        if r["id"] == a.id:
            cur = r["status"]
            nxt = {"candidate": "confirmed", "confirmed": "rule", "rule": "promoted"}.get(cur)
            if not nxt:
                print(f"{r['id']} 已是 {cur}，无需再升")
                return 0
            r["status"] = nxt
            save(rows)
            export(rows)
            if nxt == "rule":
                print(f"{r['id']} → rule。下一步：把它写成一句可判定的硬规则，加进 SKILL.md 输出纪律或 craft-rules.md，然后 promote 到 promoted")
            else:
                print(f"{r['id']} → {nxt}")
            return 0
    print("no such id", file=sys.stderr)
    return 2


def cmd_list(a):
    rows = load()
    if a.domain:
        rows = [r for r in rows if r["domain"] == a.domain]
    if a.status:
        rows = [r for r in rows if r["status"] == a.status]
    print(fmt(rows))
    if a.full:
        for r in rows:
            print(f"\n[{r['id']}] {r['domain']}/{r['status']} hits={r['hits']} {r['date']}")
            for k in ("symptom", "cause", "fix", "verify", "scope", "source"):
                print(f"  {k}: {r[k]}")
    return 0


def cmd_rules(a):
    rows = [r for r in load() if r["status"] == "rule"]
    if not rows:
        print("（没有待写进 SKILL.md 的 rule）")
        return 0
    for r in rows:
        print(f"[{r['id']}] {r['fix']}")
    print("\n写进 SKILL.md 后：lessons.py promote --id <id>  标 promoted")
    return 0


def cmd_stats(a):
    rows = load()
    if not rows:
        print("（空）")
        return 0
    by = {}
    for r in rows:
        d = by.setdefault(r["domain"], {"n": 0, "hits": 0, "rule": 0})
        d["n"] += 1
        d["hits"] += int(r["hits"] or 1)
        d["rule"] += 1 if r["status"] in ("rule", "promoted") else 0
    print(f"总条目 {len(rows)}")
    print(f"{'domain':10} {'条目':>4} {'累计命中':>8} {'已成规则':>8}")
    for k, v in sorted(by.items()):
        print(f"{k:10} {v['n']:>4} {v['hits']:>8} {v['rule']:>8}")
    top = sorted(rows, key=lambda r: -int(r["hits"] or 1))[:5]
    print("\n复发榜：")
    for r in top:
        if int(r["hits"] or 1) >= 2:
            print(f"  {r['id']} hits={r['hits']} {r['status']:9} {r['symptom'][:56]}")
    return 0


def cmd_check(a):
    rows = load()
    bad = 0
    seen = {}
    for r in rows:
        for k in ("id", "domain", "symptom", "cause", "fix", "verify", "scope", "status"):
            if not r.get(k):
                print(f"[缺字段] {r['id']} -> {k}")
                bad += 1
        if r["domain"] not in DOMAINS:
            print(f"[域非法] {r['id']} -> {r['domain']}")
            bad += 1
        if r["status"] not in STATUSES:
            print(f"[状态非法] {r['id']} -> {r['status']}")
            bad += 1
        key = r["symptom"].strip().lower()
        if key in seen:
            print(f"[疑似重复] {r['id']} 与 {seen[key]}")
            bad += 1
        seen[key] = r["id"]
        for k, lim in MAXLEN.items():
            if len(r.get(k, "")) > lim:
                print(f"[过长] {r['id']}.{k} = {len(r[k])} > {lim}")
                bad += 1
        if any(x in r.get("source", "") for x in ("C:\\", "/Users/", "/home/")):
            print(f"[含绝对路径] {r['id']}.source")
            bad += 1
    print(f"\ncheck: {len(rows)} 条，问题 {bad}")
    return 0 if bad == 0 else 1


def export(rows=None):
    rows = rows if rows is not None else load()
    os.makedirs(os.path.dirname(MD), exist_ok=True)
    lines = ["# 经验库（自动生成，勿手改）", "",
             f"共 {len(rows)} 条。改内容用 `scripts/lessons.py`，本文件由脚本重写。", "",
             "| id | 域 | 状态 | 命中 | 表象 | 修法 |", "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        sx = r["symptom"].replace("|", "／")[:48]
        fx = r["fix"].replace("|", "／")[:60]
        lines.append(f"| {r['id']} | {r['domain']} | {r['status']} | {r['hits']} | {sx} | {fx} |")
    lines.append("")
    for r in rows:
        lines += [f"## {r['id']} · {r['symptom']}", "",
                  f"- 域／状态：{r['domain']} / {r['status']}（命中 {r['hits']} 次，首次记录 {r['date']}）",
                  f"- 根因：{r['cause']}", f"- 修法：{r['fix']}",
                  f"- 验证：{r['verify']}", f"- 边界：{r['scope']}", f"- 出处：{r['source']}", ""]
    with open(MD, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    return MD


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("add")
    p.add_argument("--domain", required=True)
    for k in ("symptom", "cause", "fix", "verify", "scope"):
        p.add_argument(f"--{k}", required=True)
    p.add_argument("--source", default="-")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("hit"); p.add_argument("--id", required=True); p.set_defaults(func=cmd_hit)
    p = sub.add_parser("promote"); p.add_argument("--id", required=True); p.set_defaults(func=cmd_promote)

    p = sub.add_parser("list")
    p.add_argument("--domain", choices=DOMAINS)
    p.add_argument("--status", choices=STATUSES)
    p.add_argument("--full", action="store_true")
    p.set_defaults(func=cmd_list)

    sub.add_parser("rules").set_defaults(func=cmd_rules)
    sub.add_parser("stats").set_defaults(func=cmd_stats)
    sub.add_parser("check").set_defaults(func=cmd_check)
    sub.add_parser("export").set_defaults(func=lambda a: print(export()))

    a = ap.parse_args()
    if not hasattr(a, "func"):
        ap.print_help()
        return 2
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
