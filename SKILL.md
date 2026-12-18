---
name: duanju-multi-video
description: 多维短剧创作框架总控。八维拆分 + 多 skill 复合 + 双签验证 + 十维盲评，把点子、网文、原著或已有剧本推到可分镜、可出片、可上线。触发场景：①立项与规划——做短剧／做漫剧／百集剧／整季规划／分集大纲／把小说改成剧本／拆这本小说／这个题材能不能拍／金手指一句话／这个题材判几类／转化集放第几集；②写与改——写第一集／写一集／续写下一集／这集不行帮我改／剧本返修／去 AI 味／台词太长／没有钩子／钩子都一个套路／五拍不齐；③体检与验收——给剧本体检／审一下剧本／跑机检／过闸／双签／连戏对不上／人物服装错位／多个 skill 交叉检查／产出齐不齐／项目体检／跑一下核对；④打分与取舍——给这稿打分／两个版本哪个好／多方案比较／择优／评分／融合两版／取优补短／哪个 skill 强／选型评分；⑤工艺与出片——出分镜／写投喂提示词／Seedance 或 MiniMax H3 投喂／资产编号／生产台账／抽卡／抽卡预算／命中率；⑥上线与合规——备案／AI 标识／平台规格／这片子能不能上线／会不会被下架／分账怎么算；⑦编排——多 skill 组合／哪个 skill 写哪个 skill 验／两个 skill 各写一版／串成流水线／批量出稿。四种模式：试水 1—3 集、精修单集、批产 80—100 集、全链到成片。不适用：单张图或单条视频生成、影视行业知识问答、只要一段文案不要剧本。流程是先锁七项参数，再出执行单，八维按算子复合作业，五道闸机检，交付剧本包 + 分镜包 + 抽卡核算 + 合规报告 + 闸门报告 + 验收汇总；`score.py` 三模式分别管双签合并、多稿择优、技能选型。**自带自学习**：反复出现且已验证解决的问题，按 `references/self-learning.md` 七字段入库（`scripts/lessons.py`），复发两次自动升 confirmed、可判定后升进本文件成为硬规则，下次同类问题先查库再动手。
---

# 多维短剧框架 v2.7

安装位置与目录说明见 `README.md`。装完或改过任何文件后，先跑一次自检：

```bash
python <skill目录>/scripts/selftest.py
```

11 项全 PASS 再用。脚本不依赖当前目录，用绝对路径调用最稳；`--out`、`--json` 这类输出参数按你当前项目目录解析。

## 触发与路由

命中上面的触发场景后，**先锁七项参数**（第 0 步），不要直接开写。但命中不等于全部八维都跑，按下面分流：

| 用户实际要的 | 走哪条 | 不要做什么 |
| --- | --- | --- |
| 从零做一部剧、整季规划 | 全流程：第 0 步 → 执行单 → 八维 | 不要跳过参数锁直接写第一集 |
| 某一集的剧本 / 续写 / 返修 | D4 单集（+ 双签 + `gate.py`） | 不要顺手改大纲和人物 |
| 只让审、让体检 | 先 `checkup.py` 查齐备，再 D7 验证（`short-drama-review` + `screenwriter-skill` + `gate.py`） | 不要边审边改稿，只出问题单；东西缺着就别评语义 |
| 两个版本哪个好 / 给这稿打分 / 择优 / 融合 | D7 的评价层：`score.py --mode bench`（十维量表见 `references/eval-matrix.md`） | 不要凭感觉说"这版更顺"，不给逐维分和证据一律不算 |
| 哪个 skill 强 / 选型 / 三套怎么配 | `score.py --mode pick` + `suite-registry.md` | 不要只报总分，必须报"哪个阶段用哪个" |
| 问"这一集东西齐不齐" | `checkup.py`（硬缺 BLOCK / 软缺 WARN），再按缺项回对应维补 | 不要用"差不多了"代替清点 |
| 只要分镜或投喂稿 | D5（`sd-decision-engine` → 分镜引擎 → `sd-feed-engine`） | 不要在分镜阶段改台词事实 |
| 只要出图出视频 | D6，且只对已定稿分镜做 | 不要替用户确认付费批量 |
| 问能不能上线、备案、AI 标识、规格、会不会被下架 | D7 上线闸（`compliance.py` + `references/compliance.md`） | 不要顺手改剧本，只出合规清单 |
| 问"哪个 skill 写、哪个 skill 验" | 读 `references/suite-registry.md` + `composition.md`，给组合方案 | 不要直接开写 |
| 单张图、单条视频、行业科普、只要文案 | **不接**，转对应能力件或直接回答 | 不要套整套八维 |

