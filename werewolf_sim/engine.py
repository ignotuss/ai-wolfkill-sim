"""狼人杀游戏引擎。

显式阶段状态机：每次调用 step() 只推进一个阶段，
方便网页端逐步推进，也方便批量模拟。
"""

from __future__ import annotations

import random
from typing import Any, Callable, Optional

from .rules import Camp, RoleType, Player, create_players, setup_board
from .state import GameEvent

PHASE_NIGHT_NIGHTMARE = "night_nightmare"
PHASE_NIGHT_GUARD = "night_guard"
PHASE_NIGHT_WATCHMAN = "night_watchman"
PHASE_NIGHT_WOLF = "night_wolf"
PHASE_NIGHT_WITCH = "night_witch"
PHASE_NIGHT_FORTUNE = "night_fortune"
PHASE_NIGHT_GRAVEDIGGER = "night_gravedigger"
PHASE_NIGHT_LONE_WOLF = "night_lone_wolf"
PHASE_NIGHT_PEEK = "night_peek"
PHASE_NIGHT_SEER = "night_seer"
PHASE_NIGHT_SPY = "night_spy"
PHASE_SHERIFF_RUN = "sheriff_run"
PHASE_SHERIFF_SPEECH = "sheriff_speech"
PHASE_SHERIFF_VOTE = "sheriff_vote"
PHASE_DAY_ANNOUNCE = "day_announce"
PHASE_DAY_JUDGE_WWK = "day_judge_wwk"
PHASE_SHOOT = "shoot"
PHASE_TRANSFER = "transfer"
PHASE_DAY_SPEECH = "day_speech"
PHASE_DAY_VOTE = "day_vote"
PHASE_GAME_OVER = "game_over"

PHASE_LABELS = {
    PHASE_NIGHT_NIGHTMARE: "夜间 · 梦魇",
    PHASE_NIGHT_GUARD: "夜间 · 守卫守人",
    PHASE_NIGHT_WATCHMAN: "夜间 · 守夜人止钟",
    PHASE_NIGHT_WOLF: "夜间 · 狼人行动",
    PHASE_NIGHT_WITCH: "夜间 · 女巫用药",
    PHASE_NIGHT_FORTUNE: "夜间 · 占卜师占卜",
    PHASE_NIGHT_GRAVEDIGGER: "夜间 · 守墓人查墓",
    PHASE_NIGHT_LONE_WOLF: "夜间 · 孤狼窥视",
    PHASE_NIGHT_PEEK: "夜间 · 灵媒/刺客查钟",
    PHASE_NIGHT_SEER: "夜间 · 预言家查验",
    PHASE_NIGHT_SPY: "夜间 · 密探观察",
    PHASE_SHERIFF_RUN: "白天 · 上警报名",
    PHASE_SHERIFF_SPEECH: "白天 · 警上发言",
    PHASE_SHERIFF_VOTE: "白天 · 警下投票",
    PHASE_DAY_ANNOUNCE: "白天 · 公布死讯",
    PHASE_DAY_JUDGE_WWK: "白天 · 审判/自爆窗口",
    PHASE_SHOOT: "白天 · 开枪",
    PHASE_TRANSFER: "白天 · 移交警徽",
    PHASE_DAY_SPEECH: "白天 · 自由发言",
    PHASE_DAY_VOTE: "白天 · 投票放逐",
    PHASE_GAME_OVER: "游戏结束",
}

AgentFactory = Callable[[Player], Any]


