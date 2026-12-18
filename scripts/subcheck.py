# -*- coding: utf-8 -*-
"""字幕两道防线：分镜结构体检 + 出片抽帧网格。

对应 references/subtitle-defense.md 的第一层与第三层。

用法:
  # 结构层：查分镜 JSON 里的字幕诱因（E1–E4 硬错，W1 提示）
  python scripts/subcheck.py lint 05-分镜/EP001-分镜.json
  python scripts/subcheck.py lint 05-分镜/ --json 结构体检.json

  # 检测层：裁底部 20% + 1fps + 拼网格，产物交 OCR
  python scripts/subcheck.py tiles EP001_预览.mp4 --out 05-分镜/_subcheck/EP001
  python scripts/subcheck.py tiles clips/ --out 05-分镜/_subcheck/EP002   # 目录下所有 mp4 逐条

分镜 JSON 约定（读不到就自动找）：
  {"shots": [{"id": "S01", "action": "...", ...}]}
  也接受 {"S01": {"action": ...}} 或 {"S01": "文本"} 两种简写。

退出码: lint 有硬错为 1，否则 0；tiles 成功 0，ffmpeg 缺失 3。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

D_RE = re.compile(r"<d>(.*?)</d>", re.S)
# 英文所有格 boy's 的撇号不是引号句，必须排除，否则满屏误报
QUOTE_RE = re.compile(r"[“”「」]|(?<![A-Za-z])[\"'](?![A-Za-z])")
TEXT_WORDS = ["字幕", "caption", "subtitle", "written word", "handwritten", "写着", "招牌字",
              "screen text", "on-screen text", "subtitle bar"]
BARE_TEXT_RE = re.compile(r"(?<![a-z])text(?![a-z])", re.I)
CROP = "crop=iw:ih*0.2:0:ih*0.8"


# ---------------- 第一层：结构体检 ----------------

def shots_of(path):
    """返回 [(id, action)]，兼容三种 JSON 形状。"""
    cfg = json.load(open(path, encoding="utf-8"))
    out = []
    if isinstance(cfg, dict) and isinstance(cfg.get("shots"), list):
        for s in cfg["shots"]:
            out.append((str(s.get("id", len(out) + 1)), str(s.get("action", ""))))
    elif isinstance(cfg, dict):
        for k, v in cfg.items():
            if isinstance(v, dict):
                out.append((str(k), str(v.get("action", ""))))
            elif isinstance(v, str):
                out.append((str(k), v))
    elif isinstance(cfg, list):
        for i, s in enumerate(cfg, 1):
            out.append((str(s.get("id", i)) if isinstance(s, dict) else str(i),
                        str(s.get("action", "")) if isinstance(s, dict) else str(s)))
    return out


def lint_action(action):
    """返回 [(code, msg)]。E1–E4 必改，W1 提示。"""
    issues = []
    if action.count("<d>") != action.count("</d>"):
        issues.append(("E4", "unbalanced <d> tags"))
    if "</d>" in action:
        tail = action[action.rfind("</d>") + 4:].strip()
        if tail:
            issues.append(("E1", f"after last </d>: {tail[:90]}"))
    outside = D_RE.sub(" ", action)
    m = QUOTE_RE.search(outside)
    if m:
        s = max(0, m.start() - 20)
        issues.append(("E2", f"quoted phrase outside <d>: …{outside[s:m.start() + 30]}…"))
    low = outside.lower()
    hit = next((w for w in TEXT_WORDS if w in low), None)
    if hit:
        issues.append(("E3", f"text-ish word outside <d>: {hit}"))
    elif BARE_TEXT_RE.search(outside):
        issues.append(("E3", "word 'text' outside <d>"))
    n = len(D_RE.findall(action))
    if n >= 3:
        issues.append(("W1", f"{n} dialogue lines in one shot"))
    return issues


def cmd_lint(a):
    targets = []
    if os.path.isdir(a.path):
        for f in sorted(os.listdir(a.path)):
            if f.lower().endswith(".json") and "分镜" in f:
                targets.append(os.path.join(a.path, f))
    else:
        targets.append(a.path)
    if not targets:
        print("没找到分镜 JSON（文件名需含“分镜”）", file=sys.stderr)
        return 2

    report, hard_total = {}, 0
    for p in targets:
        name = os.path.splitext(os.path.basename(p))[0]
        bad = {}
        for sid, action in shots_of(p):
            iss = lint_action(action)
            if iss:
                bad[sid] = [{"code": c, "msg": m} for c, m in iss]
        report[name] = bad

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"已写出 {a.json}")

    for name, bad in report.items():
        hard = {k: v for k, v in bad.items() if any(i["code"].startswith("E") for i in v)}
        warn = {k: v for k, v in bad.items() if k not in hard}
        print(f"\n=== {name}  硬错镜 {len(hard)}  提示镜 {len(warn)}")
        for sid, iss in hard.items():
            print(f"  {sid}:")
            for i in iss:
                if i["code"].startswith("E"):
                    print(f"    [{i['code']}] {i['msg']}")
        for sid, iss in warn.items():
            for i in iss:
                if i["code"] == "W1":
                    print(f"  {sid}: [W1] {i['msg']}（提示，不作为拦截）")
        hard_total += len(hard)

    print(f"\n硬错合计 {hard_total} 镜。E1–E4 全 0 才允许进 D6 出片。")
    return 1 if hard_total else 0


# ---------------- 第三层：抽帧网格 ----------------

def ffprobe_duration(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", path],
                       capture_output=True, text=True)
    try:
        return float((p.stdout or "0").strip() or 0)
    except ValueError:
        return 0.0


def make_tiles(video, outdir, fps=1):
    os.makedirs(outdir, exist_ok=True)
    for f in os.listdir(outdir):
        if f.startswith("tile_"):
            os.remove(os.path.join(outdir, f))
    dur = ffprobe_duration(video)
    cols, rows = (5, 6) if dur > 60 else (2, 3)
    vf = f"fps={fps},{CROP},scale=480:-1,tile={cols}x{rows}"
    p = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vf", vf,
                        os.path.join(outdir, "tile_%02d.png")],
                       capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stderr[-600:], file=sys.stderr)
        return dur, []
    files = sorted(f for f in os.listdir(outdir) if f.startswith("tile_"))
    return dur, files


def cmd_tiles(a):
    if not shutil.which("ffmpeg"):
        print("缺 ffmpeg，先装再跑", file=sys.stderr)
        return 3
    videos = []
    if os.path.isdir(a.video):
        videos = [os.path.join(a.video, f) for f in sorted(os.listdir(a.video))
                  if f.lower().endswith(".mp4")]
    else:
        videos = [a.video]
    if not videos:
        print("没有可处理的 mp4", file=sys.stderr)
        return 2
    total = 0
    single = not os.path.isdir(a.video)
    for v in videos:
        tag = os.path.splitext(os.path.basename(v))[0]
        outdir = a.out if single else os.path.join(a.out, tag)
        dur, files = make_tiles(v, outdir, a.fps)
        total += len(files)
        print(f"{tag}  {dur:.1f}s  tiles={len(files)}  -> {outdir}")
    print(f"\n共 {total} 张。下一步逐图 OCR：mediakit-cli image image-ocr --image-url \"<tile 绝对路径>\"")
    print("判据：≥2 个汉字且连续成句才判字幕；单字、纯数字、孤立符号为噪声（柜台横线/地砖缝/鞋带/纸条边缘）。")
    print("OCR 只是发现器，漏检低对比小字，关键镜仍需人眼抽 2-3 帧。")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("lint", help="分镜结构体检：<d> 标签外的字幕诱因")
    p.add_argument("path", help="分镜 JSON 文件，或含“分镜”JSON 的目录")
    p.add_argument("--json", default="", help="把结果写成 JSON")
    p.set_defaults(func=cmd_lint)

    p = sub.add_parser("tiles", help="裁底部 20% 拼抽帧网格，供 OCR")
    p.add_argument("video", help="视频文件，或含 mp4 的目录")
    p.add_argument("--out", required=True, help="输出目录，每条视频一个子目录")
    p.add_argument("--fps", type=int, default=1)
    p.set_defaults(func=cmd_tiles)

    a = ap.parse_args()
    if not hasattr(a, "func"):
        ap.print_help()
        return 2
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