判断不清时只问一句："这次是要一部剧的全流程，还是只做某一集/某一环？"

## 这个框架管什么

只用一个 skill 写剧本，写和判断用的是同一套偏好，分数必然虚高。本框架只做四件事：**拆维度、配 skill 组合、设闸门、管返修**。它不替代任何具体 skill。

v2 与 v1 的差别在"复合"：每一维不再只挂一个主笔，而是按算子组一支小分队——谁出稿、谁补层、谁反着检、谁裁决，全部写在执行单里，事后可复核。

## 触发词与模式

| 用户这么说 | 模式 | 入口维度 | 第一步 |
| --- | --- | --- | --- |
| 先写一集试试 / 试水 / 看看效果 | 试水 | D1 → D4 | `plan.py --mode 试水 --episodes 3` |
| 这集不行 / 帮我改这集 / 润一下 | 精修 | D4 + D7 | 单集 `gate.py` → 双签 → 按归属返修 |
| 100 集 / 整季 / 批量出稿 / 从头写到尾 | 批产 | D0 → D7 | `plan.py --mode 批产 --episodes 100` |
| 做到出片 / 连分镜一起 / 出图出视频 | 全链 | D0 → D6 | `plan.py --mode 全链` |
| 给剧本做体检 / 审一下 / 哪儿有问题 | 反向入口 | D7 | `gate.py` + 双签 |
| 拆这本小说 / 改成剧本 / 改编评估 | 反向入口 | D1 | `short-drama-novel-analyze` |
| 出分镜 / 写投喂提示词 / 出首帧 | 反向入口 | D5 | 需先有过闸剧本 |
| 哪个 skill 写哪个 skill 验 / 怎么组合 | 只出执行单 | 全维不生产 | `plan.py` 出单后停 |

**反向入口三条硬约束**：D3 人物未定稿不许写 D4 第一集；未过 D7 的集不许进 D5；缺口写进执行单再开工，不许边写边补。

## 第 0 步：锁参数（硬门，不许推断）

缺一项就停下问用户，并把选项摆出来让他勾。七项：

1. **形态**：竖屏短剧 / 横屏 / 漫剧 / 分章小说
2. **集数与单集时长**（百集剧常配 1.5—2 分钟）
3. **画幅与视觉基调**（画风锁：写实 / 国漫水墨 / 二次元 / 沙雕）
4. **交付到哪一步**：只要剧本 / 剧本 + 分镜 / 到出片
5. **素材来源**：原创 / 改编（登记来源与授权）
6. **目标模型**：Seedance 2.5 / 2.0 / MiniMax H3 / 可灵 / 本地 ComfyUI
7. **模式**：试水（1—3 集）/ 精修（单集打磨）/ 批产（80—100 集）/ 全链（到成片）

## 第 0.5 步：两句话硬测 + 判类（2026-12 增，入口锁）

七项锁完，先过三关，不过不许往下写：

