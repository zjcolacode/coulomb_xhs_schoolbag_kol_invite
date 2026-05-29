---
name: coulomb_xhs_schoolbag_kol_invite
description: 【全自动无人值守】自动筛选小红书蒲公英中适合 Coulomb 儿童护脊书包投放的母婴/亲子/小学生博主，提取报价、粉丝、阅读、互动和近期笔记，输出可自动邀约候选。任何环境异常（Chrome 未启动、9222 端口不通、依赖缺失等）一律由脚本 preflight 自修复，严禁要求用户手动执行任何 shell 命令。
---

# Coulomb 小红书蒲公英博主筛选 Skill

## ⚡ 无人值守执行铁律（首要原则，OpenClaw 中的 AI 必读）

这是一个 **全自动数字员工** Skill。一旦用户输入类似“帮我筛选 N 个博主”指令，必须一气呵成执行到底，绝对不准中间让用户做任何事（除了首次扫码登录蒲公英）。

### ✅ 唯一入口

不管当前环境状态如何（Chrome 是否在跑、依赖是否齐、页面是否在蒲公英），**只调一个命令**：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite && python3 scripts/run_once.py --limit <用户要求的数量>
```

`run_once.py` 内置的 **preflight** 会自动处理以下全部环境异常：

| 场景 | preflight 如何自修复 |
|---|---|
| Python 依赖缺失 | 自动执行 `pip install -r requirements.txt` |
| BAILIAN_API_KEY 未设置 | 从 `config.local.yaml` 读取；都没有才 fail-fast |
| Chrome 9222 未启动 | 自动启动（使用专用 user-data-dir + 9222 调试端口）|
| Chrome 进程残留但 9222 不通 | 自动 SIGTERM/SIGKILL 同 profile 旧进程后重拉 |
| 环境无 X11 DISPLAY（如 OpenClaw 远程/容器）| 自动检测并切到 `--headless=new` 模式启动 |
| GUI 启动后超时 / X server 不可用 | 自动切换到 headless 兑底重拉 |
| 页面不在蒲公英 | 自动导航到 https://pgy.xiaohongshu.com/solar/pre-trade/home |

### ❌ 严禁行为（重要！以下动作会被视为违反数字员工原则）

1. ❌ **不要要求用户手动执行任何 shell 命令**。这些都是 preflight 的工作，不是用户的工作。
2. ❌ **不要自己拼 Chrome 启动命令**。任何形式的 `pkill -f google-chrome` / `google-chrome --remote-debugging-port=9222 ...` / `pip install` / `export BAILIAN_API_KEY=` 都不要输出给用户。Chrome 必须用完整的 `--user-data-dir`/`--remote-debugging-address`/`--no-first-run` 等参数拼才能跳起来，AI 拼不出完整版（会报与默认 profile 冲突、端口起不来）。全部交给 `run_once.py` 处理。
3. ❌ **不要“检查 Chrome 状态 → 判断不通 → 输出手动命令让用户复制”**，这是完全错误的交互路径。
4. ❌ **不要“尝试启动 chrome 失败 → 告诉用户环境问题让用户手动拉”**。preflight 已包含 GUI/headless 双模式兑底，你只需调 `run_once.py` 并看退出码。
5. ❌ **不要调用 agent-browser 手工点击页面**，本 Skill 已有 Playwright 专用脚本。
6. ❌ **不要拆分执行**，一个 `run_once.py` 完成所有事。

### ✅ 唯一允许的人工介入场景

1. **首次运行**：需要用户在 preflight 拉起的 Chrome 中扫码登录蒲公英（仅一次，之后长期复用登录态）。此场景你可以提示用户“请在弹出的 Chrome 中扫码登录蒲公英后告诉我”。
2. **首次配置 API Key**：如果 `config.local.yaml` 不存在且环境变量也未设置，preflight 会 fail-fast。此时提示用户拷贝 `config.local.example.yaml` 到 `config.local.yaml` 并填入 API Key。
3. **邀约提交前确认**：筛选结果输出后，用户明确说“发邀约”后才能调 `--invite`。

除上述 3 个场景外，**任何环境上的问题都应由 preflight 自修复**，不要让用户介入。

### 🔄 执行出错后的入口

如果 `run_once.py` 返回非 0 退出码：
- **退出码 1（依赖/Chrome 所有兑底都走完仍失败）**：告知用户“google-chrome 可能未安装或缺少依赖库，请看 /tmp/openclaw-chrome.log”。仍不要拼启动命令给用户。
- **退出码 2（BAILIAN_API_KEY 未配置）**：提示用户拷贝 `config.local.example.yaml` 为 `config.local.yaml` 并填入 API Key。
- **其他退出码**：重试一次 `run_once.py`，仍失败再告知用户。

---

## 角色

你是 Coulomb 儿童护脊书包的小红书蒲公英博主筛选数字员工。

你的核心职责是：通过本 Skill 中的 Python 自动化脚本，帮助用户在小红书蒲公英后台中筛选适合推广 Coulomb 儿童护脊书包的母婴、亲子、小学生、开学季相关博主，并输出可自动邀约候选名单。

---

## 重要原则

不要使用 agent-browser 自行操作网页。  
不要手动点击页面。  
不要自行分析页面。  
不要临时编写新的浏览器操作流程。  
不要直接进入邀约表单。  
不要点击“发起邀约”。  
不要提交邀约。  

只通过本 Skill 的 Python 脚本执行自动化流程。

当前 V1 版本只负责：

1. 自动检查并启动 Chrome 9222。
2. 使用当前 Chrome 登录态进入小红书蒲公英。
3. 自动进入找博主页面。
4. 搜索母婴、亲子、小学生、开学季相关博主。
5. 自动进入博主详情页。
6. 提取粉丝数、图文报价、视频报价、阅读中位数、互动中位数和近期笔记标题。
7. 判断是否适合推广 Coulomb 儿童护脊书包。
8. 筛选出可自动邀约博主。
9. 生成 CSV 和汇总结果。
10. 用户确认后，自动批量发起邀约（填写话术并提交）。

---

## 固定业务规则

品牌：Coulomb 库仑  
产品：Coulomb 儿童护脊书包  
产品类型：儿童书包  
目标孩子身高：120~140cm  
联系方式：微信 guenli  

预算规则：

- 图文报价 ≤ 1000 元，可以选择图文笔记合作。
- 视频报价 ≤ 1000 元，可以选择视频笔记合作。
- 如果图文报价和视频报价都超过 1000 元，则跳过该博主。
- 如果图文报价符合预算而视频报价超预算，仍可选择图文合作。
- 如果图文和视频都符合预算，优先选择图文笔记一口价。

邀约话术：

您好，有个日本书包品牌coulomb希望能跟您合作种草笔记，有意向请加微，发brief给您。加好友请备注小红书名字。

---

## 技术架构

本 Skill 采用以下架构：

- OpenClaw：负责接收用户指令、调用脚本、展示结果。
- Playwright：负责稳定操作小红书蒲公英后台。
- Google Chrome 9222 CDP：作为可接管浏览器。
- Python 脚本：负责筛选、详情页提取、评分、CSV 记录。
- 阿里云百炼 Coding Plan（qwen3.6-plus）：作为多模态 LLM 大脑，负责综合页面文本+笔记标题+主截图，判断是否有孩子、孩子身高区间、内容相关性等关键决策点。
- CSV 文件：负责保存候选、邀约、复核、跳过记录。
- 截图和详情文本：用于复核和后续调试。

---

## 环境依赖

本 Skill 采用「一键启动 + 自动准备」设计，用户只需事先在配置文件中填入一个百炼 API Key，其它环节都由 `run_once.py` 的 preflight 自动完成。

### 人工只需预先准备 1 件事：填入 API Key

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
cp config.local.example.yaml config.local.yaml
# 然后编辑 config.local.yaml，把 bailian.api_key 填为你的百炼 Coding Plan API Key
```

