#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""项目产出核对 · 移植自 short-drama-matrix 的 validate 思路

执行单上写了八维要产出什么，但"写了"不等于"落了"。本脚本按项目目录核对
关键产出是否存在、是否为空，硬项缺失即阻断（退出码 2），软项缺失只提醒。

与 gate.py 的分工：gate.py 判"稿子内容合不合格"，本脚本判"东西齐不齐"。
先齐，再谈合格。

用法:
    python checkup.py <项目目录> --ep 001 --out 产出核对.md
    python checkup.py . --ep EP001 --json 核对报告.json

退出码: 0 PASS/WARN; 2 BLOCK（硬项缺失或为空）
"""
import argparse
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# (维度, 候选相对路径（可多个，命中任一即可）, 硬/软, 说明)
CHECKS = [
    ("D0", ["00-对标情报卡.md"], "软", "对标情报卡（试水可省）"),
    ("D1", ["01-定位与命题.md"], "硬", "定位与命题"),
    ("D2", ["02-分集大纲.md"], "硬", "分集大纲"),
    ("D3", ["03-人物圣经.md"], "硬", "人物圣经与资产编号"),
    ("D4", ["04-剧本/{ep}.md", "剧本/{ep}.md"], "硬", "本集剧本"),
    ("D5", ["05-分镜", "分镜"], "硬", "分镜目录"),
    ("D6", ["06-生产台账.md", "生产台账.md"], "软", "生产台账"),
    ("D6", ["06-抽卡台账.csv", "抽卡台账.csv"], "软", "抽卡台账"),
    ("D7", ["07-验收报告.md", "验收报告.md"], "软", "验收报告"),
    ("D7", ["07-合规报告.json", "07-合规报告.md", "合规报告.json"], "软", "合规报告"),
]


def ep_variants(ep):
    """EP001 / 001 / 1 都要能对上。"""
    raw = str(ep).strip()
    digits = "".join(ch for ch in raw if ch.isdigit()) or "1"
    n = str(int(digits))
    return {raw, "EP" + digits.zfill(3), "EP" + n, "EP" + digits, digits.zfill(3), n}


def check_dir(path, ep):
    """目录类产出：存在、非空、且含本集文件。"""
    if not path.is_dir():
        return False, "不是目录"
    files = [f for f in path.rglob("*") if f.is_file()]
    if not files:
        return False, "目录为空"
    names = ep_variants(ep)
    hit = [f for f in files if any(v and v in f.name for v in names)]
    if not hit:
        return False, "目录内找不到第 %s 集文件" % ep
    return True, "%d 个文件，本集 %d 个" % (len(files), len(hit))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--ep", default="001")
    ap.add_argument("--out", default="")
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    root = Path(args.project).resolve()
    if not root.is_dir():
        print("项目目录不存在：%s" % root)
        return 2

    rows = []
    for dim, cands, level, label in CHECKS:
        status, detail = False, "全部候选路径都不存在：%s" % "、".join(cands)
        for c in cands:
            rel = c.replace("{ep}", "%s" % args.ep)
            rel = rel.replace("EP{ep}", "EP" + str(args.ep).zfill(3))
            p = root / rel
            if not p.exists():
                continue
            if p.is_dir():
                status, detail = check_dir(p, args.ep)
                break
            size = p.stat().st_size
            if size == 0:
                status, detail = False, "文件为空"
                break
            status, detail = True, "%d 字节" % size
            break
        rows.append({"dim": dim, "label": label, "level": level,
                     "ok": status, "detail": detail})

    errors = ["[%s] %s：%s" % (r["dim"], r["label"], r["detail"])
              for r in rows if not r["ok"] and r["level"] == "硬"]
    warns = ["[%s] %s：%s" % (r["dim"], r["label"], r["detail"])
             for r in rows if not r["ok"] and r["level"] == "软"]

    verdict = "BLOCK" if errors else ("WARN" if warns else "PASS")

    L = ["# 产出核对 · %s" % root.name, "",
         "> 集号：%s · 判定：**%s**" % (args.ep, verdict), "",
         "| 维度 | 产出 | 级别 | 状态 | 说明 |", "| --- | --- | --- | --- | --- |"]
    for r in rows:
        st = "PASS" if r["ok"] else ("**缺**" if r["level"] == "硬" else "缺")
        L.append("| %s | %s | %s | %s | %s |" % (r["dim"], r["label"], r["level"], st, r["detail"]))
    L.append("")
    if errors:
        L.append("## 阻断项（硬）")
        L.append("")
        L += ["- " + e for e in errors]
        L.append("")
        L.append("硬项缺失不许往下走：没有人物圣经就不写第一集，没有分集大纲就不批量。")
        L.append("")
    if warns:
        L.append("## 提醒项（软）")
        L.append("")
        L += ["- " + w for w in warns]
        L.append("")
    L.append("## 口径")
    L.append("")
    L.append("- 本脚本只判存在性与非空，不判内容；内容质量走 `gate.py` + 双签。")
    L.append("- 硬项 = 缺了会让下游全部作废的产出；软项 = 可以后补但不该缺。")
    L.append("- 目录类产出（剧本/分镜）额外核对是否含本集文件。")

    text = "\n".join(L) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print("已生成核对报告：%s" % args.out)
    else:
        print(text)

    payload = {"project": str(root), "episode": args.ep, "verdict": verdict,
               "errors": errors, "warnings": warns,
               "rows": rows}
    if args.json:
        Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已生成 JSON：%s" % args.json)

    print("判定：%s；硬项缺 %d；软项缺 %d" % (verdict, len(errors), len(warns)))
    return 2 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
