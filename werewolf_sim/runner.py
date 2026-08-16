"""批量运行与回放管理。"""

from __future__ import annotations

import json
import random
import time
from datetime import datetime
from pathlib import Path

from .agents import LLMAgent, PERSONAS, RandomAgent
from .config import Config
from .engine import GameEngine, PHASE_LABELS

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


def run_game(
    mode: str = "random",
    board: str = "wolf_king_12",
    seed: Optional[int] = None,
    config: Optional[Config] = None,
    save: bool = True,
    verbose: bool = False,
) -> dict:
    """完整跑一局并返回回放数据。"""
    config = config or Config()
    rng = random.Random(seed)

    def factory(player):
        persona = rng.choice(PERSONAS)
        player.persona = persona["name"]
        if mode == "llm":
            return LLMAgent(player, config, rng, persona)
        return RandomAgent(player, rng, persona)

    engine = GameEngine(factory, board=board, max_rounds=config.max_rounds, seed=seed)
    engine.game_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    start = time.perf_counter()
    last_phase = None
    while not engine.over:
        engine.step()
        if verbose and engine.phase != last_phase:
            print(f"[R{engine.round:02d}] {PHASE_LABELS.get(engine.phase, engine.phase)}", flush=True)
            last_phase = engine.phase
    duration_ms = int((time.perf_counter() - start) * 1000)
    replay = engine.replay_dict(
        mode=mode,
        model=(config.model if mode == "llm" else "random"),
        duration_ms=duration_ms,
    )
    if save:
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        path = RUNS_DIR / f"game_{engine.game_id}.json"
        path.write_text(json.dumps(replay, ensure_ascii=False, indent=2), encoding="utf-8")
        replay["_path"] = str(path)
    return replay


def list_runs(limit: int = 50) -> list[dict]:
    """列出最近的回放。"""
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(RUNS_DIR.glob("game_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    out: list[dict] = []
    for p in files[:limit]:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            meta = data.get("meta", {})
            out.append(
                {
                    "name": p.name,
                    "path": str(p),
                    "winner": meta.get("winner"),
                    "rounds": meta.get("rounds"),
                    "mode": meta.get("mode"),
                    "model": meta.get("model"),
                    "board": meta.get("board"),
                }
            )
        except Exception:
            continue
    return out
