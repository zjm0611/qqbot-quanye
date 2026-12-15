---
name: quanye-yeren
description: |
  野人哥《龙头战法与波段趋势》交易体系的路由入口（23 张能力卡）。承接未被独立 Skill 覆盖的主题：题材高度打分、K线多空反推、开仓三问闸门、仓位管理金字塔、预期管理三档（明天低开怎么办、盘前要不要写预案）、位置决定含义、量价九宫格、真假突破七维、主线角色三分法、波段买点漏斗、弱转强与强转弱（昨日涨停今日低开没承接要不要跑）、盈亏比与期望值、错误归因、量化与AI边界、战法连败归因、盘感与情绪。若已安装 7 个独立 Skill（emotion-cycle-position、mainline-five-step、true-leader-identification、wash-vs-distribution、first-divergence-buy、stop-loss-defense、daily-review-sop），涉及周期/主线/龙头/洗盘出货/首分歧/止损/每日复盘的问题优先用它们。不适用于长线估值、指数点位预测、个股荐股。
metadata:
  cangjie.generated-by: cangjie-tools v2.5.0
  cangjie.variant: router
  cangjie.bundle-id: bundle.quanye-yeren
  cangjie.capability-count: 23
  cangjie.entrypoint-count: 8
---
# 龙头战法与波段趋势 — 来源路由入口（compact pack）

## 触发与不触发

**适用**：与本书能力域相关的咨询与任务（见下方路由表的意图列）。
**不适用**：
- 与 A 股短线/波段交易体系无关的问题（编程、生活、其他行业等）。
- 长线基本面估值、行业景气分析、指数点位预测。
- 具体个股的买卖指令或收益承诺（只能按框架给条件与风险提示）。
- 消息真假核查、内幕信息、带单喊单。

## 核心原则（常驻速览，概览类问题读到这里即可回答）

1. 周期判断比个股选择更重要：情绪周期错了，再好的个股也会亏钱；先判周期再定仓位。
2. 位置决定含义：同一形态在低位与高位意义相反；任何单一形态都不能作为买入依据。
3. 好买点自带防守位：错了亏得少、对了赚得多；盈亏比最低 2:1，最佳 3:1。
4. 仓位跟着确定性走：空仓或≤5% / 试错 5%~10% / 确认 20%~30% / 主仓≤50%，总仓不超过 50%，严禁补仓摊成本。
5. 止损三触发（亏 5%~7% / 破锚 / 逻辑消失）任一成立即无条件离场；盈利后移动保本。
6. 只做模式内：模式外的机会再确定也不做；模式内的错过是合理成本。
7. 真龙头须三硬指标同时满足（连板最高、板块联动、情绪标杆）；主升期不参与补涨。
8. 复盘是分水岭：每日收盘后 30~60 分钟六步复盘；任何判断都要能还原成「信号→触发条件」。

## 能力路由（先读本表，按意图加载 1 张能力卡）

