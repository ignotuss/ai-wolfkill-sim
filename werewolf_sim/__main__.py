"""命令行入口：python -m werewolf_sim ..."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _patch_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def main() -> None:
    _patch_stdout()
    parser = argparse.ArgumentParser(prog="werewolf-sim", description="狼人杀 AI 模拟器")
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="批量模拟")
    run_p.add_argument("--mode", choices=["random", "llm"], default="random")
    run_p.add_argument("--games", type=int, default=1)
    run_p.add_argument("--board", default="wolf_king_12")
    run_p.add_argument("--seed", type=int, default=None)
    run_p.add_argument("--model", default=None)
    run_p.add_argument("--no-save", action="store_true")
    run_p.add_argument("--quiet", action="store_true", help="只输出最终结果")

    serve_p = sub.add_parser("serve", help="启动网页模拟器")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8787)

    replay_p = sub.add_parser("replay", help="查看回放摘要")
    replay_p.add_argument("file")

    args = parser.parse_args()

    if args.command == "run":
        from .config import Config
        from .runner import run_game

        config = Config()
        if args.model:
            config.model = args.model
        for i in range(args.games):
            replay = run_game(
                mode=args.mode,
                board=args.board,
                seed=args.seed,
                config=config,
                save=not args.no_save,
                verbose=not args.quiet,
            )
            meta = replay["meta"]
            print(
                f"[{i + 1}/{args.games}] 胜方: {meta['winner']} | "
                f"轮次: {meta['rounds']} | 模式: {meta['mode']} | 模型: {meta['model']}"
            )
            if not args.no_save:
                print(f"回放已保存: {replay['_path']}")

    elif args.command == "serve":
        from .server import serve

        serve(host=args.host, port=args.port)

    elif args.command == "replay":
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
        meta = data["meta"]
        print(
            f"胜方: {meta['winner']} | 轮次: {meta['rounds']} | "
            f"模式: {meta['mode']} | 模型: {meta.get('model', '')}"
        )
        tag = {"public": "", "wolf": "[狼]", "hidden": "[密]"}
        for ev in data["events"]:
            print(f"R{ev['round']:02d} {ev['phase']:<14} {tag.get(ev['visibility'], ''):<4} {ev['description']}")


if __name__ == "__main__":
    main()
