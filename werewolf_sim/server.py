"""本地 API + 静态页面服务（标准库实现，零第三方依赖）。"""

from __future__ import annotations

import json
import random
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from .agents import LLMAgent, PERSONAS, RandomAgent
from .config import Config
from .engine import GameEngine
from .rules import BOARD_NAMES
from .runner import RUNS_DIR, list_runs

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
GAMES: dict[str, dict] = {}
LOCK = threading.RLock()
CONFIG = Config()


def _make_engine(mode: str, board: str, seed: Optional[int]) -> GameEngine:
    rng = random.Random(seed)

    def factory(player):
        persona = rng.choice(PERSONAS)
        player.persona = persona["name"]
        if mode == "llm":
            return LLMAgent(player, CONFIG, rng, persona)
        return RandomAgent(player, rng, persona)

    return GameEngine(factory, board=board, max_rounds=CONFIG.max_rounds, seed=seed)


class Handler(BaseHTTPRequestHandler):
    server_version = "WerewolfSim/0.1"

    def log_message(self, fmt, *args):
        return

    def _send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, content_type: str):
        try:
            data = path.read_bytes()
        except OSError:
            self._send_json({"error": "not found"}, 404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/api/config":
            self._send_json(
                {
                    "boards": BOARD_NAMES,
                    "default_board": "wolf_king_12",
                    "model": CONFIG.model,
                    "has_key": bool(CONFIG.api_key),
                }
            )
        elif path == "/api/runs":
            self._send_json({"runs": list_runs()})
        elif path.startswith("/api/replay/"):
            name = path.rsplit("/", 1)[-1]
            target = RUNS_DIR / name
            if not target.is_file():
                self._send_json({"error": "replay not found"}, 404)
                return
            try:
                data = json.loads(target.read_text(encoding="utf-8"))
                self._send_json(data)
            except Exception:
                self._send_json({"error": "invalid replay"}, 500)
        elif path.startswith("/api/game/"):
            parts = path.split("/")
            gid = parts[3] if len(parts) > 3 else ""
            with LOCK:
                game = GAMES.get(gid)
            if not game:
                self._send_json({"error": "game not found"}, 404)
                return
            self._send_json(game["engine"].snapshot())
        elif path in ("/", "/index.html"):
            self._send_file(WEB_DIR / "index.html", "text/html; charset=utf-8")
        elif path == "/styles.css":
            self._send_file(WEB_DIR / "styles.css", "text/css; charset=utf-8")
        elif path == "/app.js":
            self._send_file(WEB_DIR / "app.js", "text/javascript; charset=utf-8")
        elif path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            body = {}

        if path == "/api/game":
            mode = body.get("mode", "random")
            board = body.get("board", "wolf_king_12")
            seed = body.get("seed")
            if mode not in ("random", "llm"):
                self._send_json({"error": "unknown mode"}, 400)
                return
            if board not in BOARD_NAMES:
                self._send_json({"error": "unknown board"}, 400)
                return
            if mode == "llm" and not CONFIG.api_key:
                self._send_json({"error": "未配置 LLM_API_KEY / DEEPSEEK_API_KEY"}, 400)
                return
            gid = uuid.uuid4().hex[:12]
            engine = _make_engine(mode, board, seed)
            engine.game_id = gid
            with LOCK:
                GAMES[gid] = {"engine": engine, "mode": mode, "board": board}
            self._send_json({"game_id": gid, "state": engine.snapshot()})
            return

        if path.startswith("/api/game/") and path.endswith("/step"):
            gid = path.split("/")[3]
            with LOCK:
                game = GAMES.get(gid)
                if not game:
                    self._send_json({"error": "game not found"}, 404)
                    return
                engine = game["engine"]
                engine.step()
                state = engine.snapshot()
                if state["over"]:
                    try:
                        replay = engine.replay_dict(
                            mode=game["mode"],
                            model=(CONFIG.model if game["mode"] == "llm" else "random"),
                        )
                        RUNS_DIR.mkdir(parents=True, exist_ok=True)
                        out = RUNS_DIR / f"game_{gid}.json"
                        out.write_text(json.dumps(replay, ensure_ascii=False, indent=2), encoding="utf-8")
                    except Exception:
                        pass
            self._send_json(state)
            return

        self._send_json({"error": "not found"}, 404)


def serve(host: str = "127.0.0.1", port: int = 8787) -> None:
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"狼人杀 AI 模拟器已启动: http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