1. **一句话卖点**：谁要什么 / 被谁拦 / 失败付什么，三十秒说完。需要第二段解释的，回 D1。
2. **金手指一句话**：怎么用、代价是什么，且第一集内能演一次。要解封、要攒进度、要第十章才显形的，判不成立。
3. **判类**：题材 × 投资额定一/二/三类（涉政治、军事、外交、国安、统战、民族、宗教、司法、公安一律一类）。判错类，后面全错——一类没有《微短剧发行许可证》不能播出。

顺带定**转化集**（付费墙前最后一集，或免费剧的第 1 集完播/第 5 集追更点）：最强钩子必须落在它前一集，`gate.py --paywall N` 会查。

## 第 1 步：出执行单

```bash
python scripts/plan.py --project assets/project.example.json --out 执行单.md
python scripts/plan.py --idea "牧女替嫁入宫" --mode 试水 --episodes 3 --minutes 2
```

执行单是本次唯一的任务真源：八维各要什么、用哪几个 skill、怎么复合、产出哪个文件、谁双签、谁仲裁。开工后任何调整先改执行单，再动手。

## 第 2 步：八维并行作业

| 维度 | 主笔（按算子复合） | 双签（两名校验，互不可见） | 仲裁 | 产出 |
| --- | --- | --- | --- | --- |
| D0 采风与对标 | `sd-recon-engine` → `short-drama-breakdown` | `short-drama-develop`、`short-drama-review` | `sd-decision-engine` | 00-对标情报卡.md |
| D1 定位与命题 | `short-drama-develop` ‖ `doubao-novel-writing` | `short-drama-breakdown`、`short-drama-review` | `sd-recon-engine` | 01-定位与命题.md |
| D2 结构与分集 | `sd-script-engine` → `short-drama-develop` | `short-drama-review`、`screenwriter-skill` | `sd-qc-engine` | 02-分集大纲.md |
| D3 人物与关系 | `sd-script-engine` ‖ `novel-characters` → `short-drama-assets` | `short-drama-review`、`sd-asset-engine` | `novel-outline` | 03-人物圣经.md |
| D4 单集剧本 | `short-drama-write` → `shuorenhua` / `humanizer` | `short-drama-review`、`screenwriter-skill` | `sd-script-engine` | 04-剧本/EPxxx.md |
| D5 分镜与提示词 | `sd-decision-engine` → `short-drama-storyboard` / `sd-storyboard-engine` → `sd-feed-engine` | `sd-qc-engine`、`short-drama-review` | `short-drama-storyboard` | 05-分镜/ |
| D6 视听生产 | `short-drama-image-prompts` → `short-drama-video-prompts` → `short-drama-produce` | `sd-qc-engine`、`short-drama-edit` | `seedance-25` | 06-生产台账.md + 06-抽卡台账.csv |
| D7 合规与成片验证 | `short-drama-review` → `gate.py` → `compliance.py` | `score.py` 汇总 + 人工五问 | 用户本人 | 07-验收报告.md + 07-合规报告.json |

`→` 是接力，`‖` 是扇出。每一维的检查项见 `references/dimensions.md`，算子规则见 `references/composition.md`。

## 第 3 步：过闸与双签

```bash
python scripts/checkup.py . --ep EP001 --out 产出核对.md
python scripts/gate.py 04-剧本/ --episodes 100 --paywall 9 --json 闸门报告.json
python scripts/score.py --scores 评分/*.json --json 验收汇总.json
python scripts/score.py --mode bench --bench 评分/bench-EP001.json --json 择优报告.json
python scripts/score.py --mode pick  --bench 评分/pick-三仓库.json --json 选型报告.json
python scripts/shots.py 06-抽卡台账.csv --budget 30000 --max-tries 8 --out 06-抽卡核算.md
python scripts/compliance.py 项目合规.json --text 04-剧本/ --json 07-合规报告.json
```

- `checkup.py` 先跑：按八维的产出契约逐项核对本集东西齐不齐，硬缺 BLOCK、软缺 WARN，退出码 2 表示不许往下走。

