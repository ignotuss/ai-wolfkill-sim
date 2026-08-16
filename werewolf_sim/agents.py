"""Agent 实现：随机基线 + OpenAI 兼容 LLM。"""

from __future__ import annotations

import json
import random
import re
from typing import Any, Optional

from .rules import Camp, Player, RoleType


class Agent:
    """Agent 接口。"""

    def decide(self, action: str, ctx: dict) -> dict:
        raise NotImplementedError


PERSONAS = [
    {
        "name": "沉稳逻辑派",
        "style": "语气平稳克制，先铺陈已知信息再推导结论，善用因果链条",
        "focus": "重点关注发言前后矛盾与逻辑漏洞",
        "length": "中等偏长，结构完整",
    },
    {
        "name": "犀利进攻派",
        "style": "措辞直接，敢于点名质疑，不绕弯子",
        "focus": "重点关注站边与票型，喜欢追问对方视角",
        "length": "精炼短句",
    },
    {
        "name": "谨慎保守派",
        "style": "语气温和，表态留有余地，倾向先听一圈再做判断",
        "focus": "重点关注信息遗漏，不轻易下结论",
        "length": "中等，节奏偏慢",
    },
    {
        "name": "票型分析派",
        "style": "理性条理，习惯引用投票行为和站边变化说话",
        "focus": "重点关注投票行为、站边迁移与抱团关系",
        "length": "中等偏长，喜欢分点分析",
    },
    {
        "name": "状态观察派",
        "style": "直觉与理性结合，会描述对发言状态的感受",
        "focus": "重点关注回避、应激与反常状态",
        "length": "中等",
    },
    {
        "name": "位置学分析派",
        "style": "冷静细致，喜欢从座位结构和警上形态切入",
        "focus": "重点关注座位关系、警上警下结构与相邻位",
        "length": "中等",
    },
    {
        "name": "简洁实干派",
        "style": "话少但要点明确，直接给结论和行动建议",
        "focus": "重点关注谁该出、谁该留，讲求效率",
        "length": "短",
    },
    {
        "name": "代入共情派",
        "style": "用第一人称感受讲述自己的视角，语言生活化",
        "focus": "重点关注个人视角的完整性与可信度",
        "length": "中等偏长",
    },
]


