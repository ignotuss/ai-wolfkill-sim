"""游戏事件数据结构。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class GameEvent:
    round_num: int
    phase: str
    description: str
    actor_id: Optional[int] = None
    target_id: Optional[int] = None
    visibility: str = "public"
    extra: dict = field(default_factory=dict)