- `gate.py` 只判机械项（字数、场景数、断点与断点类型、五拍覆盖、红线词），不判好不好看；`--paywall N` 额外查转化集前一集的钩子强度。
- `score.py --mode sign` 合并两名校验的分，算极差：两人都 ≥7 过；一人 <7 返修；极差 >2 进仲裁。
- `score.py --mode bench` 多稿同题择优：十维量表逐维打分 → 加权总分 / 短板 / 逐维取优的融合方案 / TIE 判定。**补短优先于取优**：某维低于该维 50% 判短板，直接回对应工序维，不许靠其他维拉分。
- `score.py --mode pick` 技能选型：能力七维对照，输出"哪个阶段用哪个"，不输出"哪个最好"。
- `shots.py` 算抽卡命中率、废片成本、有效单条成本，点名该回 D5 改提示词的镜头；`--max-tries N`（默认 8）判单镜重试超限，超限必须先改剧本/机位而不是加预算。
- `compliance.py` 判备案、AI 标识（显式三处 + 隐式元数据）、规格、授权链，并对剧本扫一遍六大红线词（只报线索）。
- `score.py` / `shots.py` / `compliance.py` 的顺序对应闸四 4a、4b 与闸五：样片先过 4a 再放量，不是全片出来才发现不合规。
- 三层验证要先 L1 齐备、再 L2 单环达标、最后 L3 语义双签，顺序反了会白审（见 `references/gates.md`）。
- 机检 FAIL 不许"解释一下就算过"，回对应维度改稿。同一集同类 FAIL 连续两次，换主笔 skill，不是换措辞。

五道闸的口径与返修路由见 `references/gates.md`；上线合规口径见 `references/compliance.md`。

## 第 4 步：合成交付

按执行单收口：剧本包 + 分镜包 + 闸门报告 + 验收汇总，四件一起给；到出片的项目加抽卡核算，要上线的项目加合规报告。只给剧本不给报告的，视为未完成。

## 第 5 步：自学习（把坑写回技能）

交付不是终点。**开工前先查库，收工后按需入库**——这是本框架和其他框架最大的差别：别人的技能是静态的，这里越用越准。

### 开工前：先查库

```bash
python scripts/lessons.py list                      # 全部看一遍
python scripts/lessons.py list --domain prompt      # 动提示词前必查
python scripts/lessons.py list --domain pipeline    # 换引擎/排队/显存前必查
```

命中同域条目，把 `fix` 直接抄进执行单约束，别重新试错。

### 收工后：四条同时满足才入库

| 条件 | 判据 |
| --- | --- |
| 真发生过 | 有产物、日志、报错原文或抽帧证据 |
| 反复出现 | 同一现象 ≥2 次，或一次就造成整批返工 |
| 已解决 | 有明确修法，改完复跑通过 |
| 可迁移 | 换项目、换镜头仍成立 |

缺一条就只留在项目返修单里，不进技能。

### 入库：七字段，缺一不收

```bash
python scripts/lessons.py add --domain prompt \
  --symptom "标了 close-up 的镜头出成全身中景" \
  --cause "景别词单独出现时被构图惯性覆盖" \
  --fix "写 Extreme close-up, hands only, no face and no full body in frame，并删掉同段全身描述" \
  --verify "抽帧确认画幅被手部占满" --scope "特写与插入镜" --source "三途/EP002-S24/2026-12-19"

python scripts/lessons.py hit --id L-0008       # 又踩一次
python scripts/lessons.py promote --id L-0008   # candidate → confirmed → rule
python scripts/lessons.py rules                 # 列出待写进本文件的 rule
python scripts/lessons.py stats                 # 复发榜，批产复盘必看
python scripts/lessons.py check                 # 缺字段/重复/超长/含绝对路径
```

域只有五个：`prompt`（提示词服从度）、`asset`（锚定与造型）、`pipeline`（引擎队列显存）、`script`（可拍性）、`check`（机检口径）。

