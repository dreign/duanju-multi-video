# Skill 台账与外部仓库

数据核验：本机扫描 2026-12-17；外部星数为 2026-12 公开数据，会变，装前现查一次。

## 一、本机已装（36 个短剧相关 skill，分四套）

### A 套 · zenstory/drama-skills（13 个，5.7k★，全链路标准件）

| skill | 能干什么 | 框架位置 |
| --- | --- | --- |
| `short-drama` | 立项、全局配置、形态选型、路由、创作台 | 第 0 步 |
| `short-drama-novel-analyze` | 拆长篇小说、章节索引、改编价值评估 | D1 上游 |
| `short-drama-develop` | 改编方案、立项简报、导演阐述、分集大纲 | D1、D2 |
| `short-drama-write` | 单集剧本、修订、去 AI 味润色 | D4 主笔 |
| `short-drama-assets` | 人物/造型/场景/道具/声线，写《视觉设定》 | D3 下游 |
| `short-drama-storyboard` | 切镜、调度、首尾帧 | D5 文戏 |
| `short-drama-image-prompts` | 静态图提示词 | D6 |
| `short-drama-video-prompts` | 视频提示词、表演、运镜、口型 | D6 |
| `short-drama-review` | 独立审查 + 跨场连戏核查（只出问题单） | 全维校验位 |
| `short-drama-breakdown` | 拆对标成片、测集长镜长对白密度 | D0、D1 校验 |
| `short-drama-edit` | 剪辑单、字幕、响度、渲染验收 | D6 后段 |
| `short-drama-produce` | 确认后批量调接口出图出视频 | D6 执行 |
| `short-drama-director` | 该套系总控（五道前置锁） | 可选总控 |

特点：**软门禁**，只硬拦确定性机械与安全错误；文档契约固定（剧本.md / 视觉设定.md / 分镜.md / 图片提示词.md / 视频提示词.md）。

### B 套 · 漫剧老李 V8.2.0-SLIM（10 个，3.8k★，规则最硬的导演系统）

| skill | 能干什么 | 框架位置 |
| --- | --- | --- |
| `sd-script-engine` | 六阶段编剧链、小说改编、外来剧本润色 | D2、D3 主笔 |
| `sd-recon-engine` | 对标采风、情报卡十三项 | D0 主笔 |
| `sd-decision-engine` | 情境映射 E01—E15，答"这场戏用什么机位" | D5 选型 |
| `sd-storyboard-engine` | 文戏分镜 + 多面板故事板图 | D5 文戏 |
| `sd-combat-engine` | 通用/国风打戏分镜 | D5 打戏 |
| `sd-xuanhuan-engine` | 玄幻仙侠斗法 | D5 打戏分支 |
| `sd-real-engine` | 真人写实格斗 | D5 打戏分支 |
| `sd-asset-engine` | 三清单拆资产、空间连续性、道具单实例锁 | D3 下游、D5 前置 |
| `sd-feed-engine` | 投喂稿、输出前闸门、素材接线单 | D5 收口 |
| `sd-qc-engine` | 成片质检、跨集一致性台账、声音设计 | D5、D6 校验 |

特点：**五道锁 + 画风锁**、C1—C41 质检、素材形态 M0/M1/M2 分明（不持有图，禁止索要图片）。适合"规则可机检"的硬流程。

### C 套 · shuohao-skills（6 个 + character-refs，7.7k★，脚本化质量门）

| skill | 能干什么 | 框架位置 |
| --- | --- | --- |
| `novel-outline` | 改编大纲五件套，14 道脚本质量门 | D1、D2 |
| `novel-characters` | 角色圣经：画像、形象提示词、音色提示词 | D3 |
| `character-refs` | 角色三视图参考图量产 | D3、D6 |
| `novel-art` | 美术圣经：场景、叙事道具、光照变体，11 道门 | D3、D5 |
| `novel-script` | 场次 + 节拍流剧本，逐集时长确定性折算 | D4 主笔 |
| `novel-storyboard` | 段→分镜→分镜图→投产包，17 道门 | D5 |

特点：**JSON 中间态 + 脚本校验 + 中英双语报告**，最适合批产时的数据不漂移。

### D 套 · 内置能力件

`doubao-novel-writing`（选题/开篇/诊断/市场调查，D1 扇出候选）、`jimeng-drama`（即梦短剧剧组）、`seedance-25`（Seedance 2.5 参数）、`doubao-creative-video`、`doubao-creative-design`、`byted-mediakit-image/video`（抠像、字幕识别、超清、擦除）、`jianying-create`（剪映）、`seed-music-doubao`（配乐）。

