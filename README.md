# 多维短剧框架 · duanju-multi-video

给 AI agent 用的短剧 / 漫剧创作总控 skill。八维拆分、多 skill 复合、双签验证，剧本与评分都能机检。

- 版本：v2.4（2026-12-17，单集五拍 + 钩子类型轮换 + 转化集 + 2026 新规判类）
- 依赖：Python 3.9+，只用标准库，不联网、不调模型、不产生费用
- 许可：自用，无第三方代码

## 安装

skill 目录整体放进任一 skill 根即可，例如：

```
~\.agents\skills\duanju-multi-video\
%LOCALAPPDATA%\Doubao\User Data\Profile 5\.doubao\agent_mode\workspace\.user_skills\duanju-multi-video\
```

目录名必须与 `SKILL.md` 里的 `name` 一致（`duanju-multi-video`）。装完跑一次自检：

```bash
python scripts/selftest.py
```

8 项全 PASS 才算装好。

**多处安装的同步纪律**：本机有两份——豆包系统读 `.user_skills\duanju-multi-video`（主副本），其他 agent 读 `~\.agents\skills\duanju-multi-video`（副本）。改动只在主副本做，改完整目录覆盖副本，再各跑一次 `selftest.py`。两份内容不一致时，以主副本为准。

## 触发词速查

命中任一类即进入本框架；但命中不等于八维全跑，按 `SKILL.md` 的"触发与路由"表分流。

| 场景 | 用户可能这么说 | 走哪条 |
| --- | --- | --- |
| 立项与规划 | 做短剧、做漫剧、百集剧、整季规划、分集大纲、把小说改成剧本、拆这本小说、这个题材能不能拍、金手指一句话、这个题材判几类、转化集放第几集 | 第 0 步 → 两句话硬测 → 执行单 |
| 写与改 | 写第一集、写一集、续写下一集、这集不行帮我改、剧本返修、去 AI 味、台词太长、没有钩子、钩子都一个套路、五拍不齐 | D4 + 双签 + `gate.py` |
| 体检与验收 | 给剧本体检、审一下剧本、跑机检、过闸、双签、连戏对不上、人物服装错位、多 skill 交叉检查 | D7 + 问题单 |
| 工艺与出片 | 出分镜、写投喂提示词、Seedance 投喂、MiniMax H3 投喂、资产编号、生产台账 | D5 → D6 |
| 上线与合规 | 备案、AI 标识、平台规格、会不会被下架、分账怎么算、要不要发行许可证 | D7 上线闸 |
| 编排 | 多 skill 组合、哪个 skill 写哪个 skill 验、两个 skill 各写一版、串成流水线、批量出稿 | 读 registry + composition |
| **不接** | 单张图、单条视频、影视行业知识问答、只要一段文案 | 转能力件或直接回答 |

判断不清时只问一句："这次是要一部剧的全流程，还是只做某一集/某一环？"

## 30 秒上手

```bash
# 1. 出执行单：把项目拆成八维，每维指定主笔链、双签、仲裁
python scripts/plan.py --project assets/project.example.json --out 执行单.md

# 2. 写完一批，跑机检（--paywall 标转化集，检查它前一集的钩子强度）
python scripts/gate.py 04-剧本/ --episodes 20 --minutes 2 --paywall 9 --forbid "字幕,配乐" --json 闸门报告.json

# 3. 两名校验打完分，合并双签
python scripts/score.py --scores 评分/ --json 验收汇总.json

# 4. 抽卡记台账，算命中率与真实单条成本
python scripts/shots.py 06-抽卡台账.csv --budget 30000 --out 06-抽卡核算.md

# 5. 上线前过合规：备案、AI 标识、规格、授权、红线
python scripts/compliance.py 项目合规.json --text 04-剧本/ --json 07-合规报告.json
```

五条命令都不依赖当前目录，用绝对路径调用最稳；输出路径按你给的值解析。

## 四种模式

| 模式 | 启用维度 | 用在哪 |
| --- | --- | --- |
| 试水 | D0 D1 D2 D4 D7 | 1—3 集，验链路，不碰分镜与生产 |
| 精修 | D3 D4 D5 D7 | 单集打磨，按问题单归维启用 |
| 批产 | D0—D5 D7 | 80—100 集，每五集一批留台账 |
| 全链 | D0—D7 | 到出片，D6 强制写台账，第 1 集先做样片过闸 |

## 目录