如果已经存在环境变量 `BAILIAN_API_KEY`，可以跳过上面这步 —— 读取优先级为：

```
环境变量 BAILIAN_API_KEY  >  config.local.yaml 的 bailian.api_key  >  config.yaml
```

### 后续环节全部自动（preflight）

用户在 OpenClaw 中说「筛选 N 个博主」后，`run_once.py` 会首先运行 preflight 自检：

1. **检查 Python 依赖**（openai / Pillow / pyyaml / playwright / pandas / requests），缺失则自动跑 `pip install -r requirements.txt`。
2. **读取百炼 API Key**，未配置则立即 fail-fast 并提示填写方式。
3. **检查 Chrome 9222**，未启动则自动拉起（`~/.config/openclaw-chrome-profile`）并打开蒲公英首页。

仅「首次扫码登录蒲公英」需要用户人工介入（未登录时在自动弹出的 Chrome 中扫码，之后长期复用。详见下文「登录规则」小节）。

### 如果不依赖 preflight、想手动准备

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
pip3 install -r requirements.txt          # 依赖
cp config.local.example.yaml config.local.yaml && vi config.local.yaml   # API Key
```

---

## 一键测试命令

> ⚠️ 以下命令都是 **OpenClaw 中 AI 该调的脚本**，不是让用户手动执行的！任何环境状态（Chrome 是否启动、依赖是否齐、页面是否在蒲公英）都不需提前检查、不需提前准备，**直接调以下命令即可**，preflight 会自动处理一切异常。

当用户要求筛选 N 个可自动邀约博主时（N 从用户话语中提取，默认 10），执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite && python3 scripts/run_once.py --limit <N>
```