### 晋级：三层，不许跳

```
项目返修单 → candidate（首次入库）→ confirmed（复发 2 次）→ rule（可写成硬规则）→ promoted（已写进本文件）
```

- **升 rule 之后，把那条规则同时写进下面"输出纪律"或对应 `references/`**，然后把条目 `promote` 到 `promoted`，避免两处说法不一致。
- **写不成可判定条件的，不许升 rule**。"加强约束"不是规则，"no contact, no kissing" 是。
- **每轮批产结束看 `stats` 复发榜**：hits ≥2 且仍是 candidate 的，要么改修法，要么升 rule，不许留成背景噪音。

机制细则（坏例子、边界、与验收的挂接方式）见 `references/self-learning.md`。第 4 步交付的验收报告末尾必须加一行：`本次新增经验：L-00xx（或无）`。

## 六个算子（复合方式）

| 算子 | 写法 | 用在什么情况 |
| --- | --- | --- |
| 接力 CHAIN | `A → B` | B 只补层不重写：剧本 → 去 AI 味 → 格式化 |
| 扇出 FANOUT | `A ‖ B` | 两个主笔各出一版，择优或融合 |
| 交叉互检 CROSS | `A 写 B 检，B 写 A 检` | 防同源偏好，D2—D4 默认开启 |
| 双签 VOTE | 两名校验独立打分 | 关键集（卡点集、首集、末集）强制 |
| 仲裁 ARB | 分歧时第三 skill 只裁不写 | 双签分差 >2 或一过一不过 |
| 融合 FUSE | 两版取强项合成 | 扇出后两版各有亮点；融合稿必须复检 |

## 输出纪律

- 一集一个文件，文件名 `EP001-标题.md`；正文第一行写本集钩子并标类型（`钩子·认知：…`，三选一），第二行写卡点标记（是/否）。
- **五拍写进正文**：`【拍1 钩子】`到`【拍5 卡点】`，拍号缺一不算成立；转折落在四成到六成之间，九十秒两翻、两分钟三翻。`gate.py` 数拍号。
- **钩子类型要轮换**：身份 / 情感 / 认知，连续三集同型等于观众能预判。转化集前一集优先身份或认知。
- 台词行必须"角色名：台词"，不许用"他""她"代替角色名，也不许省略说话人。
- **单句台词 ≤20 汉字**，长句拆气口；整句不超过 42 字。一场戏至少 6 个言语来回，缺了这场戏就是平的。
- **先辨形态再判格式**：母本小说（无场次、台词字占比 <35%）用 `gate.py --form novel` 判，别拿剧本阈值套小说；形态口径见 `references/gates.md` 闸三⓪。
- **心理做减法**：不写大段内心独白，想法写成人物说出口的话；情绪靠动作承载，心理词每集 ≤2。
- **损失要具象**：主角每次对抗都要付出可数的代价（钱、机会、名声、物件），不许只写"心里难受"。
- 单集不写旁白开场，前三秒必须是动作、反常物件或一句冲突台词。
- 每集最后一行是断点，而且必须是**看得见的画面或动作**，不是感想。写完自己念一遍，念完不想点下一集的，这集没过。
- 钱、道具、伤情、时间、称谓五项每集自查，全剧不许前后矛盾。
- 心象线与现实线必须有现实动作做进出锚点；幻境只给"看清"，不给现实胜利。
- 分镜里的资产一律按编号引用（`角色A-03`），不许每镜重新描述外形。
- 返修走单子，不走口头：按 `assets/返修单.md` 出表（位置/验证类/问题/影响/改稿标准/退回维度），改完标 `vN+1`，只回原验证类复检，同一集最多 2 轮。
- **抽卡记台账**：每镜写尝试次数、可用条数、单价，跑 `shots.py` 算真实单条成本（花在废片上的也算钱）。命中率低于 1/8 的镜头回 D5 改提示词，不加预算。
- **先样片后批量**：第 1 集成片过闸再谈批量，样片被驳回就回 D2 改结构，不在批量阶段边做边改。
- **打分要逐维给证据**：只报总分、只写"这版更顺"的评分视为无效。每维一个整数 + 一条指得到句子的证据；写稿的 skill 不能给自己的稿打分。盲评、换位、固定 replicate 的纪律见 `references/eval-matrix.md`。
- **补短优先于取优**：某维低于该维 50% 就是短板，先补短板再谈择优；同一维连续两轮补不上，换主笔而不是换措辞。
- **上线前过合规**：备案、AI 标识三处、单集 1—3 分钟、总集数 ≥10、1080P、9:16、授权链，缺一项就是下架风险，不是"应该没事"。
- **踩过的坑先查库**：动提示词、换引擎、调队列之前跑 `lessons.py list --domain prompt|asset|pipeline`，已入库的修法直接抄进执行单；已知问题重新试错等于每轮重交学费。
- **修好的坑要入库，但要有验证方式**：同一现象第 2 次出现且修法已复跑通过，七字段 `lessons.py add` 入库；没有可复跑验证方式的猜测一律不入库。
- **验收报告带经验行**：每集验收报告末尾一行 `本次新增经验：L-00xx（或无）`，没有这一行视为没收口。
- **台词不出字幕要按四层做**：结构层（台词只进 `<d>`、`</d>` 后直接结束）→ 提示词层（末尾固定短句 + 造型段 no writing）→ 检测层（裁底部 20% 抽帧 OCR，≥2 汉字成句才判）→ 兜底层（台词改 TTS 后期贴）。只加一句 no subtitles 不算做过，细则见 `references/subtitle-defense.md`。
- 唯一真相源是落盘文件，不是对话记忆；下游读文件，不读"上次说的"。