```
duanju-multi-video/
├── SKILL.md                 总控：七项锁、八维表、六算子、五道闸、输出纪律
├── README.md                本文件：安装与维护
├── references/
│   ├── dimensions.md        八维检查项，每维 5—8 条可判定项
│   ├── craft-rules.md       创作硬规则：台词三硬线、心理降级、冲突三步、开篇三拍、可视化收尾、心象线锚点、单集五拍、钩子类型学、反派三条、写后十问
│   ├── suite-registry.md    本机 skill 台账 + 外部高星仓库 + 装配纪律
│   ├── composition.md       六算子细则、八维复合矩阵、交接卡
│   ├── gates.md             五道闸、双签与仲裁口径、返修路由
│   ├── verification-matrix.md  写审隔离、四类验证、返修单格式、2 轮熔断
│   ├── recipes.md           八条意图→链路配方
│   └── compliance.md        上线合规包：2026 新规三级分类与证照、凡播必审、AI 标识、六大红线、宗教民族题材写法、样片送审、分账判断、上线 15 项
├── scripts/
│   ├── plan.py              生成执行单（按模式裁剪维度，判类与转化集，检查 skill 可用性）
│   ├── gate.py              剧本机检：字数/场景/断点/五拍/断点类型/红线/账本，含 --paywall 转化集
│   ├── score.py             多 skill 评分合并：双签、极差、仲裁
│   ├── shots.py             抽卡台账核算：命中率、废片成本、有效单条成本
│   ├── compliance.py        上线合规机检：判类、证照、备案、AI 标识、规格、授权、付费明示、红线词
│   └── selftest.py          自检：元数据、文件、五脚本可执行、不依赖 cwd
└── assets/
    ├── project.example.json     项目配置样例（七项锁 + 判类三件 + 转化集）
    ├── episode-template.md      单集模板（五拍 + 钩子类型）
    ├── score.example.json       双签打分样例（含 PASS/返修/仲裁/单签四态）
    ├── 返修单.md                返修单标准格式
    ├── 抽卡台账.csv             抽卡台账表头与样例行
    └── compliance.example.json  合规配置样例（故意缺项，演示判类与 FAIL）
```

## 六算子速查

| 算子 | 写法 | 一句话 |
| --- | --- | --- |
| 接力 | `A → B` | B 只补层，不改事实；接完汉字数波动 ≤8% |
| 扇出 | `A ‖ B` | 两版独立出稿，分差 ≥2 取高，≤1 融合 |
| 交叉互检 | `A 写 B 检` | 写方不许自评 |
| 双签 | 两名校验独立打分 | 都 ≥7 且极差 ≤2 才过 |
| 仲裁 | 第三 skill | 只裁不写，三选一 |
| 融合 | 两版合成 | 必须由未参与者复检，不过则退回单版 |

## 维护

- 改检查项：只改 `references/dimensions.md`，脚本阈值在 `gate.py` 的参数里。
- 加 skill：先在 `references/suite-registry.md` 登记，再改进 `scripts/plan.py` 的 `DIMS`，最后跑 `selftest.py`。
- 改合规口径：改 `references/compliance.md` 与 `scripts/compliance.py` 里的 `REDLINES` 词表，两处必须同步。
- 改抽卡阈值：`shots.py --min-hit`（默认 1/8）、`--budget`；口径写在 `references/compliance.md` 第五节。
- 变更记录：v2.4 引入商业侧三件（都来自市面方案与开源流水线的对照调研）——①入口两句话硬测（一句话卖点 / 金手指一句话可演示），落在 `gates.md` 闸一与 `dimensions.md` D1；②单集五拍（钩子 3% / 立注 30% / 转折 25% / 升级 25% / 卡点 12%）写进 `assets/episode-template.md` 与 `craft-rules.md` 第十一节，`gate.py` 数拍号覆盖；③钩子类型学（身份 / 情感 / 认知）与 `--paywall` 转化集检查，连续三集同型自动告警；④反派三条（欠揍不该死 / 冲突私人化 / 每集取物）与"设计图先行"进 D3；⑤合规升级到 2026-09-01 新规：`compliance.py` 增 `classify()` 判类（特殊题材一律一类，真人 100/300 万、AI 30/80 万分档），新增许可证 / 批准文件 / 节目编号 / 凡播必审 / 付费明示五项判定，`compliance.md` 重写为"先判类再谈证"并补宗教民族题材三条写法，清单扩到 15 项；⑥`plan.py` 增 `--paywall / --special-theme / --investment-wan / --ai`，执行单参数锁直接打印类别与转化集。v2.3 补生产层度量与上线层合规——新增 `shots.py`（抽卡命中率、废片成本、有效单条成本、低命中回退清单）与 `compliance.py`（备案、AI 标识、规格、授权链、六大红线词扫描）；新增 `references/compliance.md`（备案与 AI 标识、六大红线与改法、样片送审、分账判断、上线 12 项清单）；闸四拆为 4a 样片闸 / 4b 全片闸，新增闸五上线闸，`plan.py` 增 `--platform` 与样片节奏；D6 增抽卡台账三项检查、D7 增上线合规五项；`selftest.py` 扩到 8 项。v2.2 借鉴 `drama-multiskill-studio`，补写审隔离与四类验证矩阵（`verification-matrix.md`）、八条意图配方（`recipes.md`）、返修单模板（`assets/返修单.md`）；`gate.py` 增形态闸 `--form`（小说/剧本双口径）、心象进出锚点（剧本形态）、账本数字清单；阈值收紧为台词行 60%—78%、单集 400—900 字、场景 ≤4、单句 ≤20、整句 ≤42。v2.1 重写 `description` 为五类触发场景（立项 / 写改 / 体检 / 出片 / 编排）并加"不适用"边界，新增"触发与路由"分流表与触发词速查。v2.0 由六维扩到八维（增 D0 采风、D6 视听生产，原 D6 拆为 D7 验证），引入六算子与双签仲裁，新增 `score.py`、`selftest.py`。

## 边界

脚本只判机械项（字数、规格、命中率、授权字段、红线线索），好不好看靠人工五问。双签必须来自两个不同 skill。框架不替用户锁参数，七项没定只会停下来问。合规报告只覆盖结构性条件与红线线索，最终能否过审以平台结论为准。
