#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多维短剧框架 · 自检

验证十一件事：
  1. SKILL.md 有合法前置元数据，name 与目录名一致，description 够长能触发
  2. references / scripts / assets / lessons 关键文件齐备
  3. plan.py 可执行，产出含"参数锁"与"复合总览"
  4. gate.py 可执行，产出含"闸门报告"
  5. score.py 可执行，产出含"验收汇总"
  6. shots.py 可执行，产出含"抽卡核算"
  7. compliance.py 可执行，产出含"上线合规报告"
  8. checkup.py 可执行，产出核对报告
  9. lessons.py 可执行，经验库格式自检通过且可检索
 10. 自学习机制已接线（SKILL.md 有自学习节 + 文件索引登记）
 11. 八个脚本在**任意当前目录**下都能跑（不依赖 cwd）

用法:
    python selftest.py
    python selftest.py -v

退出码: 0 全部通过; 1 有失败项
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

REQUIRED = [
    "SKILL.md",
    "README.md",
    "references/dimensions.md",
    "references/suite-registry.md",
    "references/composition.md",
    "references/gates.md",
    "references/craft-rules.md",
    "references/verification-matrix.md",
    "references/recipes.md",
    "references/compliance.md",
    "references/metrics.md",
    "references/model-routing.md",
    "references/eval-matrix.md",
    "references/self-learning.md",
    "references/subtitle-defense.md",
    "lessons/lessons.tsv",
    "scripts/plan.py",
    "scripts/gate.py",
    "scripts/score.py",
    "scripts/shots.py",
    "scripts/compliance.py",
    "scripts/checkup.py",
    "scripts/lessons.py",
    "scripts/subcheck.py",
    "scripts/selftest.py",
    "assets/project.example.json",
    "assets/episode-template.md",
    "assets/score.example.json",
    "assets/bench.example.json",
    "assets/pick.example.json",
    "assets/返修单.md",
    "assets/抽卡台账.csv",
    "assets/compliance.example.json",
]

SAMPLE_EP = """# 第1集 自检样例

钩子·身份：她替别人进宫，名字也被换掉。
卡点：否
人物：阿甲、阿乙

【拍1 钩子】
【拍2 立注】

场景一 屋 日 内

（阿甲把契纸推到灯下，指尖压住落款。）
阿甲：念一遍。
阿乙：白玛措。
阿甲：从今夜起，你叫这个。
阿乙：我叫拉姆。
阿甲：你弟弟的牧场，今年归谁？
（阿乙看着契纸，没有说话。）
阿甲：念。
阿乙：白玛措。
阿甲：进了门，连梦话都得叫这个名字。
阿乙：我睡觉不说梦话。
阿甲：那更好，省得我教。

【拍3 转折】

场景二 廊 夜 外

（灯移出来，照见台阶上的一层旧血。）
阿乙：这台阶，抬过几个人？
阿甲：三个。
阿乙：回来的有几个？
阿甲：一个也没有。
（阿乙把手伸进灯里，指尖一烫，收回来。）
阿乙：那我做第一个。
阿甲：这话别在门口说。
阿乙：那在哪儿说？
阿甲：哪儿也别说。

【拍4 升级】
【拍5 卡点】
（门开了半尺，光落在她脸上。）
"""