class RandomAgent(Agent):
    """规则随机的基线 Agent，用于引擎自测与对照。"""

    def __init__(self, player: Player, rng: random.Random, persona: Optional[dict] = None):
        self.player = player
        self.rng = rng
        self.persona = persona or PERSONAS[0]

    def decide(self, action: str, ctx: dict) -> dict:
        r = self.rng
        alive = list(ctx.get("alive", []))
        me = ctx["player_id"]
        others = [i for i in alive if i != me]
        known = ctx.get("known", {})

        if action == "guard":
            last = known.get("last_guarded")
            opts = [i for i in others if i != last]
            if r.random() < 0.35 or not opts:
                return {"target": None}
            return {"target": r.choice(opts)}

        if action == "wolf":
            teammates = set(known.get("teammates", []))
            targets = [i for i in alive if i not in teammates]
            if r.random() < 0.15:
                return {
                    "mode": "ritual",
                    "target": None,
                    "message": "今晚敲钟，不打刀",
                }
            return {
                "mode": "kill",
                "target": r.choice(targets) if targets else None,
                "message": r.choice(
                    [
                        "先刀预言家方向",
                        "从边缘位置动刀",
                        "今晚杀一个，白天看反应",
                        "刀倒牌快的玩家",
                    ]
                ),
            }

        if action == "nightmare":
            if ctx.get("round", 1) <= 1 or known.get("nightmare_used"):
                return {"target": None}
            if others and r.random() < 0.65:
                return {"target": r.choice(others)}
            return {"target": None}

        if action == "watchman":
            if known.get("stop_used"):
                return {"use": False}
            return {"use": r.random() < 0.3}

        if action == "trickster":
            return {"target": r.choice(others) if others else None}

        if action == "fortune":
            if len(others) >= 2:
                a, b = r.sample(others, 2)
                return {"target_a": a, "target_b": b}
            return {"target_a": None, "target_b": None}

        if action == "spy":
            return {"target": r.choice(others) if others else None}

        if action == "lone_peek":
            if known.get("lone_peek_used"):
                return {"target": None}
            if others and r.random() < 0.5:
                return {"target": r.choice(others)}
            return {"target": None}

        if action == "medium":
            if known.get("medium_used"):
                return {"use": False}
            return {"use": r.random() < 0.6}

        if action == "assassin_silent":
            if known.get("silent_used") or ctx.get("round", 1) <= 1:
                return {"use": False}
            return {"use": r.random() < 0.4}

        if action == "assassin_peek":
            if known.get("bell_peek_used"):
                return {"use": False}
            return {"use": r.random() < 0.5}

        if action == "judge":
            if known.get("judge_used"):
                return {"use": False, "target": None}
            if others and r.random() < 0.25:
                return {"use": True, "target": r.choice(others)}
            return {"use": False, "target": None}

        if action == "wwk":
            if others and r.random() < 0.35:
                return {"use": True, "target": r.choice(others)}
            return {"use": False, "target": None}

        if action == "sacrifice":
            return {"target": r.choice(others) if others else None}

        if action == "witch":
            wolf_target = ctx.get("wolf_target")
            fog_potions = known.get("potions_left")
            can_heal = bool(
                known.get("has_antidote")
                or (fog_potions is not None and fog_potions > 0 and known.get("last_potion") != "antidote")
            )
            if can_heal and wolf_target and (ctx["round"] == 1 or wolf_target != me):
                return {"use": "antidote", "target": wolf_target}
            can_poison = bool(
                known.get("has_poison")
                or (fog_potions is not None and fog_potions > 0 and known.get("last_potion") != "poison")
            )
            if can_poison and others and r.random() < 0.3:
                return {"use": "poison", "target": r.choice(others)}
            return {"use": "none", "target": None}

        if action == "seer":
            checked = set(known.get("checks", {}))
            opts = [i for i in others if i not in checked]
            return {"target": r.choice(opts) if opts else (r.choice(others) if others else None)}

        if action == "sheriff_run":
            if ctx.get("role") in (RoleType.SEER.value, RoleType.WITCH.value):
                return {"run": True}
            return {"run": r.random() < 0.3}

        if action == "speech":
            return {"content": self._speech(ctx)}

        if action == "sheriff_vote":
            candidates = ctx.get("candidates", [])
            return {"target": r.choice(candidates) if candidates else None}

        if action == "vote":
            return {"target": r.choice(others) if others else None}

        if action in ("shoot", "transfer"):
            if others and r.random() < 0.85:
                return {"target": r.choice(others)}
            return {"target": None}

        return {"target": None}

    def _speech(self, ctx: dict) -> str:
        role = ctx.get("role")
        me = ctx["player_id"]
        style = self.persona.get("name", "沉稳逻辑派")
        openings = {
            "犀利进攻派": f"我{me}号把话放这，今天必须给出方向。",
            "谨慎保守派": f"{me}号先不急着表态，等后置位说完。",
            "简洁实干派": f"{me}号，结论先行。",
            "代入共情派": f"从我这个位置看，{me}号有几个点想跟大家说。",
            "票型分析派": f"{me}号，我们先看票型再说话。",
            "位置学分析派": f"{me}号，先看这个位置关系。",
            "状态观察派": f"{me}号观察了一圈，有几个状态明显不对。",
        }
        opening = openings.get(style, f"我是{me}号，先说我的判断。")
        if role in (RoleType.SEER.value, RoleType.OTHERWORLD_SEER.value):
            checks = ctx.get("known", {}).get("checks", {})
            if checks:
                pid, res = list(checks.items())[-1]
                return f"{opening}我是预言家，昨晚查验 {pid}号是{res}，今天请大家跟我出票。"
            return f"{opening}我是预言家，第一晚信息还没公布，先听警上发言。"
        if role in (
            RoleType.WEREWOLF.value,
            RoleType.WOLF_KING.value,
            RoleType.LONE_WOLF.value,
            RoleType.SACRIFICE.value,
            RoleType.ASSASSIN_WOLF.value,
            RoleType.NIGHTMARE.value,
            RoleType.WHITE_WOLF_KING.value,
            RoleType.TRICKSTER.value,
        ):
            return f"{opening}我这边是好人视角，先听后置位，别急着出人。"
        if role in (RoleType.WITCH.value, RoleType.OTHERWORLD_WITCH.value):
            return f"{opening}我是女巫，药水情况先不细说，看今天的票型再决定跳不跳。"
        if role != RoleType.VILLAGER.value:
            return f"{opening}我是神职位，信息有限，重点听预言家和今天的票型。"
        return f"{opening}我是村民，信息有限，重点听预言家和警长的归票。"