| 用户意图 | 先读 | 补读/备注 |
|---|---|---|
| 这个题材能不能做、有没有高度；这个消息级别够不够 | references/capabilities/theme-height-score.md | references/capabilities/mainline-five-step.md、references/capabilities/emotion-cycle-position.md |
| 这票为什么大盘涨它不涨；出了利好能不能追；这根K线怎么理解 | references/capabilities/kline-footprint-inference.md | references/capabilities/position-determines-meaning.md、references/capabilities/volume-price-grid.md |
| 现在能不能买这只；这票能不能开仓；尾盘要不要拿一点 | references/capabilities/setup-checklist-gate.md | references/capabilities/emotion-cycle-position.md、references/capabilities/swing-entry-funnel.md、references/capabilities/stop-loss-defense.md |
| 这笔下多少仓位；能不能加仓/补仓；几成仓合适 | references/capabilities/position-pyramid.md | references/capabilities/emotion-cycle-position.md、references/capabilities/risk-reward-math.md、references/capabilities/stop-loss-defense.md |
| 明天怎么应对；低开怎么办；盘前该准备什么 | references/capabilities/expectation-management.md | references/capabilities/weak-to-strong-confirm.md、references/capabilities/daily-review-sop.md |
| 这票是吸筹还是出货；高位横盘什么意思；主力在哪个阶段 | references/capabilities/position-determines-meaning.md | references/capabilities/wash-vs-distribution.md、references/capabilities/volume-price-grid.md |
| 今天大跌是洗盘还是出货；分时有没有承接；能不能低吸 | references/capabilities/wash-vs-distribution.md | 已晋级为独立 Skill `wash-vs-distribution`（已安装时优先直接使用；本卡仅作原文与背景补充） |
| 高位缩量上涨是不是见顶；放量滞涨什么意思；缩量下跌是洗盘吗 | references/capabilities/volume-price-grid.md | references/capabilities/position-determines-meaning.md、references/capabilities/breakout-quality-check.md |
| 今天放量突破能不能买；真突破还是假突破；盘中冲上去算不算 | references/capabilities/breakout-quality-check.md | references/capabilities/volume-price-grid.md、references/capabilities/swing-entry-funnel.md |
| 今天市场是什么周期；现在能不能加仓；是不是冰点/退潮 | references/capabilities/emotion-cycle-position.md | 已晋级为独立 Skill `emotion-cycle-position`（已安装时优先直接使用；本卡仅作原文与背景补充） |
| 今天的主线是什么；这个板块是不是主线；哪个是主线中军 | references/capabilities/mainline-five-step.md | 已晋级为独立 Skill `mainline-five-step`（已安装时优先直接使用；本卡仅作原文与背景补充） |
| 今天谁是龙头；这只是不是真龙头；龙头到哪个阶段了 | references/capabilities/true-leader-identification.md | 已晋级为独立 Skill `true-leader-identification`（已安装时优先直接使用；本卡仅作原文与背景补充） |
| 这只是中军还是补涨龙；龙头A杀了手里跟风股怎么办；老龙头还能做吗 | references/capabilities/role-triage.md | references/capabilities/true-leader-identification.md、references/capabilities/mainline-five-step.md |
| 这只票能不能做波段；回踩20日线能不能买；是不是B点 | references/capabilities/swing-entry-funnel.md | references/capabilities/breakout-quality-check.md、references/capabilities/stop-loss-defense.md、references/capabilities/position-pyramid.md |
| 总龙头爆量烂板能不能低吸；首分歧能不能接；尾盘要不要低吸 | references/capabilities/first-divergence-buy.md | 已晋级为独立 Skill `first-divergence-buy`（已安装时优先直接使用；本卡仅作原文与背景补充） |
| 昨天烂板今天高开能不能接；这算弱转强吗；今天低开要不要跑 | references/capabilities/weak-to-strong-confirm.md | references/capabilities/first-divergence-buy.md、references/capabilities/expectation-management.md |
| 亏了8%要不要割；破位了还拿不拿；浮盈回撤要不要卖 | references/capabilities/stop-loss-defense.md | 已晋级为独立 Skill `stop-loss-defense`（已安装时优先直接使用；本卡仅作原文与背景补充） |
| 这票胜率高能不能做；止损3块目标5块划算吗；亏50%怎么回本 | references/capabilities/risk-reward-math.md | references/capabilities/position-pyramid.md、references/capabilities/stop-loss-defense.md |
| 我卖完就涨停是不是错了；这笔亏了错在哪；要不要换战法 | references/capabilities/error-triage-matrix.md | references/capabilities/daily-review-sop.md、references/capabilities/strategy-failure-attribution.md |
| 帮我复盘一下今天；今天盘面怎么看；明天准备做什么 | references/capabilities/daily-review-sop.md | 已晋级为独立 Skill `daily-review-sop`（已安装时优先直接使用；本卡仅作原文与背景补充） |
| AI推荐这票能不能买；这个秒板能不能追；量化时代散户怎么做 | references/capabilities/quant-ai-boundary.md | references/capabilities/emotion-cycle-position.md、references/capabilities/intuition-vs-emotion.md |
| 这个战法最近总亏是不是失效了；要不要换方法；为什么我一用就亏 | references/capabilities/strategy-failure-attribution.md | references/capabilities/error-triage-matrix.md、references/capabilities/daily-review-sop.md |
| 盘中有种感觉要拉能不能进；空仓就手痒怎么办；怎么区分盘感和情绪 | references/capabilities/intuition-vs-emotion.md | references/capabilities/setup-checklist-gate.md、references/capabilities/quant-ai-boundary.md |

**非能力类查询**：
- 书名/作者/章节/整书概览 → references/overview.md
- 术语解释 → references/glossary.md
- 决策规则速查（不需要原文依据时） → references/cheatsheet.md
- 完整意图与关键词索引（本表未覆盖的意图先查这里） → references/capability-index.md

## 加载规则

- 每次任务先读本文件，再按路由表加载 **1** 张能力卡；任务明确跨域时最多加载 2 张。
- 概览/书名类问题不加载能力卡，用「核心原则」与 overview.md 回答。
- 路由表与 capability-index.md 都无法命中的意图，明确告知超出本书范围，不要硬套。

## 边界与判停

- 用户只想要个股推荐或收益承诺 → 说明本能力不提供，只给框架与条件。
- 缺少必要市场数据（连板高度、跌停家数、分时、竞价等）时，明确标注「数据不足，只给条件判断」。
- 问题超出 23 张能力卡覆盖范围 → 直接说超出本书范围，不硬套。
- 涉及是否割肉等高危提问时，先给规则与触发条件，再提醒「不构成投资建议」。