### 制作执行层（非写作）

`hyperframes` 系列 3 个、`remotion-video` / `remotion-best-practices` / `remotion-to-hyperframes`、`kinetic-typography`、`video-shotcraft`、`openmotion` 系列 7 个、`dreamina-canvas-cli`。做片头、动态封面、数据动画时用，不参与剧本判断。

## 二、外部高星仓库（按星数）

| 仓库 | 星 | 强在哪 | 判断 |
| --- | --- | --- | --- |
| `blader/humanizer` | 80.8k | 26 类 AI 写作痕迹（维基百科 Signs of AI writing），盲测 16/16 胜过原文 | **建议装**，D4 去 AI 味校验位，与本机 `shuorenhua` 互为双签 |
| `eternityspring/shuohao-skills` | 7.7k | 五段管线 + 50+ 脚本质量门 + 投产包 | 已装（C 套） |
| `zenstory-ai/drama-skills` | 5.7k | 全链路 13 skill，软门禁 105 条 | 已装（A 套） |
| `human-writing` | 5k | 活人感中文写作，磨对白与旁白 | 可选，D4 扇出第二主笔 |
| `sepia` | 4.1k | 按场景匹配文风的小说去 AI 味（StoryScope） | 可选，长篇改编时用 |
| `lixiaoxiao9888-create/manju-laoli-skill` | 3.8k | 1 总控 + 10 子技能 + 48 份规则库，文武三轨 | 已装（B 套） |
| `UnderleveledBuilder/awesome-short-drama-skills` | 3.4k | 121 个 skill 的精选目录，按阶段与模型分类 | **当目录用**，不整包装 |
| `xuanyustudio/LocalMiniDrama` | 2.7k | 本地离线一站式短剧工作台（Electron） | 平台不是 skill，做本地产线时参考 |
| `jtydhr88/screenwriting-skills` | 2.3k | 27 个编剧理论 skill（结构/Truby/场景/对白/编剧室） | 当技艺书架，D2、D4 卡壳时查 |
| `0xsline/short-drama` | 1.7k | 选题→四层反派→带卡点集纲→五维自检，状态存 `.drama-state.json` | 已半年未更新，只取"四层反派"口径 |
| `Shanyin-ai/shanyin-screenwriting-master` | 1.4k | 1—3 分钟到 90 分钟全格式编剧 | 想扩长片再装 |
| `seedance-2-5-video-director` | 951 | Seedance 2.5 提示词、人物锁定、续写 | D6 参考 |
| `short-drama-factory` | 809 | 一句创意→60—100 集带卡点 + 机检规则 | 对照它的机检规则，别重复造 |
| `shanyin-director-master` | 676 | 剧本→导演定调→九列分镜表（xlsx） | 要交付 Excel 分镜表时用 |
| `forest-laoli-h3` | 131 | 漫剧老李 H3 版：三字段/六段式投喂稿 + 机检 | **与 H3 产线最贴**，值得对照 |
| `screenwriter-skill` | 132 | 红果 Top100 蒸馏的 38 条审稿规则 | 轻量，当 D2/D4 第二签 |

## 三、四套怎么选（不是越多越好）

| 你要的 | 用哪套 | 理由 |
| --- | --- | --- |
| 三天出一集能给人看的稿 | A 套 + `humanizer` | 文档契约清楚，链路短 |
| 剧本要过硬规则、要给平台交质检 | B 套 | 五道锁 + C 系列质检，规则密度最高 |
| 80—100 集批产，怕数据漂移 | C 套为主，A 套补提示词 | JSON 中间态 + 脚本门，编号能一路带下去 |
| 到出片、要控制成本 | A 套 + B 套 `sd-feed-engine` + 内置 mediab/seedance | 投喂稿干净，素材形态分明 |
| 已有剧本只做体检 | `short-drama-review` + `screenwriter-skill` + `gate.py` | 不改稿，只出问题单 |

## 四、装配纪律

1. 装前读对方 `SKILL.md`，确认它的闸门不与本框架冲突（尤其"是否自动调付费接口"）。
2. 一次只装一个，装完拿**一集旧稿**跑一遍，看分数是否真的变了；没变就是没生效。
3. 带脚本的 skill 先看脚本再跑，它会在你机器上执行代码。
4. 星数不是门槛，更新日期是——超过 180 天未更新的，只取方法论，不接它的脚本。
5. 同维最多挂 3 个主笔。超过 3 个，交接成本大于收益。