SYSTEM_PROMPT = (
    "你是一名资深狼人杀玩家。请根据给出的身份、局势和行动要求，"
    "只输出严格 JSON，不要输出任何额外解释。狼人阵营要隐藏身份并互相配合，"
    "好人阵营要诚实推理找出狼人。发言要有个性、避免模板化套话，"
    "不要机械复读其他玩家的观点，同时保持逻辑严谨，不做无依据的断言。"
)

ACTION_LABELS = {
    "guard": "选择今晚守护的玩家（不能连续两晚守同一人，可空守）",
    "wolf": "选择狼队行动：狼刀或仪式，并和狼队友交流",
    "witch": "决定是否用药（同一晚只能使用一瓶，解药只能救今晚被刀的玩家）",
    "seer": "选择今晚查验的玩家",
    "nightmare": "选择施放梦魇的目标（非首夜限一次，目标当夜技能失效）",
    "watchman": "决定是否发动止钟（限一次）",
    "trickster": "选择仪式夜标记的假刀目标",
    "fortune": "选择两名其他玩家占卜当前阵营是否相同（限一次）",
    "spy": "选择今晚观察的玩家，得知其被几种技能选中",
    "medium": "决定是否通灵查看当前钟鸣层数（限一次）",
    "lone_peek": "选择窥视目标（限一次，窥到狼人钟鸣+1）",
    "assassin_silent": "决定是否发动无声狩猎（非首夜限一次）",
    "assassin_peek": "决定是否感知当前钟鸣层数（限一次）",
    "judge": "决定是否发动审判（限一次）",
    "wwk": "决定是否自爆并带走一名玩家",
    "sacrifice": "选择祭品被放逐时带走的目标",
    "sheriff_run": "决定是否上警竞选警长",
    "speech": "发表你的看法、站边与理由",
    "sheriff_vote": "投出你支持的警上玩家",
    "vote": "投出你要放逐的玩家",
    "shoot": "选择开枪带走的人（可以不开枪）",
    "transfer": "选择警徽移交对象（可以撕警徽）",
}

ACTION_SCHEMAS = {
    "guard": {"target": "整数或 null，要守护的玩家号"},
    "wolf": {
        "mode": "kill 狼刀 / ritual 仪式",
        "target": "整数或 null（kill 时为目标号，ritual 时为 null）",
        "message": "字符串，和狼队友交流的短发言",
    },
    "witch": {"use": "antidote 使用解药 / poison 使用毒药 / none 不用药", "target": "整数或 null"},
    "seer": {"target": "整数，要查验的玩家号"},
    "nightmare": {"target": "整数或 null，施放梦魇的目标"},
    "watchman": {"use": "true 发动止钟 / false 不发动"},
    "trickster": {"target": "整数或 null，假刀标记目标"},
    "fortune": {"target_a": "整数", "target_b": "整数"},
    "spy": {"target": "整数或 null，观察目标"},
    "medium": {"use": "true 通灵 / false 不使用"},
    "lone_peek": {"target": "整数或 null，窥视目标"},
    "assassin_silent": {"use": "true 发动 / false 不发动"},
    "assassin_peek": {"use": "true 感知 / false 不感知"},
    "judge": {"use": "true 审判 / false 不审判", "target": "整数或 null"},
    "wwk": {"use": "true 自爆 / false 不自爆", "target": "整数或 null"},
    "sacrifice": {"target": "整数或 null，带走目标"},
    "sheriff_run": {"run": "true 上警 / false 不上警"},
    "speech": {"content": "字符串，你的发言内容"},
    "sheriff_vote": {"target": "整数或 null，投票给哪个警上玩家"},
    "vote": {"target": "整数或 null，投票放逐谁"},
    "shoot": {"target": "整数或 null，开枪带走谁"},
    "transfer": {"target": "整数或 null，把警徽移交给谁"},
}