## 常见失败

- **写审同源**：同一 skill 既写又审，等于自评。写审必须分开，自评必须在报告里标注并另加一签，见 `verification-matrix.md`。
- **钩子只会一种**：二十集全是"她看清了什么"，观众第三集就能预判。类型要轮换，钩子还要能写成一句提问（写不成的是线头）。
- **拍号靠心里记**：不标 `【拍N】`，机检数不出来，返修时也说不清是第几拍塌了。
- **反派纯坏**：没有自己的账、不拿具体东西，主角再惨也没人替她憋气。
- **做完才问能不能上**：涉民族、宗教题材一律一类，要发行许可证；这个判断必须在立项时做，不是成片时。
- **八维全交给一个 skill**：写和验同源，双签变自签，分数没有信息量。
- **跳过第 0 步**：集数和时长没锁，写到第三十集发现节奏不匹配，全部返工。
- **边写边改设定**：人物与世界观漂移，D7 查出的连戏错误会堆成山。
- **只跑机检不做人工审**：机检只管字数和钩子在不在，管不了好不好看。
- **复合成了堆叠**：一维挂五个 skill 却没有交接卡，输出互相覆盖，等于没做。
- **抽卡不算账**：只记"生成了"，不记废片和命中率，最后发现钱花在废片上，却不知道是哪一镜。
- **剧本过了就以为能上**：没过备案、没标 AI、时长不够，剧本再好也上不了线。
- **每次从零试错**：同一个崩坏（字幕条、道具增生、景别不服从）在不同项目里各修一遍，不查库也不入库，技能永远是死的。
- **凭猜测写规则**：把"应该是 XX 导致"写进技能却没有验证方式，下一轮照抄一个没被证实过的结论，比不写更糟。

## 文件索引