def run(script, args, cwd):
    cmd = [PY, str(ROOT / "scripts" / script)] + args
    try:
        p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        return None, "超时"
    out = (p.stdout or "") + (p.stderr or "")
    return p, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    results = []

    def add(item, ok, detail=""):
        results.append((item, ok, detail))

    # 1 前置元数据
    skill = ROOT / "SKILL.md"
    if not skill.exists():
        add("SKILL.md", False, "文件缺失")
    else:
        text = skill.read_text(encoding="utf-8")
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
        if not m:
            add("前置元数据", False, "缺少 --- 包裹的 YAML 头")
        else:
            head = m.group(1)
            name = re.search(r"^name:\s*(\S+)", head, re.M)
            desc = re.search(r"^description:\s*(.+)$", head, re.M)
            if not name or not desc:
                add("前置元数据", False, "name 或 description 缺失")
            elif name.group(1) != ROOT.name:
                add("前置元数据", False, f"name={name.group(1)} 与目录名 {ROOT.name} 不一致")
            elif len(desc.group(1)) < 40:
                add("前置元数据", False, f"description 仅 {len(desc.group(1))} 字，太短不易触发")
            else:
                add("前置元数据", True, f"{name.group(1)} · description {len(desc.group(1))} 字")
            # 触发词覆盖：缺了就没法正确路由
            d = desc.group(1) if desc else ""
            must = ["短剧", "漫剧", "剧本", "分镜", "不适用"]
            lack = [w for w in must if w not in d]
            add("触发词覆盖", not lack,
                "五类关键词齐全" if not lack else "缺：" + "、".join(lack))

    # 2 文件齐备
    missing = [f for f in REQUIRED if not (ROOT / f).exists()]
    add("文件齐备", not missing, "缺：" + "、".join(missing) if missing else f"{len(REQUIRED)} 项齐全")

    # 3—6 脚本可执行且不依赖 cwd
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        p, out = run("plan.py", ["--idea", "自检用一句话故事", "--mode", "试水",
                                 "--episodes", "3", "--minutes", "2",
                                 "--out", str(tmp / "执行单.md")], tmp)
        plan_file = tmp / "执行单.md"
        body = plan_file.read_text(encoding="utf-8") if plan_file.exists() else ""
        ok = p is not None and "参数锁" in body and "复合总览" in body
        add("plan.py 可执行", ok, "产出执行单且含参数锁与复合总览"
            if ok else (out.strip().splitlines() or ["无输出"])[-1][:80])

        ep = tmp / "EP001-自检.md"
        ep.write_text(SAMPLE_EP, encoding="utf-8")
        p, out = run("gate.py", [str(ep), "--episodes", "1", "--minutes", "2",
                                 "--min-han", "150", "--max-han", "600",
                                 "--forbid", "字幕,配乐"], tmp)
        ok = p is not None and "闸门报告" in out
        verdict = "FAIL" if (p and p.returncode == 1) else "PASS/WARN"
        add("gate.py 可执行", ok, f"产出报告（样例判定 {verdict}，不影响自检）"
            if ok else (out.strip().splitlines() or ["无输出"])[-1][:80])

        p, out = run("score.py", ["--scores", str(ROOT / "assets" / "score.example.json"),
                                  "--json", str(tmp / "验收汇总.json")], tmp)
        ok = p is not None and "验收汇总" in out and (tmp / "验收汇总.json").exists()
        add("score.py 可执行", ok, "产出汇总与 JSON"
            if ok else (out.strip().splitlines() or ["无输出"])[-1][:80])

        p, out = run("score.py", ["--mode", "bench", "--bench", str(ROOT / "assets" / "bench.example.json"),
                                  "--json", str(tmp / "择优报告.json")], tmp)
        ok = p is not None and "择优报告" in out and "短板" in out and (tmp / "择优报告.json").exists()
        add("score.py bench 可执行", ok, "产出逐维对照、总分、短板与融合方案"
            if ok else (out.strip().splitlines() or ["无输出"])[-1][:80])

        p, out = run("score.py", ["--mode", "pick", "--bench", str(ROOT / "assets" / "pick.example.json")], tmp)
        ok = p is not None and "选型报告" in out and "推荐组合" in out
        add("score.py pick 可执行", ok, "产出能力七维对照与组合建议"
            if ok else (out.strip().splitlines() or ["无输出"])[-1][:80])

        p, out = run("shots.py", [str(ROOT / "assets" / "抽卡台账.csv"),
                                  "--out", str(tmp / "抽卡核算.md"),
                                  "--json", str(tmp / "抽卡核算.json")], tmp)
        ok = p is not None and "抽卡核算" in out and (tmp / "抽卡核算.json").exists()
        add("shots.py 可执行", ok, "产出抽卡核算与 JSON（样例台账判定不影响自检）"
            if ok else (out.strip().splitlines() or ["无输出"])[-1][:80])

        p, out = run("compliance.py", [str(ROOT / "assets" / "compliance.example.json"),
                                       "--out", str(tmp / "合规报告.md"),
                                       "--json", str(tmp / "合规报告.json")], tmp)
        ok = p is not None and "已生成合规报告" in out and (tmp / "合规报告.json").exists()
        add("compliance.py 可执行", ok, "产出合规报告与 JSON（样例缺备案，判定 FAIL 属预期）"
            if ok else (out.strip().splitlines() or ["无输出"])[-1][:80])

        # 核对器：硬项缺失时退出码为 2，属正常工作状态，判断看产出文字
        (tmp / "剧本").mkdir(exist_ok=True)
        (tmp / "剧本" / "EP001-自检.md").write_text(SAMPLE_EP, encoding="utf-8")
        p, out = run("checkup.py", [".", "--ep", "EP001",
                                    "--out", str(tmp / "产出核对.md")], tmp)
        ok = p is not None and (tmp / "产出核对.md").exists() and "产出核对" in (tmp / "产出核对.md").read_text(encoding="utf-8")
        add("checkup.py 可执行", ok, "产出核对报告（空项目必然 BLOCK，属预期）"
            if ok else (out.strip().splitlines() or ["无输出"])[-1][:80])

        # 经验库：格式自检退出码 0，且能列条目
        p, out = run("lessons.py", ["check"], tmp)
        ok = p is not None and p.returncode == 0 and "问题 0" in out
        add("lessons.py 可执行", ok, (out.strip().splitlines() or ["无输出"])[-1][:80]
            if not ok else "经验库格式自检通过（四条入库判据、七字段、五域）")

        # 字幕结构体检：四条硬错（E1 标签后挂描述 / E2 标签外引号 / E3 文字类词 / E4 未闭合）必须逐条判出
        bad_json = tmp / "自检-分镜.json"
        bad_json.write_text(json.dumps({"shots": [
            {"id": "S01", "action": "Close-up. <d>[Chinese] 我刹住了。</d> 她看着他。"},
            {"id": "S02", "action": "He says “跪好” and turns away."},
            {"id": "S03", "action": "A wall with screen text printed on it."},
            {"id": "S04", "action": "He looks up. <d>[Chinese] 走。"},
        ]}, ensure_ascii=False), encoding="utf-8")
        p, out = run("subcheck.py", ["lint", str(bad_json)], tmp)
        codes = {c for c in ("E1", "E2", "E3", "E4") if f"[{c}]" in out}
        ok = p is not None and p.returncode == 1 and len(codes) == 4
        add("subcheck.py 结构体检", ok, "四个反例分别判出 E1/E2/E3/E4，硬错退出码 1"
            if ok else f"只判出 {sorted(codes) or '无'}")

        # 自学习必须真的接进 SKILL.md，否则机制是摆设
        body = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        ok = ("## 第 5 步：自学习" in body and "lessons.py" in body
              and "references/self-learning.md" in body)
        add("自学习已接线", ok, "SKILL.md 有自学习节、脚本入口与索引"
            if ok else "SKILL.md 缺少自学习章节、lessons.py 入口或文件索引")

    print(f"# 框架自检 · {ROOT.name}\n")
    print(f"路径：{ROOT}")
    print(f"Python：{sys.version.split()[0]}\n")
    print("| 检查项 | 结果 | 说明 |")
    print("| --- | --- | --- |")
    for item, ok, detail in results:
        print(f"| {item} | {'PASS' if ok else 'FAIL'} | {detail} |")

    bad = [r for r in results if not r[1]]
    print(f"\n## 结论\n\n{len(results) - len(bad)}/{len(results)} 通过")
    if bad:
        print("\n需要修：")
        for item, _, detail in bad:
            print(f"- {item}：{detail}")
    if args.verbose:
        print(f"\n（详细输出已在上表摘要，脚本目录：{ROOT / 'scripts'}）")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