FOG_ROLE_STRATEGY = {
    "异界预言家": "每晚查验具体身份；孤狼会伪装成一张本局不在场的好人身份（例如守卫），所以验到好人身份不能直接排除孤狼，遇到身份重复或角色数对不上时要警觉。拿到查验后要尽早公开跳预言家报信息：查杀直接归票，金水用来圈狼坑；本版型没有警长，你跳出来就是好人主心骨，藏着只会让好人失去方向。被质疑时用查验链和归票逻辑自证，不要因为怕被刀而放弃信息优势。",
    "异界女巫": "三瓶药，每次使用时任选解药或毒药，不能连续两晚用同一种药，也不能自救；救到狼人或毒到好人会失去剩余药水。解药只救确认的关键好人，毒药用来打确认的狼；若某晚被规则拒绝，就换一种药或空过，不要重复无效操作。",
    "守卫": "守护预言家、圣骑士、女巫等关键位；不能连续两晚守同一人；首夜空守可避免同守同救。",
    "猎人": "除毒药外一切出局均可开枪，含放逐、祭品带走、白狼王带走；若当夜被梦魇封印且夜间被狼刀，则不能开枪。",
    "审判官": "整局限一次：审判狼人→其立即出局且无法发动技能、钟鸣-1、当天结束；审判好人→你自己出局。只在预言家/守墓人等高置信信息指向某人是狼，或必须拆祭品/白狼王技能时发动，别浪费在低置信目标上。",
    "守夜人": "止钟限一次：狼队仪式夜使用可取消仪式并钟鸣-1；若当夜自己被狼刀选中则止钟失败且钟鸣+1。用于狼可能敲钟的关键夜晚。",
    "占卜师": "限一次：比较两人当前被判定阵营是否相同，孤狼伪装成好人会被计入；结果要转化为票型依据。",
    "密探": "每晚观察一人，得知其被几种技能选中；白天结合死讯推断谁被刀、被守、被救或被诡术假刀标记。",
    "圣骑士": "存活时钟鸣无法达到4，是狼仪式路线的封印；藏好身份，让守卫和女巫保护，别轻易自曝。",
    "灵媒": "限一次通灵查看当前钟鸣层数，用于判断局势和是否该让审判官/守夜人拆钟。",
    "守墓人": "每晚得知昨日被放逐者是好人或狼人；验到狼人后失去技能，验到狼的那次信息要立刻转化为归票依据。",
    "白痴": "首次被票翻牌存活并可继续投票；注意被祭品带走不属于投票出局，白痴不发动。",
    "孤狼": "不与狼队见面，预言家和守墓人验你为好人或「不在场神牌」；其余狼出局后继承狼刀；窥视到狼人钟鸣+1。白天当好深水，必要时可假跳神职带票，但别暴露「不在场神牌」线索。",
    "祭品": "被投票出局时带走一名存活玩家并钟鸣+1；优先带走预言家、圣骑士等关键好人；注意审判官能封掉你的技能，躲着审判。",
    "刺客狼": "非首夜限一次静音刀，女巫不可见不可救，适合杀女巫/圣骑士/预言家；限一次感知钟鸣层数，用于决定是否转入钟胜路线。",
    "梦魇": "非首夜限一次：目标当夜发动或触发的技能全部失效；猎人被夜刀被封印则不能开枪，但被封印后若白天被放逐仍可开枪；狼刀与诡术假刀不受影响。",
    "白狼王": "白天自爆带走一人并立即入夜；与审判官并列先手，先发动者生效；别带猎人，猎人被带走仍可开枪。",
    "诡术师": "仪式夜可标记一名假刀目标，骗女巫解药并污染密探计数。",
}

FOG_RULES_QUICKREF = [
    "梦魇封印只持续当夜：被封印者次夜技能恢复；猎人被封印当夜遭夜刀或毒杀不能开枪，白天被放逐或被带走仍可开枪",
    "钟鸣初始 0、上限 4：钟到 3 公开提示，到 4 白天结束时狼人获胜；圣骑士存活时钟鸣最多 3；钟层对所有人隐藏，灵媒与刺客狼各可查看一次",
    "祭品被投票出局时带走一人并钟 +1；祭品与白狼王不会同时出现",
    "审判官整局限一次：审判狼人则其立即出局且无法发动技能、钟 -1、当天结束；审判好人则审判官自己出局",
    "女巫三瓶药每次使用时任选解药或毒药，不能连续两晚用同一种药，不能自救；救到狼人或毒到好人会失去剩余药水",
    "同守同救死亡成立（守卫与解药同时选中同一被刀玩家）；守卫可自守但只免疫夜间狼刀",
    "首日天亮先上警竞选警长，再公布死讯；警长投票权重 1.5，死亡后移交警徽",
]