class GameEngine:
    """一局游戏的完整状态与规则。"""

    def __init__(
        self,
        agent_factory: AgentFactory,
        board: str = "wolf_king_12",
        max_rounds: int = 30,
        seed: Optional[int] = None,
    ):
        self.rng = random.Random(seed)
        self.board = board
        self.max_rounds = max_rounds
        self.game_id = "local"
        roles, self.board_config = setup_board(board, self.rng)
        self.players = create_players(roles, self.rng)
        self.agents = {p.id: agent_factory(p) for p in self.players}
        team_wolves = [
            q.id for q in self.players
            if q.camp == Camp.WOLF and q.role != RoleType.LONE_WOLF
        ]
        for p in self.players:
            if p.role == RoleType.LONE_WOLF:
                p.wolf_teammates = []
            elif p.camp == Camp.WOLF:
                p.wolf_teammates = [q for q in team_wolves if q != p.id]
        for p in self.players:
            if self._fog() and p.role == RoleType.OTHERWORLD_WITCH:
                p.potions_left = 3
            if p.role == RoleType.LONE_WOLF and self.board_config.get("lone_wolf_disguise"):
                p.disguise = self.board_config["lone_wolf_disguise"]

        self.sheriff_enabled = True
        self.round = 1
        self.phase = PHASE_NIGHT_NIGHTMARE if self._fog() else PHASE_NIGHT_GUARD
        self.events: list[GameEvent] = []
        self.speeches: list[dict] = []
        self.votes: dict[int, float] = {}
        self.sheriff_id: Optional[int] = None
        self.winner: Optional[str] = None
        self.winner_cause: Optional[str] = None
        self.over = False

        self.bell = 0
        self.bell_three_pending = False
        self.bell_announced_3 = False
        self.bell_four_pending = False
        self.ritual_attempts = 0
        self._last_exiled: Optional[int] = None

        self._night: dict[str, Any] = {}
        self._pending_shooter: Optional[int] = None
        self._speech_order: list[int] = []
        self._speech_index = 0
        self._candidates: list[int] = []
        self._candidate_index = 0
        self._badge_owner_at_death: Optional[int] = None
        self._from_vote = False
        self._judge_wwk_done = False
        self._day_ended_by_wwk = False

        self._log("身份分配完成，游戏开始")
        if self._fog():
            self._log(
                f"圣骑士{'在场' if self.board_config.get('paladin_in_play') else '不在场'}"
            )
            if self.board_config.get("wolves_known_absent"):
                self._log(
                    "狼人得知不在场身份：" + "、".join(self.board_config["wolves_known_absent"]),
                    visibility="wolf_team",
                )

    # ---------- 基础工具 ----------

    def _fog(self) -> bool:
        return self.board == "fog_bell_12"

    def _alive(self) -> list[Player]:
        return [p for p in self.players if p.alive]

    def _alive_ids(self) -> list[int]:
        return [p.id for p in self._alive()]

    def _alive_wolves(self) -> list[Player]:
        return [p for p in self._alive() if p.camp == Camp.WOLF]

    def _night_actors(self) -> list[Player]:
        """狼队夜间行动者：孤狼在场时先由狼队行动，仅剩孤狼时由孤狼继承狼刀。"""
        wolves = self._alive_wolves()
        team = [p for p in wolves if p.role != RoleType.LONE_WOLF]
        return team or wolves

    def _alive_role(self, *roles: RoleType) -> list[Player]:
        return [p for p in self._alive() if p.role in roles]

    def _paladin_alive(self) -> bool:
        return any(p.role == RoleType.PALADIN for p in self._alive())

    def _sealed(self, pid: int) -> bool:
        """判断玩家本夜是否被梦魇封印。"""
        return self._night.get("nightmare") == pid

    def _player(self, pid: int) -> Player:
        return self.players[pid - 1]

    def _log(
        self,
        description: str,
        visibility: str = "public",
        actor_id: Optional[int] = None,
        target_id: Optional[int] = None,
        extra: Optional[dict] = None,
    ) -> None:
        self.events.append(
            GameEvent(
                round_num=self.round,
                phase=self.phase,
                description=description,
                actor_id=actor_id,
                target_id=target_id,
                visibility=visibility,
                extra=extra or {},
            )
        )

    def _record_speech(self, pid: int, content: str) -> None:
        self.speeches.append(
            {
                "round": self.round,
                "player_id": pid,
                "content": content,
                "persona": self._player(pid).persona,
            }
        )

    def _normalize_target(self, value: Any, allow_skip: bool = True) -> Optional[int]:
        if value is None:
            return None
        try:
            v = int(value)
        except (TypeError, ValueError):
            return None
        if v in self._alive_ids():
            return v
        return None

    # ---------- 对外接口 ----------

    def step(self) -> dict:
        """推进一个阶段并返回当前快照。"""
        if not self.over:
            handler = getattr(self, "_do_" + self.phase, None)
            if handler is not None:
                handler()
        return self.snapshot()

    def snapshot(self) -> dict:
        return {
            "game_id": self.game_id,
            "board": self.board,
            "round": self.round,
            "phase": self.phase,
            "phase_label": PHASE_LABELS.get(self.phase, self.phase),
            "over": self.over,
            "winner": self.winner,
            "winner_cause": self.winner_cause,
            "sheriff_id": self.sheriff_id,
            "bell": self.bell,
            "bell_public": self.bell_announced_3,
            "board_config": self.board_config,
            "players": [self._player_view(p) for p in self.players],
            "events": [self._event_view(e) for e in self.events],
            "speeches": self.speeches[-30:],
            "votes": self.votes,
        }

    def replay_dict(self, mode: str = "random", model: str = "", duration_ms: int = 0) -> dict:
        return {
            "meta": {
                "game_id": self.game_id,
                "board": self.board,
                "mode": mode,
                "model": model,
                "winner": self.winner,
                "winner_cause": self.winner_cause,
                "final_bell": self.bell,
                "rounds": self.round,
                "duration_ms": duration_ms,
                "board_config": self.board_config,
            },
            "players": [
                {
                    "id": p.id,
                    "role": p.role.value,
                    "camp": p.camp.value,
                    "persona": p.persona,
                    "disguise": p.disguise,
                }
                for p in self.players
            ],
            "events": [self._event_view(e) for e in self.events],
            "speeches": self.speeches,
        }

    @staticmethod
    def _player_view(p: Player) -> dict:
        return {
            "id": p.id,
            "name": p.name,
            "role": p.role.value,
            "camp": p.camp.value,
            "alive": p.alive,
            "sheriff": p.is_sheriff,
            "revealed": p.revealed,
            "has_antidote": p.has_antidote,
            "has_poison": p.has_poison,
            "can_shoot": p.can_shoot,
            "last_guarded": p.last_guarded,
            "persona": p.persona,
            "flags": {
                "potions_left": p.potions_left,
                "last_potion": p.last_potion,
                "stop_used": p.stop_used,
                "judge_used": p.judge_used,
                "medium_used": p.medium_used,
                "fortune_used": p.fortune_used,
                "gravedigger_active": p.gravedigger_active,
                "nightmare_used": p.nightmare_used,
                "silent_used": p.silent_used,
                "bell_peek_used": p.bell_peek_used,
                "lone_peek_used": p.lone_peek_used,
                "flipped": p.flipped,
                "known_bell": p.known_bell,
            },
        }

    @staticmethod
    def _event_view(e: GameEvent) -> dict:
        return {
            "round": e.round_num,
            "phase": e.phase,
            "description": e.description,
            "actor_id": e.actor_id,
            "target_id": e.target_id,
            "visibility": e.visibility,
            "extra": e.extra,
        }

    # ---------- 钟鸣 ----------

    def _bell_add(self, delta: int, cause: str) -> int:
        old = self.bell
        if delta > 0 and self._paladin_alive():
            new = min(3, self.bell + delta)
            if new == old:
                self._log(
                    f"钟鸣被圣骑士压制，仍为 {new}",
                    visibility="secret",
                    extra={"bell": new, "delta": 0, "cause": cause},
                )
                return 0
        else:
            new = min(4, max(0, self.bell + delta))
        self.bell = new
        if new >= 3 and not self.bell_announced_3:
            self.bell_three_pending = True
        if new >= 4:
            self.bell_four_pending = True
        else:
            self.bell_four_pending = False
        if new != old:
            self._log(
                f"钟鸣 {'+' if new > old else ''}{new - old}（当前 {new}）",
                visibility="secret",
                extra={"bell": new, "delta": new - old, "cause": cause},
            )
        return new - old

    def _resolve_night_bell(self) -> None:
        if self._night.get("ritual"):
            if self._night.get("stop"):
                self._bell_add(-1, "stop")
                self._log(
                    "守夜人止钟生效，仪式作废",
                    visibility="secret",
                    extra={"cause": "stop"},
                )
            else:
                self._bell_add(1, "ritual")
            return
        if self._night.get("stop") and self._night.get("wolf_target"):
            watchmen = [p for p in self.players if p.role == RoleType.WATCHMAN and p.stop_used]
            if watchmen and self._night["wolf_target"] == watchmen[0].id:
                self._bell_add(1, "watchman_fail")
                self._log(
                    "守夜人止钟被狼刀打断，钟鸣 +1",
                    visibility="secret",
                    extra={"cause": "watchman_fail"},
                )

    # ---------- 夜间阶段 ----------

    def _do_night_nightmare(self) -> None:
        if self._fog():
            nightmares = [
                p for p in self._alive()
                if p.role == RoleType.NIGHTMARE and not p.nightmare_used and self.round > 1
            ]
            if nightmares:
                nm = nightmares[0]
                act = self.agents[nm.id].decide("nightmare", self._context_for(nm.id, "nightmare"))
                target = self._normalize_target(act.get("target"))
                if target is not None and target != nm.id:
                    nm.nightmare_used = True
                    self._night["nightmare"] = target
                    self._log(
                        f"梦魇对 {target}号 施放梦魇",
                        visibility="wolf_team",
                        actor_id=nm.id,
                        target_id=target,
                    )
        self.phase = PHASE_NIGHT_GUARD

    def _do_night_guard(self) -> None:
        guards = self._alive_role(RoleType.GUARD)
        if guards:
            g = guards[0]
            if self._sealed(g.id):
                self._log(f"{g.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=g.id)
            else:
                act = self.agents[g.id].decide("guard", self._context_for(g.id, "guard"))
                target = self._normalize_target(act.get("target"))
                if target == g.last_guarded:
                    target = None
                if target is not None:
                    g.last_guarded = target
                self._night["guard"] = target
                if target:
                    self._log(
                        f"守卫选择守护 {target}号",
                        visibility="hidden",
                        actor_id=g.id,
                        target_id=target,
                    )
                else:
                    self._log("守卫选择空守", visibility="hidden", actor_id=g.id)
        self.phase = PHASE_NIGHT_WATCHMAN if self._fog() else PHASE_NIGHT_WOLF

    def _do_night_watchman(self) -> None:
        if self._fog():
            watchmen = [p for p in self._alive() if p.role == RoleType.WATCHMAN and not p.stop_used]
            if watchmen:
                w = watchmen[0]
                if self._sealed(w.id):
                    self._log(f"{w.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=w.id)
                else:
                    act = self.agents[w.id].decide("watchman", self._context_for(w.id, "watchman"))
                    if act.get("use"):
                        w.stop_used = True
                        self._night["stop"] = True
                        self._log(f"守夜人 {w.id}号 发动止钟", visibility="hidden", actor_id=w.id)
        self.phase = PHASE_NIGHT_WOLF

    def _do_night_wolf(self) -> None:
        wolves = self._night_actors()
        if not wolves:
            self.phase = PHASE_NIGHT_WITCH
            return
        wolf_ids = {w.id for w in wolves}
        good_ids = [p.id for p in self._alive() if p.camp == Camp.GOOD]
        proposals: dict[int, int] = {}
        ritual_votes = 0
        wolf_msgs: list[dict] = []
        for w in wolves:
            ctx = self._context_for(w.id, "wolf")
            ctx["wolf_messages"] = wolf_msgs
            act = self.agents[w.id].decide("wolf", ctx)
            mode = str(act.get("mode", "kill") or "kill").lower()
            target = self._normalize_target(act.get("target"), allow_skip=True)
            if mode == "ritual":
                ritual_votes += 1
            else:
                if target is None or target in wolf_ids:
                    target = self.rng.choice(good_ids) if good_ids else None
                if target:
                    proposals[target] = proposals.get(target, 0) + 1
            msg = str(act.get("message", "") or "").strip()
            if msg:
                wolf_msgs.append({"from": w.id, "text": msg})
                self._log(f"狼人 {w.id}号：{msg}", visibility="wolf_team", actor_id=w.id)
        kill_votes = len(wolves) - ritual_votes
        if ritual_votes == kill_votes:
            do_ritual = self.rng.random() < 0.5
        else:
            do_ritual = ritual_votes > kill_votes
        if do_ritual:
            self.ritual_attempts += 1
            self._night["ritual"] = True
            self._log("狼人阵营选择进行仪式", visibility="wolf_team")
            tricksters = self._alive_role(RoleType.TRICKSTER)
            if tricksters:
                t = tricksters[0]
                act = self.agents[t.id].decide("trickster", self._context_for(t.id, "trickster"))
                target = self._normalize_target(act.get("target"))
                if target is not None and target != t.id:
                    self._night["trickster_target"] = target
                    self._log(
                        f"诡术师将 {target}号 标记为假刀目标",
                        visibility="wolf_team",
                        actor_id=t.id,
                        target_id=target,
                    )
        else:
            if not proposals:
                self._night["wolf_target"] = None
                self._log("狼人阵营今晚放弃行动", visibility="wolf_team")
            else:
                best = max(proposals.values())
                top = [t for t, c in proposals.items() if c == best]
                target = self.rng.choice(top)
                self._night["wolf_target"] = target
                self._log(
                    f"狼人阵营决定击杀 {target}号",
                    visibility="wolf_team",
                    target_id=target,
                )
            assassins = [
                p for p in self._alive()
                if p.role == RoleType.ASSASSIN_WOLF and not p.silent_used and self.round > 1
            ]
            if assassins and self._night.get("wolf_target"):
                a = assassins[0]
                if self._sealed(a.id):
                    self._log(f"{a.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=a.id)
                else:
                    act = self.agents[a.id].decide(
                        "assassin_silent", self._context_for(a.id, "assassin_silent")
                    )
                    if act.get("use"):
                        a.silent_used = True
                        self._night["silent"] = True
                        self._log(
                            "刺客狼发动「无声狩猎」，本夜狼刀不可见不可救",
                            visibility="wolf_team",
                            actor_id=a.id,
                        )
        self._resolve_night_bell()
        self.phase = PHASE_NIGHT_WITCH

    def _do_night_witch(self) -> None:
        witches = self._alive_role(RoleType.WITCH, RoleType.OTHERWORLD_WITCH)
        if not witches:
            self.phase = self._next_night_phase(PHASE_NIGHT_WITCH)
            return
        witch = witches[0]
        if self._sealed(witch.id):
            self._log(f"{witch.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=witch.id)
            self.phase = self._next_night_phase(PHASE_NIGHT_WITCH)
            return
        wolf_target = self._night.get("wolf_target")
        visible = None
        if self._night.get("ritual") and self._night.get("trickster_target"):
            visible = self._night["trickster_target"]
        elif wolf_target and not self._night.get("silent"):
            visible = wolf_target
        ctx = self._context_for(witch.id, "witch")
        ctx["wolf_target"] = visible
        act = self.agents[witch.id].decide("witch", ctx)
        use = str(act.get("use", "none") or "none").lower()
        target = self._normalize_target(act.get("target"))
        if self._fog():
            self._witch_fog(witch, use, target, visible)
        else:
            if use == "antidote" and witch.has_antidote and wolf_target and target == wolf_target:
                if self.round == 1 or wolf_target != witch.id:
                    witch.has_antidote = False
                    self._night["antidote"] = wolf_target
                    self._log(
                        f"女巫使用解药救活 {wolf_target}号",
                        visibility="hidden",
                        actor_id=witch.id,
                        target_id=wolf_target,
                    )
                else:
                    self._log("女巫无法自救（非首夜）", visibility="hidden", actor_id=witch.id)
            elif use == "antidote" and witch.has_antidote:
                self._log("女巫未使用解药", visibility="hidden", actor_id=witch.id)
            if use == "poison" and witch.has_poison and not self._night.get("antidote"):
                if target and target != witch.id:
                    witch.has_poison = False
                    self._night["poison"] = target
                    self._log(
                        f"女巫使用毒药毒杀 {target}号",
                        visibility="hidden",
                        actor_id=witch.id,
                        target_id=target,
                    )
                else:
                    self._log("女巫未使用毒药", visibility="hidden", actor_id=witch.id)
        self.phase = self._next_night_phase(PHASE_NIGHT_WITCH)

    def _witch_fog(self, witch: Player, use: str, target: Optional[int], visible: Optional[int]) -> None:
        if use == "antidote":
            if witch.potions_left <= 0:
                self._log("女巫药水已用完", visibility="hidden", actor_id=witch.id)
                return
            if witch.last_potion == "antidote":
                self._log("女巫不能连续两晚使用解药", visibility="hidden", actor_id=witch.id)
                return
            if target == witch.id:
                self._log("女巫无法自救", visibility="hidden", actor_id=witch.id)
                return
            if not visible or target != visible:
                self._log("女巫未使用解药（没有可救的刀口）", visibility="hidden", actor_id=witch.id)
                return
            witch.potions_left -= 1
            witch.last_potion = "antidote"
            self._night["antidote"] = target
            if self._night.get("ritual"):
                self._night["antidote_fake"] = True
                self._log(
                    f"女巫以为 {target}号 被狼刀，使用解药（实为诡术假刀）",
                    visibility="hidden",
                    actor_id=witch.id,
                    target_id=target,
                )
            else:
                self._log(
                    f"女巫使用解药救活 {target}号",
                    visibility="hidden",
                    actor_id=witch.id,
                    target_id=target,
                )
            if not self._night.get("ritual") and self._player(target).camp == Camp.WOLF:
                witch.potions_left = 0
                self._log("女巫救到了狼人，剩余药水失效", visibility="hidden", actor_id=witch.id)
        elif use == "poison":
            if (
                witch.potions_left <= 0
                or witch.last_potion == "poison"
                or target is None
                or target == witch.id
            ):
                self._log("女巫未使用毒药", visibility="hidden", actor_id=witch.id)
                return
            witch.potions_left -= 1
            witch.last_potion = "poison"
            self._night["poison"] = target
            self._log(
                f"女巫使用毒药毒杀 {target}号",
                visibility="hidden",
                actor_id=witch.id,
                target_id=target,
            )
            if self._player(target).camp == Camp.GOOD:
                witch.potions_left = 0
                self._log("女巫毒到了好人，剩余药水失效", visibility="hidden", actor_id=witch.id)

    def _do_night_fortune(self) -> None:
        if self._fog():
            fs = [p for p in self._alive() if p.role == RoleType.FORTUNE_TELLER and not p.fortune_used]
            if fs:
                f = fs[0]
                if self._sealed(f.id):
                    self._log(f"{f.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=f.id)
                else:
                    act = self.agents[f.id].decide("fortune", self._context_for(f.id, "fortune"))
                    a = self._normalize_target(act.get("target_a"))
                    b = self._normalize_target(act.get("target_b"))
                    if a is not None and b is not None and a != b and f.id not in (a, b):
                        f.fortune_used = True
                        ca = Camp.GOOD if self._player(a).role == RoleType.LONE_WOLF else self._player(a).camp
                        cb = Camp.GOOD if self._player(b).role == RoleType.LONE_WOLF else self._player(b).camp
                        same = ca == cb
                        self._night["fortune"] = {"a": a, "b": b, "same": same}
                        self._log(
                            f"占卜师占卜 {a}号 与 {b}号：{'相同' if same else '不同'}",
                            visibility="hidden",
                            actor_id=f.id,
                        )
        self.phase = self._next_night_phase(PHASE_NIGHT_FORTUNE)

    def _do_night_gravedigger(self) -> None:
        if self._fog():
            gs = [p for p in self._alive() if p.role == RoleType.GRAVEDIGGER and p.gravedigger_active]
            if gs:
                g = gs[0]
                if self._sealed(g.id):
                    self._log(f"{g.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=g.id)
                else:
                    exiled = self._last_exiled
                    if exiled is None:
                        self._log("守墓人：暂无昨日放逐信息", visibility="hidden", actor_id=g.id)
                    else:
                        p = self._player(exiled)
                        is_wolf = p.camp == Camp.WOLF and p.role != RoleType.LONE_WOLF
                        if is_wolf:
                            g.gravedigger_active = False
                            self._log(
                                f"守墓人查得昨日被放逐的 {exiled}号 是狼人，失去技能",
                                visibility="hidden",
                                actor_id=g.id,
                                target_id=exiled,
                            )
                        else:
                            self._log(
                                f"守墓人查得昨日被放逐的 {exiled}号 是好人",
                                visibility="hidden",
                                actor_id=g.id,
                                target_id=exiled,
                            )
        self.phase = self._next_night_phase(PHASE_NIGHT_GRAVEDIGGER)

    def _do_night_lone_wolf(self) -> None:
        if self._fog():
            lws = [p for p in self._alive() if p.role == RoleType.LONE_WOLF and not p.lone_peek_used]
            if lws:
                lw = lws[0]
                if self._sealed(lw.id):
                    self._log(f"{lw.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=lw.id)
                else:
                    act = self.agents[lw.id].decide("lone_peek", self._context_for(lw.id, "lone_peek"))
                    target = self._normalize_target(act.get("target"))
                    if target is not None and target != lw.id:
                        lw.lone_peek_used = True
                        self._night["lone_peek_target"] = target
                        p = self._player(target)
                        if p.camp == Camp.WOLF:
                            self._bell_add(1, "lone_peek")
                            self._log(
                                f"孤狼窥视 {target}号：狼人，钟鸣 +1",
                                visibility="hidden",
                                actor_id=lw.id,
                                target_id=target,
                            )
                        else:
                            self._log(
                                f"孤狼窥视 {target}号：{p.role.value}",
                                visibility="hidden",
                                actor_id=lw.id,
                                target_id=target,
                            )
        self.phase = self._next_night_phase(PHASE_NIGHT_LONE_WOLF)

    def _do_night_peek(self) -> None:
        if self._fog():
            mediums = [p for p in self._alive() if p.role == RoleType.MEDIUM and not p.medium_used]
            if mediums:
                m = mediums[0]
                if self._sealed(m.id):
                    self._log(f"{m.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=m.id)
                else:
                    act = self.agents[m.id].decide("medium", self._context_for(m.id, "medium"))
                    if act.get("use"):
                        m.medium_used = True
                        m.known_bell = self.bell
                        self._log(f"灵媒通灵：当前钟鸣为 {self.bell} 层", visibility="hidden", actor_id=m.id)
            assassins = [
                p for p in self._alive()
                if p.role == RoleType.ASSASSIN_WOLF and not p.bell_peek_used
            ]
            if assassins:
                a = assassins[0]
                if self._sealed(a.id):
                    self._log(f"{a.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=a.id)
                else:
                    act = self.agents[a.id].decide("assassin_peek", self._context_for(a.id, "assassin_peek"))
                    if act.get("use"):
                        a.bell_peek_used = True
                        a.known_bell = self.bell
                        self._log(f"刺客狼感知钟鸣：当前 {self.bell} 层", visibility="hidden", actor_id=a.id)
        self.phase = self._next_night_phase(PHASE_NIGHT_PEEK)

    def _do_night_seer(self) -> None:
        seers = self._alive_role(RoleType.SEER, RoleType.OTHERWORLD_SEER)
        if seers:
            seer = seers[0]
            if self._sealed(seer.id):
                self._log(f"{seer.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=seer.id)
            else:
                act = self.agents[seer.id].decide("seer", self._context_for(seer.id, "seer"))
                target = self._normalize_target(act.get("target"))
                if target is None or target == seer.id:
                    choices = [p.id for p in self._alive() if p.id != seer.id]
                    target = self.rng.choice(choices) if choices else None
                if target:
                    if target in seer.checked:
                        self._log(
                            f"预言家复查 {target}号",
                            visibility="hidden",
                            actor_id=seer.id,
                            target_id=target,
                        )
                    else:
                        seer.checked.add(target)
                        p = self._player(target)
                        if seer.role == RoleType.OTHERWORLD_SEER:
                            if p.role == RoleType.LONE_WOLF:
                                result = p.disguise or "好人"
                                extra = {"disguise": p.disguise, "lone_wolf": True}
                            else:
                                result = p.role.value
                                extra = {}
                        else:
                            result = "狼人" if p.camp == Camp.WOLF else "好人"
                            extra = {}
                        self._log(
                            f"预言家查验 {target}号：{result}",
                            visibility="hidden",
                            actor_id=seer.id,
                            target_id=target,
                            extra=extra,
                        )
        self.phase = PHASE_NIGHT_SPY if self._fog() else (
            PHASE_SHERIFF_RUN if self.round == 1 else PHASE_DAY_ANNOUNCE
        )

    def _do_night_spy(self) -> None:
        if self._fog():
            spies = self._alive_role(RoleType.SPY)
            if spies:
                s = spies[0]
                if self._sealed(s.id):
                    self._log(f"{s.id}号被梦魇笼罩，本夜技能失效", visibility="hidden", actor_id=s.id)
                else:
                    act = self.agents[s.id].decide("spy", self._context_for(s.id, "spy"))
                    target = self._normalize_target(act.get("target"))
                    if target is not None and target != s.id:
                        skills: list[str] = []
                        if self._night.get("guard") == target:
                            skills.append("守护")
                        if self._night.get("antidote") == target:
                            skills.append("解药")
                        if self._night.get("poison") == target:
                            skills.append("毒药")
                        if self._night.get("wolf_target") == target:
                            skills.append("狼刀")
                        if self._night.get("trickster_target") == target:
                            skills.append("诡术假刀")
                        if self._night.get("lone_peek_target") == target:
                            skills.append("孤狼窥视")
                        self._log(
                            f"密探观察 {target}号：今晚被 {len(skills)} 种技能选中",
                            visibility="hidden",
                            actor_id=s.id,
                            target_id=target,
                            extra={"count": len(skills), "skills": skills},
                        )
        self.phase = PHASE_SHERIFF_RUN if self.round == 1 else PHASE_DAY_ANNOUNCE

    def _next_night_phase(self, current: str) -> str:
        if self._fog():
            return {
                PHASE_NIGHT_WITCH: PHASE_NIGHT_FORTUNE,
                PHASE_NIGHT_FORTUNE: PHASE_NIGHT_GRAVEDIGGER,
                PHASE_NIGHT_GRAVEDIGGER: PHASE_NIGHT_LONE_WOLF,
                PHASE_NIGHT_LONE_WOLF: PHASE_NIGHT_PEEK,
                PHASE_NIGHT_PEEK: PHASE_NIGHT_SEER,
                PHASE_NIGHT_SEER: PHASE_NIGHT_SPY,
                PHASE_NIGHT_SPY: PHASE_DAY_ANNOUNCE,
            }.get(current, PHASE_DAY_ANNOUNCE)
        if current == PHASE_NIGHT_WITCH:
            return PHASE_NIGHT_SEER
        return PHASE_SHERIFF_RUN if self.round == 1 else PHASE_DAY_ANNOUNCE

    # ---------- 警长竞选 ----------

    def _do_sheriff_run(self) -> None:
        if self.round != 1 or self.sheriff_id is not None:
            self.phase = PHASE_DAY_ANNOUNCE
            return
        candidates: list[int] = []
        for p in self._alive():
            act = self.agents[p.id].decide("sheriff_run", self._context_for(p.id, "sheriff_run"))
            if act.get("run"):
                candidates.append(p.id)
        if not candidates:
            self._log("无人上警，本局没有警长")
            self.phase = PHASE_DAY_ANNOUNCE
        elif len(candidates) == 1:
            self.sheriff_id = candidates[0]
            self._player(candidates[0]).is_sheriff = True
            self._log(f"{candidates[0]}号当选警长（唯一竞选者）", target_id=candidates[0])
            self.phase = PHASE_DAY_ANNOUNCE
        else:
            self._candidates = candidates
            self._candidate_index = 0
            self._log(f"上警玩家：{'、'.join(f'{c}号' for c in candidates)}")
            self.phase = PHASE_SHERIFF_SPEECH

    def _do_sheriff_speech(self) -> None:
        cid = self._candidates[self._candidate_index]
        ctx = self._context_for(cid, "speech")
        ctx["candidates"] = self._candidates
        act = self.agents[cid].decide("speech", ctx)
        content = str(act.get("content", "") or "").strip()
        self._record_speech(cid, content)
        self._log(f"警上 {cid}号：{content or '（沉默）'}", actor_id=cid)
        self._candidate_index += 1
        if self._candidate_index >= len(self._candidates):
            self.phase = PHASE_SHERIFF_VOTE

    def _do_sheriff_vote(self) -> None:
        votes: dict[int, int] = {}
        for p in self._alive():
            if p.id in self._candidates:
                continue
            ctx = self._context_for(p.id, "sheriff_vote")
            ctx["candidates"] = self._candidates
            act = self.agents[p.id].decide("sheriff_vote", ctx)
            target = self._normalize_target(act.get("target"))
            if target in self._candidates:
                votes[target] = votes.get(target, 0) + 1
        if not votes:
            self._log("警下无人投票，警徽作废")
            self.phase = PHASE_DAY_ANNOUNCE
            return
        top_score = max(votes.values())
        top = [t for t, c in votes.items() if c == top_score]
        winner = self.rng.choice(top) if len(top) > 1 else top[0]
        self.sheriff_id = winner
        self._player(winner).is_sheriff = True
        detail = "、".join(f"{t}号({c}票)" for t, c in votes.items())
        self._log(f"警徽投票：{detail}；{winner}号当选警长", target_id=winner)
        self.votes = votes
        self.phase = PHASE_DAY_ANNOUNCE

    # ---------- 白天阶段 ----------

    def _do_day_announce(self) -> None:
        self._from_vote = False
        if self.bell_three_pending or self.bell_four_pending:
            self.bell_three_pending = False
            self.bell_announced_3 = True
            if self.bell >= 4:
                self._log("钟鸣已达 4，白天结束时狼人将获胜")
            else:
                self._log("钟鸣达到 3，村中公开响起钟声")
        deaths = self._compute_night_deaths()
        if deaths:
            self._log(
                f"昨夜 {', '.join(f'{d}号' for d in deaths)} 死亡",
                extra={"deaths": deaths},
            )
        else:
            self._log("昨夜平安夜")
        for pid in deaths:
            self._kill(pid, cause="night")
        if self._maybe_finish():
            return
        for pid in deaths:
            p = self._player(pid)
            if p.role == RoleType.HUNTER and not p.alive and p.can_shoot:
                self._pending_shooter = pid
                self._log(f"{pid}号被狼刀带走，可开枪", actor_id=pid)
        self._speech_order = self._build_speech_order()
        self._speech_index = 0
        if self._pending_shooter:
            self.phase = PHASE_SHOOT
        elif self._badge_owner_at_death:
            self.phase = PHASE_TRANSFER
        elif self._fog():
            self.phase = PHASE_DAY_JUDGE_WWK
        else:
            self.phase = PHASE_DAY_SPEECH

    def _do_day_judge_wwk(self) -> None:
        if not self._fog() or self._judge_wwk_done:
            self.phase = PHASE_DAY_SPEECH
            return
        self._judge_wwk_done = True
        judges = [p for p in self._alive() if p.role == RoleType.JUDGE and not p.judge_used]
        wwks = self._alive_role(RoleType.WHITE_WOLF_KING)
        judge_choice: Optional[tuple[Player, int]] = None
        wwk_choice: Optional[tuple[Player, int]] = None
        if judges:
            j = judges[0]
            act = self.agents[j.id].decide("judge", self._context_for(j.id, "judge"))
            if act.get("use"):
                target = self._normalize_target(act.get("target"))
                if target is not None:
                    judge_choice = (j, target)
        if wwks:
            w = wwks[0]
            act = self.agents[w.id].decide("wwk", self._context_for(w.id, "wwk"))
            if act.get("use"):
                target = self._normalize_target(act.get("target"))
                if target is not None and target != w.id:
                    wwk_choice = (w, target)
        if judge_choice and wwk_choice:
            if self.rng.random() < 0.5:
                self._resolve_judge(*judge_choice)
            else:
                self._resolve_wwk(*wwk_choice)
        elif judge_choice:
            self._resolve_judge(*judge_choice)
        elif wwk_choice:
            self._resolve_wwk(*wwk_choice)
        else:
            self.phase = PHASE_DAY_SPEECH

    def _resolve_judge(self, judge: Player, target: int) -> None:
        judge.judge_used = True
        self._log(f"审判官审判 {target}号", actor_id=judge.id, target_id=target)
        tp = self._player(target)
        if tp.camp == Camp.WOLF:
            self._log(
                f"{target}号是狼人，被审判出局，当天结束",
                target_id=target,
                extra={"deaths": [target]},
            )
            self._kill(target, cause="judge")
            self._bell_add(-1, "judge")
            self._end_round()
        else:
            self._log(
                f"{target}号是好人，审判官被反噬出局，白天继续",
                actor_id=judge.id,
                target_id=target,
                extra={"deaths": [judge.id]},
            )
            self._kill(judge.id, cause="judge")
            if self._maybe_finish():
                return
            self.phase = PHASE_TRANSFER if self._badge_owner_at_death else PHASE_DAY_SPEECH

    def _resolve_wwk(self, wwk: Player, target: int) -> None:
        self._log(
            f"白狼王自爆，带走 {target}号",
            actor_id=wwk.id,
            target_id=target,
            extra={"deaths": [wwk.id, target]},
        )
        self._kill(wwk.id, cause="wwk")
        wwk.revealed = True
        self._kill(target, cause="wwk")
        self._day_ended_by_wwk = True
        if self._maybe_finish():
            return
        tp = self._player(target)
        if tp.role == RoleType.HUNTER and not tp.alive and tp.can_shoot:
            self._pending_shooter = target
            self._log(f"{target}号被白狼王带走，可开枪", actor_id=target)
            self.phase = PHASE_SHOOT
        else:
            self._end_round()

    def _do_shoot(self) -> None:
        shooter_id = self._pending_shooter
        if shooter_id is None:
            self._resolve_after_action()
            return
        act = self.agents[shooter_id].decide("shoot", self._context_for(shooter_id, "shoot"))
        target = self._normalize_target(act.get("target"))
        if target is not None and target != shooter_id:
            self._log(
                f"{shooter_id}号开枪带走 {target}号",
                actor_id=shooter_id,
                target_id=target,
                extra={"deaths": [target]},
            )
            self._kill(target, cause="shoot")
        else:
            self._log(f"{shooter_id}号选择不开枪", actor_id=shooter_id)
        self._pending_shooter = None
        if self._day_ended_by_wwk:
            self._day_ended_by_wwk = False
            if not self._maybe_finish():
                self._end_round()
            return
        if not self._maybe_finish():
            self._resolve_after_action()

    def _do_transfer(self) -> None:
        owner = self._badge_owner_at_death
        if owner is not None and not self._player(owner).alive:
            act = self.agents[owner].decide("transfer", self._context_for(owner, "transfer"))
            target = self._normalize_target(act.get("target"))
            if target is not None:
                self.sheriff_id = target
                self._player(target).is_sheriff = True
                self._log(f"警徽移交给 {target}号", actor_id=owner, target_id=target)
            else:
                self.sheriff_id = None
                self._log("警徽被撕毁", actor_id=owner)
        self._badge_owner_at_death = None
        if not self._maybe_finish():
            if self._from_vote:
                self._from_vote = False
                self._end_round()
            else:
                self.phase = PHASE_DAY_SPEECH

    def _resolve_after_action(self) -> None:
        """开枪/移交之后决定是继续发言还是进入下一夜。"""
        if self._from_vote:
            if self._badge_owner_at_death:
                self.phase = PHASE_TRANSFER
            else:
                self._from_vote = False
                self._end_round()
            return
        self.phase = PHASE_TRANSFER if self._badge_owner_at_death else PHASE_DAY_SPEECH

    def _do_day_speech(self) -> None:
        while self._speech_index < len(self._speech_order):
            pid = self._speech_order[self._speech_index]
            self._speech_index += 1
            if not self._player(pid).alive:
                continue
            act = self.agents[pid].decide("speech", self._context_for(pid, "speech"))
            content = str(act.get("content", "") or "").strip()
            self._record_speech(pid, content)
            self._log(f"{pid}号发言：{content or '（沉默）'}", actor_id=pid)
            return
        self.phase = PHASE_DAY_VOTE

    def _do_day_vote(self) -> None:
        votes: dict[int, float] = {}
        for p in self._alive():
            act = self.agents[p.id].decide("vote", self._context_for(p.id, "vote"))
            target = self._normalize_target(act.get("target"))
            if target is not None and target != p.id:
                votes[target] = votes.get(target, 0.0) + (1.5 if p.is_sheriff else 1.0)
        self.votes = votes
        if not votes:
            self._log("无人得票，今日无人出局")
            self._end_round()
            return
        top_score = max(votes.values())
        top = [t for t, c in votes.items() if c == top_score]
        if len(top) > 1:
            self._log(f"最高票平票（{'、'.join(f'{t}号' for t in top)}），今日无人出局")
            self._end_round()
            return
        voted = top[0]
        detail = "、".join(f"{t}号({c}票)" for t, c in votes.items())
        p = self._player(voted)
        no_death = self._fog() and p.role == RoleType.IDIOT and not p.flipped
        self._log(
            f"放逐投票：{detail}；{voted}号被放逐",
            target_id=voted,
            extra={"deaths": [] if no_death else [voted]},
        )
        if no_death:
            p.revealed = True
            p.flipped = True
            self._log(f"{voted}号白痴翻牌存活，今日无人出局", actor_id=voted)
            self._end_round()
            return
        self._kill(voted, cause="vote")
        self._last_exiled = voted
        if self._fog():
            if p.role == RoleType.SACRIFICE and not p.alive:
                self._resolve_sacrifice()
                return
        if self._maybe_finish():
            return
        if self._fog():
            if p.role == RoleType.HUNTER and p.can_shoot and not p.alive:
                self._pending_shooter = voted
                self._from_vote = True
                self._log(f"{voted}号被放逐，可开枪带走一名玩家", actor_id=voted)
                self.phase = PHASE_SHOOT
            elif self._badge_owner_at_death:
                self._from_vote = True
                self.phase = PHASE_TRANSFER
            else:
                self._end_round()
        else:
            if p.role in (RoleType.HUNTER, RoleType.WOLF_KING) and p.can_shoot and not p.alive:
                self._pending_shooter = voted
                self._from_vote = True
                self._log(f"{voted}号可开枪带走一名玩家", actor_id=voted)
                self.phase = PHASE_SHOOT
            elif self._badge_owner_at_death:
                self._from_vote = True
                self.phase = PHASE_TRANSFER
            else:
                self._end_round()

    def _resolve_sacrifice(self) -> None:
        s = self._player(self._last_exiled)
        act = self.agents[s.id].decide("sacrifice", self._context_for(s.id, "sacrifice"))
        target = self._normalize_target(act.get("target"))
        if target is None or target == s.id:
            choices = [p.id for p in self._alive()]
            target = self.rng.choice(choices) if choices else None
        if target is None:
            self._end_round()
            return
        self._log(
            f"{self._last_exiled}号被放逐时带走 {target}号",
            actor_id=s.id,
            target_id=target,
            extra={"deaths": [target]},
        )
        self._kill(target, cause="sacrifice")
        self._bell_add(1, "sacrifice")
        if self.bell >= 4:
            self._day_bell_check()
            return
        if self._maybe_finish():
            return
        tp = self._player(target)
        if tp.role == RoleType.HUNTER and not tp.alive and tp.can_shoot:
            self._pending_shooter = target
            self._from_vote = True
            self._log(f"{target}号被带走，可开枪", actor_id=target)
            self.phase = PHASE_SHOOT
        elif self._badge_owner_at_death:
            self._from_vote = True
            self.phase = PHASE_TRANSFER
        else:
            self._end_round()

    # ---------- 规则辅助 ----------

    def _end_round(self) -> None:
        if self._day_bell_check():
            return
        if self._maybe_finish():
            return
        self.round += 1
        self._night = {}
        self._speech_order = []
        self._speech_index = 0
        self.votes = {}
        self._judge_wwk_done = False
        self._day_ended_by_wwk = False
        self.phase = PHASE_NIGHT_NIGHTMARE if self._fog() else PHASE_NIGHT_GUARD

    def _build_speech_order(self) -> list[int]:
        alive_ids = self._alive_ids()
        if not alive_ids:
            return []
        if self.sheriff_id in alive_ids:
            start = alive_ids.index(self.sheriff_id)
        else:
            start = self.rng.randrange(len(alive_ids))
        return alive_ids[start:] + alive_ids[:start]

    def _kill(self, pid: int, cause: str) -> None:
        p = self._player(pid)
        if not p.alive:
            return
        p.alive = False
        # 梦魇封印：猎人当夜被狼刀/毒杀等夜间出局时不能开枪；
        # 若只是白天被放逐、带走或审判，封印已过，仍可开枪。
        if cause in ("night", "poison") and self._sealed(pid):
            p.can_shoot = False
        if cause == "poison":
            p.can_shoot = False
        if p.role == RoleType.HUNTER and cause == "shoot":
            p.can_shoot = False
        if p.is_sheriff:
            self._badge_owner_at_death = pid

    def _compute_night_deaths(self) -> list[int]:
        wolf_target = self._night.get("wolf_target")
        guard = self._night.get("guard")
        antidote = self._night.get("antidote")
        poison = self._night.get("poison")
        deaths: list[int] = []
        if wolf_target:
            protected = wolf_target == guard
            saved = wolf_target == antidote and not protected
            if not protected and not saved:
                deaths.append(wolf_target)
        if poison and poison not in deaths and self._player(poison).alive:
            deaths.append(poison)
        return deaths

    def _day_bell_check(self) -> bool:
        if self.bell >= 4:
            self.winner = "狼人阵营"
            self.winner_cause = "bell"
            self._finish_game()
            return True
        return False

    def _finish_game(self) -> None:
        if self.over:
            return
        self.over = True
        self.phase = PHASE_GAME_OVER
        cause = f"（{self.winner_cause}）" if self.winner_cause else ""
        self._log(f"游戏结束：{self.winner}获胜{cause}")

    def _maybe_finish(self) -> bool:
        if self.over:
            return True
        wolves = self._alive_wolves()
        goods = [p for p in self._alive() if p.camp == Camp.GOOD]
        if not wolves and not self.bell_four_pending:
            self.winner = "好人阵营"
            self.winner_cause = "extermination"
        elif wolves and len(wolves) >= len(goods) and not self.bell_four_pending:
            self.winner = "狼人阵营"
            self.winner_cause = "extermination"
        elif self.round > self.max_rounds and not self.bell_four_pending:
            self.winner = "平局"
            self.winner_cause = "rounds"
        if self.winner:
            self._finish_game()
            return True
        return False

    # ---------- Agent 上下文 ----------

    def _context_for(self, pid: int, action: str) -> dict:
        p = self._player(pid)
        return {
            "player_id": pid,
            "role": p.role.value,
            "camp": p.camp.value,
            "board": self.board,
            "round": self.round,
            "phase": self.phase,
            "phase_label": PHASE_LABELS.get(self.phase, self.phase),
            "alive": self._alive_ids(),
            "sheriff_id": self.sheriff_id,
            "known": self._known_info(pid),
            "events": [self._event_view(e) for e in self._visible_events(pid)][-12:],
            "speeches": self.speeches[-8:],
            "votes": self.votes,
            "action": action,
        }

    def _known_info(self, pid: int) -> dict:
        p = self._player(pid)
        info: dict[str, Any] = {"role": p.role.value}
        if self._fog():
            info["paladin_in_play"] = self.board_config.get("paladin_in_play", False)
            if self.bell_announced_3:
                info["bell"] = self.bell
            elif p.known_bell is not None:
                info["bell"] = p.known_bell
            else:
                info["bell"] = "unknown"
        if p.camp == Camp.WOLF:
            info["teammates"] = p.wolf_teammates
        if p.role in (RoleType.SEER, RoleType.OTHERWORLD_SEER):
            checks: dict[int, str] = {}
            for t in sorted(p.checked):
                tp = self._player(t)
                if p.role == RoleType.OTHERWORLD_SEER:
                    if tp.role == RoleType.LONE_WOLF:
                        checks[t] = tp.disguise or "好人"
                    else:
                        checks[t] = tp.role.value
                else:
                    checks[t] = "狼人" if tp.camp == Camp.WOLF else "好人"
            info["checks"] = checks
        if p.role in (RoleType.WITCH, RoleType.OTHERWORLD_WITCH):
            if self._fog():
                info["potions_left"] = p.potions_left
                info["last_potion"] = p.last_potion
            else:
                info["has_antidote"] = p.has_antidote
                info["has_poison"] = p.has_poison
        if p.role == RoleType.GUARD:
            info["last_guarded"] = p.last_guarded
        if p.role == RoleType.WATCHMAN:
            info["stop_used"] = p.stop_used
        if p.role == RoleType.JUDGE:
            info["judge_used"] = p.judge_used
        if p.role == RoleType.FORTUNE_TELLER:
            info["fortune_used"] = p.fortune_used
        if p.role == RoleType.GRAVEDIGGER:
            info["gravedigger_active"] = p.gravedigger_active
        if p.role == RoleType.MEDIUM:
            info["medium_used"] = p.medium_used
        if p.role == RoleType.NIGHTMARE:
            info["nightmare_used"] = p.nightmare_used
        if p.role == RoleType.ASSASSIN_WOLF:
            info["silent_used"] = p.silent_used
            info["bell_peek_used"] = p.bell_peek_used
        if p.role == RoleType.LONE_WOLF:
            info["lone_peek_used"] = p.lone_peek_used
            info["disguise"] = p.disguise
        if p.is_sheriff:
            info["is_sheriff"] = True
        return info

    def _visible_events(self, pid: int) -> list[GameEvent]:
        p = self._player(pid)
        out: list[GameEvent] = []
        for e in self.events:
            if e.visibility == "public":
                out.append(e)
            elif e.visibility == "wolf_team" and p.camp == Camp.WOLF and p.role != RoleType.LONE_WOLF:
                out.append(e)
            elif e.visibility == "wolf" and p.camp == Camp.WOLF:
                out.append(e)
            elif e.visibility == "hidden" and e.actor_id == pid:
                out.append(e)
        return out
