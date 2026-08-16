"""快速冒烟测试：LLM Agent 推进若干阶段（不保存回放）。"""

import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from werewolf_sim.agents import LLMAgent, PERSONAS
from werewolf_sim.config import Config
from werewolf_sim.engine import GameEngine


def main() -> None:
    config = Config()
    config.reasoning_effort = "low"
    print(
        f"model: {config.model} | max_tokens: {config.max_tokens} | "
        f"reasoning_effort: {config.reasoning_effort} | has_key: {bool(config.api_key)}"
    )
    rng = random.Random(7)
    def factory(player):
        persona = rng.choice(PERSONAS)
        return LLMAgent(player, config, rng, persona)

    engine = GameEngine(factory, max_rounds=config.max_rounds, seed=7)
    engine.game_id = "smoke_llm"
    t0 = time.perf_counter()
    phases = []
    for _ in range(16):
        engine.step()
        phases.append(engine.phase)
    print(f"elapsed: {time.perf_counter() - t0:.1f}s")
    print("phases:", " -> ".join(phases))
    print("events:", len(engine.events), "| last:", engine.events[-1].description[:80])
    print("recent speeches:")
    for s in engine.speeches[-4:]:
        print(f"  {s['player_id']}号:", s["content"][:150])


if __name__ == "__main__":
    main()