def parse_json_decision(text: str) -> Optional[dict]:
    """从模型输出中提取 JSON。"""
    text = (text or "").strip()
    if not text:
        return None
    fence = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except Exception:
        pass
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else None
        except Exception:
            return None
    return None


def validate_decision(action: str, decision: dict, ctx: dict) -> bool:
    """校验模型输出是否符合当前行动格式。"""
    if not isinstance(decision, dict):
        return False
    alive = set(ctx.get("alive", []))
    if action == "wolf":
        mode = decision.get("mode", "kill")
        if mode not in ("kill", "ritual"):
            return False
        if mode == "kill":
            target = decision.get("target")
            if not isinstance(target, int) or target not in alive:
                return False
            teammates = set(ctx.get("known", {}).get("teammates", []))
            if target in teammates:
                return False
        if not isinstance(decision.get("message"), str):
            decision["message"] = ""
        return True
    if action in (
        "guard",
        "seer",
        "sheriff_vote",
        "vote",
        "shoot",
        "transfer",
        "nightmare",
        "trickster",
        "spy",
        "lone_peek",
        "sacrifice",
    ):
        target = decision.get("target")
        if target is None:
            return True
        return isinstance(target, int) and target in alive
    if action in ("watchman", "medium", "assassin_silent", "assassin_peek"):
        return isinstance(decision.get("use"), bool)
    if action == "fortune":
        a = decision.get("target_a")
        b = decision.get("target_b")
        if not isinstance(a, int) or not isinstance(b, int):
            return False
        if a not in alive or b not in alive or a == b:
            return False
        return True
    if action in ("judge", "wwk"):
        if not isinstance(decision.get("use"), bool):
            return False
        target = decision.get("target")
        if decision.get("use") is False:
            return True
        return isinstance(target, int) and target in alive
    if action == "witch":
        use = decision.get("use")
        if use not in ("antidote", "poison", "none"):
            return False
        target = decision.get("target")
        if use == "none":
            return True
        return isinstance(target, int) and target in alive
    if action == "sheriff_run":
        return isinstance(decision.get("run"), bool)
    if action == "speech":
        if not isinstance(decision.get("content"), str):
            decision["content"] = ""
        return True
    return False