| 文件 | 内容 |
| --- | --- |
| `README.md` | 安装、四种模式、目录、维护与变更记录 |
| `references/dimensions.md` | 八维检查项，每维 5—6 条可判定项 |
| `references/craft-rules.md` | 创作硬规则：台词三硬线、心理降级词表、冲突三步、开篇三拍、可视化收尾、心象线锚点、单集五拍、钩子类型学、反派三条、写后十问 |
| `references/suite-registry.md` | 本机 skill 台账 + 外部高星仓库 + 装配纪律 |
| `references/composition.md` | 六算子细则、八维复合矩阵、交接卡格式 |
| `references/gates.md` | 五道闸（含形态闸、两句话硬测、判类）、双签与仲裁口径、钩子类型轮换与转化集检查、返修路由 |
| `references/verification-matrix.md` | 写审隔离三条、四类验证与盲区、验证三形态（含双盲）、返修单标准格式、2 轮熔断、产物与版本契约 |
| `references/recipes.md` | 八条意图→链路配方：一句话开做、改小说、单集精写、诊断、对标、对拍、出片、低返工 |
| `references/compliance.md` | 上线合规包：2026 新规三级分类与证照、凡播必审、AI 标识（显式+隐式）、六大红线、宗教民族题材写法、样片送审、分账判断、上线 15 项 |
| `references/metrics.md` | 量化基线：节奏指标、抽卡与重试、一致性阈值、复盘止损线、三级人工审核、指标↔脚本对应表 |
| `references/eval-matrix.md` | 评价与取舍：十维质量量表（100 分）、五档锚点、七个过拟合标签、盲评纪律、多稿 bench 五步、取优补短与熔断、短板回填路由、技能选型七维 |
| `references/model-routing.md` | 模型选型路由：视频模型分工与适用镜型、资产/配音/口型/剪辑工具、选型决策顺序、常见错配 |
| `references/self-learning.md` | 自学习机制：四条入库判据、七字段条目、三层晋级、五个域、入库纪律、与验收的挂接 |
| `references/subtitle-defense.md` | H3 台词字幕四层防御：结构层（`<d>` 后直接结束 + E1–E4 机检）、提示词层（固定尾串与 no writing）、检测层（裁底部 20% + OCR 判据）、兜底层（改 TTS），附失效分支表 |
| `lessons/lessons.tsv` | 经验库数据（脚本读写，勿手改） |
| `lessons/经验库.md` | 经验库可读版，每次写库自动重生成 |
| `scripts/lessons.py` | 经验库：`add` / `list` / `hit` / `promote` / `rules` / `stats` / `check` / `export` |
| `scripts/subcheck.py` | 字幕两道防线：`lint`（分镜 E1–E4 结构体检，硬错退出码 1）/ `tiles`（裁底部 20% + 抽帧拼网格供 OCR） |
| `scripts/plan.py` | 生成执行单（按模式或 `--dims` 自定义维度链裁剪、判类、写转化集、检查 skill 可用性） |
| `scripts/gate.py` | 机检：形态判定（`--form`）、字数/场景/断点/五拍/断点类型/红线/锚点、钩子类型轮换、转化集（`--paywall`）、账本数字清单 |
| `scripts/shots.py` | 抽卡台账核算：命中率、废片成本、有效单条成本、单镜最大重试（`--max-tries`）、低命中回退清单 |
| `scripts/compliance.py` | 上线合规机检：备案、AI 标识（含隐式元数据提醒）、规格、授权链、六大红线词扫描 |
| `scripts/score.py` | 多 skill 评分合并：双签判定、极差、仲裁清单 |
| `scripts/checkup.py` | 产出核对：按八维产出契约逐项查齐备，硬缺 BLOCK / 软缺 WARN，退出码 2 拦下游 |
| `scripts/selftest.py` | 自检：元数据、文件齐备、脚本可执行、不依赖 cwd |
| `assets/` | 项目配置样例、单集模板、双签评分样例（`score.example.json`）、多稿择优样例（`bench.example.json`）、技能选型样例（`pick.example.json`）、返修单模板、抽卡台账模板、合规配置样例 |
