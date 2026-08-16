"""角色、阵营、板子配置与玩家数据。"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Camp(str, Enum):
    GOOD = "好人阵营"
    WOLF = "狼人阵营"


class RoleType(str, Enum):
    # 常规板子
    WEREWOLF = "狼人"
    WOLF_KING = "狼王"
    VILLAGER = "村民"
    SEER = "预言家"
    WITCH = "女巫"
    HUNTER = "猎人"
    GUARD = "守卫"
    # 雾隐钟鸣 · 好人
    OTHERWORLD_SEER = "异界预言家"
    OTHERWORLD_WITCH = "异界女巫"
    JUDGE = "审判官"
    WATCHMAN = "守夜人"
    FORTUNE_TELLER = "占卜师"
    SPY = "密探"
    PALADIN = "圣骑士"
    MEDIUM = "灵媒"
    GRAVEDIGGER = "守墓人"
    IDIOT = "白痴"
    # 雾隐钟鸣 · 狼人
    LONE_WOLF = "孤狼"
    SACRIFICE = "祭品"
    ASSASSIN_WOLF = "刺客狼"
    NIGHTMARE = "梦魇"
    WHITE_WOLF_KING = "白狼王"
    TRICKSTER = "诡术师"


CAMPS = {
    RoleType.WEREWOLF: Camp.WOLF,
    RoleType.WOLF_KING: Camp.WOLF,
    RoleType.VILLAGER: Camp.GOOD,
    RoleType.SEER: Camp.GOOD,
    RoleType.WITCH: Camp.GOOD,
    RoleType.HUNTER: Camp.GOOD,
    RoleType.GUARD: Camp.GOOD,
    RoleType.OTHERWORLD_SEER: Camp.GOOD,
    RoleType.OTHERWORLD_WITCH: Camp.GOOD,
    RoleType.JUDGE: Camp.GOOD,
    RoleType.WATCHMAN: Camp.GOOD,
    RoleType.FORTUNE_TELLER: Camp.GOOD,
    RoleType.SPY: Camp.GOOD,
    RoleType.PALADIN: Camp.GOOD,
    RoleType.MEDIUM: Camp.GOOD,
    RoleType.GRAVEDIGGER: Camp.GOOD,
    RoleType.IDIOT: Camp.GOOD,
    RoleType.LONE_WOLF: Camp.WOLF,
    RoleType.SACRIFICE: Camp.WOLF,
    RoleType.ASSASSIN_WOLF: Camp.WOLF,
    RoleType.NIGHTMARE: Camp.WOLF,
    RoleType.WHITE_WOLF_KING: Camp.WOLF,
    RoleType.TRICKSTER: Camp.WOLF,
}


ROLE_ABILITIES = {
    RoleType.WEREWOLF: ["每晚与狼队私聊并选刀", "知道所有狼人队友的身份"],
    RoleType.WOLF_KING: ["每晚参与选刀", "被放逐时可开枪带走一名玩家", "被毒或自爆不能开枪"],
    RoleType.VILLAGER: ["无特殊能力，靠发言与投票推理"],
    RoleType.SEER: ["每晚查验一名玩家的阵营", "首日应上警报查验"],
    RoleType.WITCH: ["一瓶解药与一瓶毒药，各一次", "同一晚只能使用一瓶", "首夜可自救，同守同救会失效"],
    RoleType.HUNTER: ["被放逐或被狼刀时可开枪", "被毒或互带不能开枪"],
    RoleType.GUARD: ["每晚守护一名玩家免于狼刀", "不能连续两晚守同一人", "首夜空守可避免同守同救"],
    RoleType.OTHERWORLD_SEER: ["每晚查验一名玩家的具体身份", "孤狼显示为不在场神牌"],
    RoleType.OTHERWORLD_WITCH: ["三瓶药，药效使用时任选", "不能连续两晚用同一种药", "不能自救"],
    RoleType.JUDGE: ["整局限一次，白天审判一名存活玩家", "命中狼人则其立即出局且无法发动技能，钟鸣-1"],
    RoleType.WATCHMAN: ["限一次止钟，可抵消一次仪式", "止钟当夜被狼刀则技能失效且钟鸣+1"],
    RoleType.FORTUNE_TELLER: ["限一次，夜间占卜两名玩家当前阵营是否相同", "孤狼伪装成好人"],
    RoleType.SPY: ["每晚观察一名玩家，得知其被几种技能选中"],
    RoleType.PALADIN: ["存活时钟鸣无法达到4", "开局全场知晓圣骑士是否在场"],
    RoleType.MEDIUM: ["限一次，夜间通灵得知当前钟鸣层数", "夜晚倒数第二个行动，仅早于预言家"],
    RoleType.GRAVEDIGGER: ["每晚得知上一白天被放逐者是好人或狼人", "得知狼人后失去技能"],
    RoleType.IDIOT: ["首次被票不会出局", "翻牌后仍可参与投票"],
    RoleType.LONE_WOLF: ["不与狼队见面，验为好人或不在场神牌", "其余狼出局后继承狼刀", "限一次窥视身份，窥到狼人钟鸣+1"],
    RoleType.SACRIFICE: ["被投票出局时带走一名存活玩家并钟鸣+1"],
    RoleType.ASSASSIN_WOLF: ["非首夜限一次无声狩猎，女巫不可见不可救", "限一次感知当前钟鸣层数"],
    RoleType.NIGHTMARE: ["非首夜限一次，选择一名玩家当夜技能全部失效"],
    RoleType.WHITE_WOLF_KING: ["白天可自爆并带走一名存活玩家", "随后立即进入黑夜"],
    RoleType.TRICKSTER: ["仪式夜可标记一名假刀目标", "女巫与密探会误以为其被狼刀"],
}


BOARDS = {
    "wolf_king_12": [
        RoleType.WEREWOLF, RoleType.WEREWOLF, RoleType.WEREWOLF,
        RoleType.WOLF_KING,
        RoleType.VILLAGER, RoleType.VILLAGER, RoleType.VILLAGER, RoleType.VILLAGER,
        RoleType.SEER, RoleType.WITCH, RoleType.HUNTER, RoleType.GUARD,
    ],
}

BOARD_NAMES = ["wolf_king_12", "fog_bell_12"]

GOOD_POOL_FOG_BELL = [
    RoleType.OTHERWORLD_SEER,
    RoleType.OTHERWORLD_WITCH,
    RoleType.GUARD,
    RoleType.HUNTER,
    RoleType.JUDGE,
    RoleType.WATCHMAN,
    RoleType.FORTUNE_TELLER,
    RoleType.SPY,
    RoleType.PALADIN,
    RoleType.MEDIUM,
    RoleType.GRAVEDIGGER,
    RoleType.IDIOT,
]

WOLF_POOL_FOG_BELL = [
    RoleType.LONE_WOLF,
    RoleType.SACRIFICE,
    RoleType.ASSASSIN_WOLF,
    RoleType.NIGHTMARE,
    RoleType.WHITE_WOLF_KING,
    RoleType.TRICKSTER,
]


@dataclass
class Player:
    id: int
    role: RoleType
    camp: Camp
    alive: bool = True
    has_antidote: bool = True
    has_poison: bool = True
    can_shoot: bool = True
    is_sheriff: bool = False
    revealed: bool = False
    last_guarded: Optional[int] = None
    checked: set[int] = field(default_factory=set)
    wolf_teammates: list[int] = field(default_factory=list)
    persona: str = ""
    # 雾隐钟鸣状态
    potions_left: int = 0
    last_potion: Optional[str] = None
    stop_used: bool = False
    judge_used: bool = False
    medium_used: bool = False
    fortune_used: bool = False
    gravedigger_active: bool = True
    nightmare_used: bool = False
    silent_used: bool = False
    bell_peek_used: bool = False
    lone_peek_used: bool = False
    flipped: bool = False
    disguise: Optional[str] = None
    known_bell: Optional[int] = None

    @property
    def name(self) -> str:
        return f"{self.id}号"

    def __repr__(self) -> str:
        return f"Player({self.id}号, {self.role.value})"


def get_board_roles(board: str) -> list[RoleType]:
    """获取静态板子的角色列表（副本）。"""
    try:
        roles = BOARDS[board]
    except KeyError:
        raise ValueError(f"未知板子：{board}，可选 {BOARD_NAMES}")
    return list(roles)


def setup_board(board: str, rng: Optional[random.Random] = None) -> tuple[list[RoleType], dict]:
    """返回板子角色列表与板子配置；雾隐钟鸣按 12 选 8 + 6 选 4 动态生成。"""
    if board != "fog_bell_12":
        return get_board_roles(board), {}
    rng = rng or random
    good_pool = list(GOOD_POOL_FOG_BELL)
    other_goods = [r for r in good_pool if r != RoleType.OTHERWORLD_SEER]
    in_play_good = [RoleType.OTHERWORLD_SEER] + rng.sample(other_goods, 7)
    while True:
        in_play_wolf = rng.sample(list(WOLF_POOL_FOG_BELL), 4)
        # 补丁：祭品与白狼王不同时出现
        if not (
            RoleType.SACRIFICE in in_play_wolf
            and RoleType.WHITE_WOLF_KING in in_play_wolf
        ):
            break
    absent_good = [r for r in good_pool if r not in in_play_good]
    absent_wolf = [r for r in WOLF_POOL_FOG_BELL if r not in in_play_wolf]
    knowable = [r for r in absent_good if r != RoleType.PALADIN]
    wolves_known_absent = rng.sample(knowable, min(2, len(knowable)))
    lone_wolf_disguise = None
    if RoleType.LONE_WOLF in in_play_wolf:
        lone_wolf_disguise = rng.choice(absent_good)
    config = {
        "in_play_roles": [r.value for r in in_play_good + in_play_wolf],
        "absent_good_roles": [r.value for r in absent_good],
        "absent_wolf_roles": [r.value for r in absent_wolf],
        "wolves_known_absent": [r.value for r in wolves_known_absent],
        "paladin_in_play": RoleType.PALADIN in in_play_good,
        "lone_wolf_disguise": lone_wolf_disguise.value if lone_wolf_disguise else None,
    }
    return in_play_good + in_play_wolf, config


def create_players(roles: list[RoleType], rng: Optional[random.Random] = None) -> list[Player]:
    """按角色列表创建玩家并随机洗牌分配座位。"""
    rng = rng or random
    shuffled = list(roles)
    rng.shuffle(shuffled)
    return [Player(id=i, role=role, camp=CAMPS[role]) for i, role in enumerate(shuffled, start=1)]