def build_action_prompt(
    player: Player,
    action: str,
    ctx: dict,
    persona: Optional[dict] = None,
) -> str:
    """构造单个行动的中文 prompt。"""
    lines = [
        f"你扮演 {player.name}（{player.role.value}，{player.camp.value}）。",
        f"当前：第 {ctx['round']} 轮，阶段：{ctx['phase_label']}。",
        f"存活玩家：{'、'.join(f'{i}号' for i in ctx['alive'])}。",
        f"警长：{ctx['sheriff_id']}号（无警长则为 null）。",
        f"你的已知信息：{json.dumps(ctx['known'], ensure_ascii=False)}",
    ]
    if ctx.get("wolf_target"):
        lines.append(f"女巫视角：今晚狼人刀的是 {ctx['wolf_target']}号。")
    if ctx.get("candidates"):
        lines.append(f"警上候选：{'、'.join(f'{i}号' for i in ctx['candidates'])}。")
    if ctx.get("wolf_messages"):
        lines.append("狼队友发言：" + "；".join(f"{m['from']}号：{m['text']}" for m in ctx["wolf_messages"]))
    if ctx.get("events"):
        lines.append("近期局势：" + "；".join(e["description"] for e in ctx["events"]))
    if ctx.get("speeches"):
        lines.append("近期发言：" + "；".join(f"{s['player_id']}号：{s['content']}" for s in ctx["speeches"]))
    if persona:
        lines.append(
            f"你的个人风格：{persona['name']}。{persona['style']}。{persona['focus']}。"
        )
        if action == "speech":
            lines.append(
                f"发言要求：目标长度{persona['length']}；"
                "避免固定开场白和万能套话，不机械重复别人观点，"
                "表达要像同一个玩家在不同局势下的自然发挥，同时保持推理严谨。"
            )
    if ctx.get("board") == "fog_bell_12":
        hint = FOG_ROLE_STRATEGY.get(player.role.value)
        if hint:
            lines.append(f"版型策略：{hint}")
    if ctx.get("board") == "fog_bell_12" and player.camp.value == "狼人阵营":
        lines.append(
            "狼队注意：每个夜晚你都在狼刀与仪式之间做选择——狼刀拆掉一个好人，"
            "仪式把钟声推进一步。钟鸣不是败局求生的备选，也不是必须推进的主线，"
            "而是与狼刀并行的第二条压力通道，两者的价值随局势流动。"
            "关键目标明确（预言家、圣骑士、女巫、猎人）或钟还早时优先狼刀；"
            "刀人收益低、节奏被好人压住、钟已接近 3、或圣骑士已死时，"
            "用仪式抢钟可能比杀一个边缘好人更赚。可以连敲几夜，也可以敲一夜刀一夜，"
            "按当晚最优解切换。注意你只知道本方仪式次数，不知道精确钟层；"
            "圣骑士存活时钟鸣最多 3，钟到 3 会公开提示，之后好人会集中拆钟；"
            "守夜人可能用止钟抵消仪式（若他当夜被刀则止钟失败且钟 +1）；"
            "仪式夜诡术师能标记假刀目标骗女巫解药。发言中不要暴露你对钟层的猜测。"
        )
    if ctx.get("board") == "fog_bell_12" and player.camp.value == "好人阵营":
        lines.append(
            "好人注意：放逐是白天最重要的一刀。投票前先核对票型与身份链："
            "谁在带节奏推人、谁投过谁、预言家金水/查杀与神职身份是否自洽。"
            "连续放逐错人（尤其猎人、守卫、预言家等强神）会让狼队直接获胜；"
            "归票要跟着明确信息走，不要被情绪和状态分析带偏，宁可空过也别盲从大票。"
        )
    if ctx.get("board") == "fog_bell_12":
        lines.append("版型规则速查：" + "；".join(FOG_RULES_QUICKREF))
    lines.append(f"本次行动：{ACTION_LABELS[action]}")
    lines.append(f"输出格式（JSON）：{json.dumps(ACTION_SCHEMAS[action], ensure_ascii=False)}")
    return "\n".join(lines)


class LLMAgent(Agent):
    """OpenAI 兼容 API 驱动，可接 DeepSeek / OpenAI / 本地服务。"""

    def __init__(
        self,
        player: Player,
        config: Any,
        rng: random.Random,
        persona: Optional[dict] = None,
    ):
        self.player = player
        self.config = config
        self.rng = rng
        self.persona = persona
        self._fallback = RandomAgent(player, rng, persona)
        self.system_prompt = SYSTEM_PROMPT
        if persona:
            self.system_prompt += (
                f"\n你的角色风格：{persona['name']}。{persona['style']}。{persona['focus']}。"
            )
        self._client = None
        try:
            from openai import OpenAI

            self._client = OpenAI(api_key=config.api_key, base_url=config.api_base)
        except Exception:
            self._client = None

    def decide(self, action: str, ctx: dict) -> dict:
        if self._client is None or not self.config.api_key:
            return self._fallback.decide(action, ctx)
        prompt = build_action_prompt(self.player, action, ctx, self.persona)
        for _attempt in range(self.config.retry_limit):
            try:
                kwargs: dict[str, Any] = {
                    "model": self.config.model,
                    "temperature": self.config.temperature,
                    "max_tokens": self.config.max_tokens,
                    "messages": [
                        {"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                }
                if self.config.reasoning_effort:
                    kwargs["reasoning_effort"] = self.config.reasoning_effort
                try:
                    response = self._client.chat.completions.create(**kwargs, response_format={"type": "json_object"})
                except Exception:
                    response = self._client.chat.completions.create(**kwargs)
                text = (response.choices[0].message.content or "").strip()
                decision = parse_json_decision(text)
                if decision is not None and validate_decision(action, decision, ctx):
                    return decision
            except Exception:
                continue
        return self._fallback.decide(action, ctx)
