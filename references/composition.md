# 复合算子与八维矩阵

复合不是"多挂几个 skill"，是让每个 skill 只做它最强的那一段，并且每一棒的输入输出可追溯。

## 一、六个算子

### 1. 接力 CHAIN `A → B`

后一棒只做增量，不改前一棒已定的事实。

- 适用：剧本 → 去 AI 味 → 格式化；资产 → 图片提示词 → 投喂稿。
- 铁律：B 不许改人物编号、不许改台词事实、不许删场景。要改事实，退回 A。
- 验证：接力后重跑 `gate.py`，汉字数波动应 ≤8%；超过说明 B 在重写，不是在补层。

### 2. 扇出 FANOUT `A ‖ B`

同维两个主笔各出一版，独立开工，互不可见。

- 适用：D1 命题（`short-drama-develop` ‖ `doubao-novel-writing`）、D4 首集（`short-drama-write` ‖ `novel-script`）。
- 选定规则（可判定，不靠感觉）：按该维检查项各打 10 分制，分差 ≥2 取高者；分差 ≤1 走 FUSE；两版都 <7 则整维重来。
- 成本纪律：扇出只用在首集、卡点集、末集；中段集不扇出。

### 3. 交叉互检 CROSS `A 写 B 检，B 写 A 检`

- 适用：D2 结构、D3 人物、D4 剧本。
- 铁律：**写方不许给自己的稿打分**；检方不看写方的自评，只拿产物与检查项。
- 产出：两份问题单，合并去重后按"维度 + 条目"排序。
- 冲突处理：同一处一方判合格一方判不合格，进 ARB，不许折中成"改一点点"。

### 4. 双签 VOTE

两名校验各自独立打分，都 ≥7 才过。

| 情形 | 判定 |
| --- | --- |
| 两签都 ≥7，极差 ≤2 | PASS |
| 两签都 ≥7，极差 >2 | 进 ARB |
| 一签 ≥7、一签 5—6.9 | 返修，回该维主笔 |
| 任一签 <5 | 换主笔重写，不修 |

- 强制双签的集：第 1 集、卡点集、每十集升级点、末集。
- 记分格式：`{"维度":"D4","集号":1,"评分人":"short-drama-review","分":8.0,"扣分项":["场景超5"]}`，交给 `score.py` 汇总。

### 5. 仲裁 ARB

第三 skill 只裁不写，输出三选一：**采纳 A / 采纳 B / 合并指定条目**，并写明理由与归属维度。

- 仲裁者不得是本轮参与写作或已打分的 skill。
- 裁决必须落到"哪一条不合格 + 回哪一维"，不接受"整体再打磨一下"。

### 6. 融合 FUSE

两版各取强项合成第三版。

- 只在扇出分差 ≤1、且两版强项不冲突时用。
- 融合稿必须由**未参与写作**的 skill 复检；复检不过，回退到单版（取分高者），不许二次融合。
- 融合记录写进执行单，注明"哪一段取自哪一版"。

## 二、八维复合矩阵

`→` 接力，`‖` 扇出，`⇄` 交叉互检。

| 维度 | 常配组合 | 备选（情形触发） |
| --- | --- | --- |
| D0 采风 | `sd-recon-engine` → `short-drama-breakdown` | 有对标视频文件时先用 `short-drama-breakdown` 拆数值，再回 `sd-recon-engine` 落卡 |
| D1 命题 | `short-drama-develop` ‖ `doubao-novel-writing` | 长篇改编先 `short-drama-novel-analyze` → `novel-outline` |
| D2 结构 | `sd-script-engine` → `short-drama-develop` ⇄ `short-drama-review` | 要 JSON 中间态时改 `novel-outline`；要硬门控时走 `sd-script-engine` 五阶门 |
| D3 人物 | `novel-characters` ‖ `sd-script-engine` → `short-drama-assets` → `sd-asset-engine` | 要角色三视图量产时加 `character-refs` |
| D4 单集 | `short-drama-write` → `shuorenhua` / `humanizer` | 要节拍流与逐集时长折算时改 `novel-script`；要硬门控台词诊断走 `sd-script-engine` |
| D5 分镜 | `sd-decision-engine` → `short-drama-storyboard` ‖ `sd-storyboard-engine` → `sd-feed-engine` | 打戏换 `sd-combat-engine`；玄幻换 `sd-xuanhuan-engine`；真人写实换 `sd-real-engine`；要故事板多面板图加 `sd-storyboard-engine` |
| D6 生产 | `short-drama-image-prompts` → `character-refs` → `short-drama-video-prompts` → `short-drama-produce` | 本地出图换 ComfyUI 流程；要字幕识别/擦除/超清时加 `byted-mediakit-*`；要剪成片走 `short-drama-edit` |
| D7 验证 | `short-drama-review` ‖ `screenwriter-skill` → `gate.py` → `score.py` → 人工五问 | 去 AI 味复检加 `humanizer` |

**文戏 / 打戏 / 玄幻 / 真人**四轨只在 D5 分叉，D0—D4 不因题材换 skill——换了会导致前半程口径不一致。

## 三、交接卡（每一棒必须交）

```
【交接卡】D4 / EP003
输入：03-人物圣经.md（v2，2026-12-17 定稿）、02-分集大纲.md 第 3 条
本棒只做：按大纲写 EP003，不改人物与大纲
禁改：角色编号、场景地名、上集结尾状态
未决：EP003 结尾卡点是否为付费点（等执行单确认）
交给：shuorenhua（去 AI 味）→ gate.py
```

缺交接卡的复合视为无效——事后无法判断是谁改坏了哪一条。

## 四、什么时候不要复合

- 单集 ≤1 分钟的快产：链路越长越容易漂，直接用 A 套单线。
- 纯格式化、纯改名：一个 skill 足够，加人只会引入新错。
- 已有定稿只做体检：只走 D7，不要顺手"优化"——体检不治病。
- 时间紧到没有复核窗口：宁可不扇出，也要留一次双签。
