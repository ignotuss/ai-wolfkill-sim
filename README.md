# 狼人杀 AI 模拟器

一个基于 Python 阶段状态机的狼人杀 AI 模拟器。它支持随机 Agent 与 OpenAI 兼容 LLM Agent，提供命令行批量模拟、网页逐步推演、回放摘要和多种发言人格，适合用于测试狼人杀规则、比较 Agent 行为以及观察信息可见性对推理的影响。

## 功能

- 版型：`wolf_king_12`（狼王守卫）和 `fog_bell_12`（雾隐钟鸣）
- Agent 模式：`random` 随机基线、`llm` OpenAI 兼容大模型
- 网页端：选择版型和模式，逐步或自动推进对局，查看事件、发言与回放
- 回放：每局可保存为 JSON，并可通过 CLI 输出摘要
- 信息可见性：公开、狼人团队、隐藏、行动者自明
- 人格：8 种发言人格，影响发言风格、长度与分析重点

## 快速开始

需要 Python 3.10+。

建议先在虚拟环境里安装依赖：

```bash
python -m venv .venv
```

Windows：

```powershell
.venv\Scripts\activate
```

macOS / Linux：

```bash
source .venv/bin/activate
```

然后安装依赖：

```bash
pip install -r requirements.txt
```

随机模式（推荐先跑这个，不依赖 API）：

```bash
python -m werewolf_sim run --mode random --games 2 --board wolf_king_12 --seed 42
```

LLM 模式：

```bash
python -m werewolf_sim run --mode llm --games 1
```

网页模式：

```bash
python -m werewolf_sim serve --port 8787
```

然后访问 `http://127.0.0.1:8787`。

查看回放：

```bash
python -m werewolf_sim replay runs/game_xxx.json
```

## LLM 配置

复制 `.env.example` 为 `.env`，填入：

- `LLM_API_KEY` 或兼容旧名 `DEEPSEEK_API_KEY`
- `LLM_BASE_URL`，默认 `https://api.deepseek.com`
- `LLM_MODEL`，默认 `deepseek-v4-flash`
- `LLM_REASONING_EFFORT`，可选 `low` / `medium` / `high`

项目使用 OpenAI 兼容接口，也可以改成其他兼容服务。`.env` 已被 Git 忽略，不应提交到仓库。

## 项目结构

```text
ai-wolfkill-sim/
  werewolf_sim/
    engine.py      # 显式阶段状态机
    rules.py       # 角色、阵营、版型与玩家状态
    agents.py      # Random/LLM Agent 与发言人格
    runner.py      # 批量运行与回放保存
    server.py      # 本地 API 与网页静态服务
    config.py      # 环境变量配置
    state.py       # 事件数据结构
  web/             # 网页前端
  scripts/         # LLM 冒烟与前端验证脚本
  runs/            # 运行生成的回放，不纳入版本控制
  requirements.txt
```

## 版型说明

`wolf_king_12` 为 12 人狼王守卫局：3 狼人、1 狼王、4 村民、预言家、女巫、猎人、守卫。流程包含守卫守人、狼人行动、女巫用药、预言家查验、警长竞选、公布死讯、自由发言与投票放逐。

`fog_bell_12` 为动态版型：从好人池和狼人池随机抽取 8 好人与 4 狼人，包含异界预言家、审判官、守夜人、孤狼、祭品、梦魇等角色，并带钟鸣、仪式、止钟、封印等机制。运行时可使用 `--board fog_bell_12` 选择。

## 开发验证

- LLM 冒烟：`python scripts/smoke_llm.py`
- 前端验证脚本在 `scripts/` 下，需要 Node.js 和对应依赖
- 随机回归：`python -m werewolf_sim run --mode random --games 1 --seed 5`

## License

MIT