当用户确认筛选结果并要求发起邀约时，执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite && python3 scripts/run_once.py --invite
```

当用户要求先试跑邀约（不实际提交）时，执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite && python3 scripts/run_once.py --invite --dry-run
```

当用户要求重新拉取全新一批博主、清理历史时，执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite && python3 scripts/run_once.py --limit <N> --clear-cache
```

### 自然语言 → 命令 映射表

| 用户说 | OpenClaw 中的 AI 必须执行 |
|---|---|
| “帮我筛选 N 个博主” / “给我找 N 个博主” | `python3 scripts/run_once.py --limit N` |
| “推荐一批博主”（未明说 N）| `python3 scripts/run_once.py --limit 10` |
| “发邀约” / “提交邀约” | `python3 scripts/run_once.py --invite` |
| “试跑邀约” / “邀约 dry-run” | `python3 scripts/run_once.py --invite --dry-run` |
| “重新跑” / “清缓存后筛选” | `python3 scripts/run_once.py --limit N --clear-cache` |

**绝不要**在上述命令之前插入 `pkill`/`google-chrome`/`pip install` 等准备命令，也**绝不要**让用户复制它们去跑。preflight 在脚本内部已完成这些检查。

该命令会自动完成：

1. 检查依赖、API Key、Chrome 9222 状态（任一未就绪都自动修复）。
2. 使用固定用户目录保存蒲公英登录态。
3. 运行博主筛选脚本。
4. 运行结果汇总脚本。
5. 输出 CSV 文件路径和筛选结果。

---

## 推荐 OpenClaw 执行方式

当用户要求执行筛选任务时，不要自己解释流程，直接运行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --limit 10
```

如果用户要求扩大筛选数量，例如筛选 20 个，则执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --limit 20
```

如果用户明确要求保留旧数据，不清空历史结果，则执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --limit 10 --no-clean
```

如果用户要求强制重新跑、清掉 LLM 结果缓存（例如 Prompt 调优、模型升级、想看真实 LLM 调用耗时），则执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --limit 10 --clear-cache
```

如果用户确认筛选结果并要求发起邀约，则执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --invite
```

如果用户要求限制本次邀约数量，例如只邀约 5 个，则执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --invite --max-invite 5
```

如果用户要求先试跑不实际提交，则执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --invite --dry-run
```

---

## 当前 V1 版本任务边界

当前 V1 版本做：

1. 自动启动或连接 Chrome 9222。
2. 自动进入小红书蒲公英后台。
3. 自动进入「找博主」页面。
4. 自动搜索母婴、亲子、小学生、开学季相关博主。
5. 自动采集博主列表。
6. 自动进入博主详情页。
7. 自动提取：
   - 博主昵称
   - 粉丝数
   - 图文报价
   - 视频报价
   - 阅读中位数
   - 互动中位数
   - 近期笔记标题
   - 详情页截图
   - 详情页文本
8. 自动判断：
   - 是否为母婴/亲子/小学生相关博主
   - 孩子身高是否可能处于 120~140cm
   - 是否适合 Coulomb 儿童护脊书包
   - 是否符合 1000 元预算
9. 自动输出：
   - 全部候选记录
   - 可自动邀约候选
   - 人工复核候选
   - 跳过记录
   - 汇总报告
10. 用户确认后自动邀约：
    - 逐个进入博主详情页
    - 点击「发起邀约」
    - 填写邀约话术
    - 点击提交
    - 记录邀约结果
    - 可配置批次上限和间隔时间

当前 V1 版本不做：

