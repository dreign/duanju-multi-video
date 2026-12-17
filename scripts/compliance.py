#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""上线合规清单机检 · D7 第五道闸

剧本过闸不等于能上线。本脚本判结构性条件：备案、AI 标识、平台规格、授权链，
并对剧本目录做一遍六大红线词扫描（只报 WARN，人工判定才算数）。

配置样例见 assets/compliance.example.json。

用法:
    python compliance.py assets/compliance.example.json --text 04-剧本/ --out 07-合规报告.md
    python compliance.py 项目合规.json --text 04-剧本/ --json 07-合规报告.json

退出码: 0 PASS/WARN; 1 FAIL
"""
import argparse
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 六大红线：词表只作线索，命中必须人工判定
REDLINES = {
    "超自然金手指": ["系统提示", "签到", "金手指", "面板", "掉宝", "无敌"],
    "以暴制暴": ["私刑", "打死他", "杀了他", "剁了", "绑起来打", "活埋"],
    "血腥暴力": ["血泊", "血浆", "断肢", "开膛", "割喉", "尸块"],
    "人格羞辱": ["舔鞋", "扒光", "游街", "狗一样", "跪下磕头"],
    "隐私侵犯": ["人肉", "开房记录", "偷拍", "调监控", "查他手机"],
    "交通暴力": ["飙车", "别车", "闯红灯", "醉驾", "撞死"],
}

FORBID_THEME = ["养小鬼", "下降头", "缅北", "邪术"]

# 2026-09-01 起施行的《微短剧发展管理办法》（广电总局令第 16 号）特殊题材清单
# 命中任一即归一类，无论投资多少
SPECIAL_THEME = ["政治", "军事", "外交", "国家安全", "统战", "民族", "宗教", "司法", "公安"]


def classify(cfg):
    """按题材 × 投资额 × 制作方式判一/二/三类。返回 (类别, 依据)；0 表示信息不全。"""
    themes = [t for t in (cfg.get("special_theme") or []) if str(t).strip()]
    inv = float(cfg.get("investment_wan") or 0)
    is_ai = bool(cfg.get("is_ai"))
    if themes:
        return 1, "特殊题材（" + "、".join(themes) + "）一律归一类，与投资额无关"
    if inv <= 0:
        return 0, "投资额未填，无法判类"
    if is_ai:
        if inv >= 80:
            return 1, f"AI 微短剧投资 {inv:.0f} 万 ≥80 万"
        if inv >= 30:
            return 2, f"AI 微短剧投资 {inv:.0f} 万（30—80 万）"
        return 3, f"AI 微短剧投资 {inv:.0f} 万（<30 万）"
    if inv >= 300:
        return 1, f"真人微短剧投资 {inv:.0f} 万 ≥300 万"
    if inv >= 100:
        return 2, f"真人微短剧投资 {inv:.0f} 万（100—300 万）"
    return 3, f"真人微短剧投资 {inv:.0f} 万（<100 万）"


def parse_res(s):
    m = re.search(r"(\d{3,5})\s*[x×*]\s*(\d{3,5})", str(s or ""))
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def scan_text(paths):
    hits = []
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files += sorted(x for x in p.rglob("*.md"))
        elif p.exists():
            files.append(p)
    for f in files:
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except Exception:
            continue
        for i, line in enumerate(lines, 1):
            for cat, words in REDLINES.items():
                for w in words:
                    if w in line:
                        hits.append((f.name, i, cat, w, line.strip()[:40]))
            for w in FORBID_THEME:
                if w in line:
                    hits.append((f.name, i, "争议题材", w, line.strip()[:40]))
    return hits, len(files)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--text", nargs="*", default=[], help="剧本目录或文件，扫红线词")
    ap.add_argument("--out", default="")
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    cp = Path(args.config)
    if not cp.exists():
        print(f"配置不存在：{cp}")
        return 1
    cfg = json.loads(cp.read_text(encoding="utf-8"))

    fails, warns, oks = [], [], []

    def chk(ok, item, detail, hard=True):
        (oks if ok else (fails if hard else warns)).append((item, detail))

    chk(bool(str(cfg.get("record_no") or "").strip()), "备案号",
        str(cfg.get("record_no") or "缺，先备案后上线"))

    # 2026-09-01 新规：先判类，再判该类要哪张证；判错类等于走错流程
    cat, basis = classify(cfg)
    if cat == 0:
        warns.append(("分类判定", basis + "；立项即判，别等成片再发现要许可证"))
    else:
        oks.append((f"分类：第 {cat} 类", basis))
        if cat == 1:
            chk(bool(str(cfg.get("license_no") or "").strip()), "一类《微短剧发行许可证》",
                str(cfg.get("license_no") or "缺；一类须省级以上审核发证，受理起 20 日内决定"))
        elif cat == 2:
            chk(bool(str(cfg.get("approval_no") or "").strip()), "二类批准文件",
                str(cfg.get("approval_no") or "缺；二类须省级广电批准文件"))
        else:
            chk(bool(str(cfg.get("program_no") or "").strip()), "三类节目编号",
                str(cfg.get("program_no") or "缺；三类由平台播前审核、标节目编号并同步报送"))

    themes = [t for t in (cfg.get("special_theme") or []) if str(t).strip()]
    if cfg.get("upload_by_user") and themes:
        chk(False, "个人上传特殊题材",
            "平台不得传播个人上传的自制特殊题材微短剧，改由机构申报")
    chk(bool(cfg.get("pre_broadcast_review")), "凡播必审",
        "已落播前审核" if cfg.get("pre_broadcast_review") else "缺；未过播前审核不得上线，也不得参评")
    if cfg.get("paid"):
        chk(bool(cfg.get("payment_terms")), "付费明示",
            "已签协议并公示收费" if cfg.get("payment_terms")
            else "缺；付费内容须依法签约、清晰公示，不得用诱导沉迷/诱导消费的算法")

    ratio = float(cfg.get("ai_ratio") or 0)
    label = cfg.get("ai_label") or {}
    need = ratio > 0.5
    three = all(bool(label.get(k)) for k in ("opening", "cover", "synopsis"))
    if need:
        chk(three, "AI 标识（三处）",
            "片头/封面/简介齐全" if three else
            "AI 占比 %.0f%% 但缺：" % (ratio * 100) +
            "、".join(k for k in ("opening", "cover", "synopsis") if not label.get(k)))
    else:
        chk(True, "AI 标识", "AI 占比 %.0f%%，未触发强制标识" % (ratio * 100))

    # 隐式标识（元数据）与显式标识同属《AI 生成合成内容标识办法》要求，
    # 只是实现层动作，缺了先提醒，硬判留给显式三处。
    if need and not bool(label.get("metadata")):
        warns.append(("AI 隐式标识",
                      "显式三处之外，还须在文件元数据写入生成合成标识（隐式）"))

    ep = int(cfg.get("episodes") or 0)
    chk(ep >= 10, "集数 ≥10", f"{ep} 集" if ep >= 10 else f"仅 {ep} 集，平台拒收")
    if ep >= 10 and not (20 <= ep <= 80):
        warns.append(("集数区间", f"{ep} 集，推荐 20—80"))

    mins = float(cfg.get("minutes_per_ep") or 0)
    if mins < 1:
        chk(False, "单集时长", f"{mins} 分钟，短于 1 分钟")
    elif mins > 3:
        warns.append(("单集时长", f"{mins} 分钟，超过 3 分钟，按平台口径可能被拆集"))
    else:
        oks.append(("单集时长", f"{mins} 分钟"))

    res = parse_res(cfg.get("resolution"))
    if not res:
        chk(False, "分辨率", f"无法解析：{cfg.get('resolution')}")
    else:
        w, h = res
        short, long_ = min(w, h), max(w, h)
        chk(short >= 1080 and long_ >= 1920, "分辨率",
            f"{w}×{h}" + ("" if short >= 1080 and long_ >= 1920 else "，低于 1080P 竖屏/横屏标准"))

    aspect = str(cfg.get("aspect") or "")
    if aspect not in ("9:16", "16:9"):
        warns.append(("画幅", f"{aspect or '未填'}，平台主收 9:16 竖屏"))

    rights = cfg.get("rights") or {}
    lack = [k for k in ("script", "music", "footage") if not str(rights.get(k) or "").strip()]
    chk(not lack, "授权链", "剧本/音乐/素材齐全" if not lack else "缺：" + "、".join(lack))

    hits, nfile = ([], 0)
    if args.text:
        hits, nfile = scan_text(args.text)

    verdict = "FAIL" if fails else ("WARN" if warns or hits else "PASS")

    L = ["# 上线合规报告 · D7", "",
         f"> 配置：`{cp.name}` · 判定：**{verdict}** · 扫描剧本 {nfile} 个文件", "",
         "## 硬条件", "", "| 项 | 结果 | 说明 |", "| --- | --- | --- |"]
    for item, detail in oks:
        L.append(f"| {item} | PASS | {detail} |")
    for item, detail in fails:
        L.append(f"| {item} | **FAIL** | {detail} |")
    for item, detail in warns:
        L.append(f"| {item} | WARN | {detail} |")
    L.append("")

    L.append("## 分类与许可（2026-09-01 起施行）")
    L.append("")
    L.append("| 项 | 内容 |")
    L.append("| --- | --- |")
    L.append(f"| 判定类别 | {'第 %d 类' % cat if cat else '未判（补题材与投资额）'} |")
    L.append(f"| 依据 | {basis} |")
    need = ("《微短剧发行许可证》，省级以上审核" if cat == 1 else
            "省级广电批准文件" if cat == 2 else
            "平台播前审核 + 节目编号并报送" if cat == 3 else "待定")
    L.append(f"| 需要的证 | {need} |")
    L.append("| 特殊题材 | " + ("、".join(themes) if themes else "无（一般题材）") + " |")
    L.append("")

    if hits:
        L.append(f"## 红线词命中（{len(hits)} 处，需人工判定）")
        L.append("")
        L.append("| 文件 | 行 | 类别 | 命中词 | 片段 |")
        L.append("| --- | --- | --- | --- | --- |")
        for f, ln, cat, w, seg in hits[:60]:
            L.append(f"| {f} | {ln} | {cat} | {w} | {seg} |")
        if len(hits) > 60:
            L.append(f"| … | | | | 另有 {len(hits) - 60} 处 |")
        L.append("")
        L.append("命中不等于违规，但每一处都要在报告里写「保留」或「改写」及理由。"
                 "改设定不回台词层做文字游戏。")
        L.append("")

    L.append("## 待办")
    L.append("")
    L.append("- 分类未判：立项先判一/二/三类（题材 × 投资额），再定走许可证、批准文件还是节目编号。")
    L.append("- 备案号未取得：先备案后上线，未备案不得提交，也不得参评。")
    L.append("- 证照缺项：一类要发行许可证，二类要省级批准文件，三类要节目编号并同步报送。")
    L.append("- AI 标识缺项：片头、封面、简介三处都要标「含 AI 生成」，AI 剧另须人工审核留痕；文件元数据另写隐式标识。")
    L.append("- 规格不达标：1080P 起，单集 1—3 分钟，总集数 ≥10。")
    L.append("- 授权链断：剧本/音乐/素材三项缺一不可。")
    L.append("- 付费未明示：付费内容须签协议、公示收费，不得用诱导沉迷或诱导消费的算法。")

    text = "\n".join(L) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"已生成合规报告：{args.out}")
    else:
        print(text)

    payload = {"verdict": verdict, "record_no": cfg.get("record_no"),
               "类别": cat, "分类依据": basis,
               "fails": [f"{i}：{d}" for i, d in fails],
               "warns": [f"{i}：{d}" for i, d in warns],
               "redline_hits": len(hits)}
    if args.json:
        Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已生成 JSON：{args.json}")

    print(f"判定：{verdict}；硬条件 FAIL {len(fails)} 项；红线命中 {len(hits)} 处")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