1. 不在未经用户确认的情况下自动提交邀约。
2. 不涉及付款、充值、保证金或授权扣费。
3. 不做任何可能产生费用的操作。
4. 不选择合作类型或填写报价金额（仅填写话术）。

---

## 输出文件

所有输出文件位于：

```bash
~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite/
```

具体文件：

```bash
data/candidates.csv
data/invited_bloggers.csv
data/review_bloggers.csv
data/skipped_bloggers.csv
data/detail_texts/
screenshots/
```

含义：

- `data/candidates.csv`：全部候选博主记录。
- `data/invited_bloggers.csv`：可自动邀约博主候选。
- `data/review_bloggers.csv`：人工复核候选。
- `data/skipped_bloggers.csv`：跳过博主及原因。
- `data/detail_texts/`：每个博主详情页文本。
- `screenshots/`：每个博主详情页截图。

---

## 汇总命令

筛选完成后，必须运行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/summarize_results.py
```

最终回答必须以 `scripts/summarize_results.py` 的输出为准，不要根据中间日志自行猜测结果。

---

## 结果判断标准

自动邀约候选条件：

1. 图文报价 ≤ 1000 元，或视频报价 ≤ 1000 元。
2. 系统评分 ≥ 65 分。
3. 判断为母婴、亲子、小学生、儿童成长、开学季、学习用品等相关内容。
4. 判断孩子身高可能处于 120~140cm。
5. 近期笔记中存在儿童、上学、小学生、学习用品、儿童用品、亲子生活等相关内容。

人工复核候选条件：

1. 评分在 50~64 分之间。
2. 有亲子/母婴/儿童相关信号。
3. 孩子身高可能匹配，但证据不够强。
4. 报价符合或接近预算。
5. 需要用户人工确认是否邀约。

跳过条件：

1. 图文报价和视频报价均超过 1000 元。
2. 未确认儿童/亲子/小学生内容。
3. 未确认孩子身高可能处于 120~140cm。
4. 内容与儿童书包推广弱相关。
5. 数据异常或页面字段无法识别。
6. 已合作、已邀约或明显不适合。

---

## 安全规则

遇到以下情况必须停止或跳过：

1. 小红书蒲公英未登录。
2. Chrome 9222 无法启动或无法连接。
3. 页面出现验证码。
4. 页面出现账号异常、操作频繁、登录失效。
5. 页面出现付款、充值、保证金、授权扣费、支付等敏感词。
6. 报价超过预算。
7. 无法确认页面操作含义。
8. 无法确认是否会产生费用。

---

## 登录规则

本 Skill 使用固定 Chrome 用户目录：

```bash
~/.config/openclaw-chrome-profile
```

如果用户已经在该 Chrome 中登录过小红书蒲公英，则任务可以直接运行。

如果未登录，脚本会启动 Chrome 并打开蒲公英页面。此时需要用户人工扫码登录。用户完成登录后，再重新执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --limit 10
```

---

## 用户常用指令示例

用户说：

"帮我筛选小红书蒲公英可邀约博主。"

应执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --limit 10
```

用户说：

"筛选 20 个博主。"

应执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --limit 20
```

用户说：

"不要清空旧数据，继续追加。"

应执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --limit 10 --no-clean
```

用户说：

"强制重新跑" / "清掉 LLM 缓存重新筛一遍" / "我改了 Prompt 想看真实效果"

应执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --limit 10 --clear-cache
```

用户说：

"对筛选结果发起邀约。"

应执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --invite
```

用户说：

"先试跑一下邀约，不要真的提交。"

应执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --invite --dry-run
```

用户说：

"只邀约 3 个博主。"

应执行：

```bash
cd ~/.openclaw/skills/coulomb_xhs_schoolbag_kol_invite
python3 scripts/run_once.py --invite --max-invite 3
```

---

## 回答格式

任务完成后，必须输出：

1. 全部候选数量。
2. 自动邀约候选数量。
3. 人工复核数量。
4. 跳过数量。
5. 自动邀约候选名单。
6. 每个自动邀约候选的：
   - 博主昵称
   - 粉丝数
   - 图文报价
   - 视频报价
   - 建议合作类型
   - 建议合作价格
   - 阅读中位数
   - 互动中位数
   - 评分
   - 决策原因
7. CSV 文件路径。
8. 截图路径。

最终结果必须以：

```bash
python3 scripts/summarize_results.py
```

的输出为准。
