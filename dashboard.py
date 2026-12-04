"""Phase 3: dashboard ya FastAPI + WebSocket, 127.0.0.1 PEKEE (kamwe si 0.0.0.0).

Usalama: tovuti nyingine kwenye browser yako haiwezi kuidhinisha tool hatari:
  - kila POST na WebSocket inakaguliwa Origin (lazima iwe dashboard yenyewe), na
  - POST zinahitaji token ya siri (~/.jarvis/dashboard.token, 0600) iliyo ndani ya ukurasa tu.
"""
import asyncio
import json
import secrets
import threading
import time
from pathlib import Path

import psutil
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

import config

HOST = "127.0.0.1"
PAGE = Path(__file__).resolve().parent / "dashboard.html"


def load_token() -> str:
    f = config.DATA_DIR / "dashboard.token"
    if f.exists():
        return f.read_text().strip()
    f.parent.mkdir(parents=True, exist_ok=True)
    tok = secrets.token_urlsafe(24)
    f.write_text(tok)
    f.chmod(0o600)
    return tok


def system_stats() -> dict:
    vm, du = psutil.virtual_memory(), psutil.disk_usage("/")
    bat = psutil.sensors_battery()
    return {
        "cpu": psutil.cpu_percent(interval=None),
        "ram_pct": vm.percent, "ram_used_gb": round((vm.total - vm.available) / 1e9, 1),
        "ram_total_gb": round(vm.total / 1e9, 1),
        "disk_pct": du.percent, "disk_free_gb": round(du.free / 1e9),
        "battery": None if not bat else {"pct": round(bat.percent), "plugged": bat.power_plugged},
    }


def stats(memory, days: int = 7) -> dict:
    since = time.time() - days * 86400
    return {"days": days, "tiers": memory.tier_stats(since),
            "candidates": [{"text": t, "count": c} for t, c in memory.repeated_local(since)]}


def create_app(host_obj, port: int) -> FastAPI:
    """host_obj: Daemon au REPL, yenye .memory, .broker, .state na .last_timings."""
    app = FastAPI(title="JARVIS", docs_url=None, redoc_url=None, openapi_url=None)
    token = load_token()
    allowed = {f"http://{HOST}:{port}", f"http://localhost:{port}"}
    changed = asyncio.Event()

    def origin_ok(origin: str | None) -> bool:
        return origin in allowed

    def snapshot() -> dict:
        return {
            "ts": time.time(), "state": getattr(host_obj, "state", "?"), "system": system_stats(),
            "history": host_obj.memory.recent_history(20), "approvals": host_obj.broker.pending(),
            "last_voice": getattr(host_obj, "last_timings", {}), "local_model": config.LOCAL_MODEL,
            "cloud": bool(getattr(getattr(host_obj, "router", None), "claude", None)),
        }

    loop_holder: dict = {}

    def on_broker_change():
        loop = loop_holder.get("loop")
        if loop:
            loop.call_soon_threadsafe(changed.set)

    host_obj.broker.listeners.append(on_broker_change)

    @app.on_event("startup")
    async def _startup():
        loop_holder["loop"] = asyncio.get_running_loop()

    @app.get("/", response_class=HTMLResponse)
    def index():
        return PAGE.read_text().replace("__TOKEN__", token)

    @app.get("/api/snapshot")
    def api_snapshot():
        return snapshot()

    @app.get("/api/stats")
    def api_stats(days: int = 7):
        return stats(host_obj.memory, days)

    @app.post("/api/approvals/{req_id}")
    async def decide(req_id: int, request: Request):
        if not origin_ok(request.headers.get("origin")) or request.headers.get("x-jarvis-token") != token:
            raise HTTPException(403, "forbidden")
        body = await request.json()
        ok = host_obj.broker.decide(req_id, bool(body.get("approve")), by="dashboard")
        if not ok:
            raise HTTPException(409, "ombi halipo tena (limeshaamuliwa au muda umeisha)")
        return {"ok": True}

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        if not origin_ok(sock.headers.get("origin")):
            await sock.close(code=1008)
            return
        await sock.accept()
        try:
            while True:
                await sock.send_text(json.dumps(snapshot(), default=str))
                changed.clear()
                try:
                    await asyncio.wait_for(changed.wait(), timeout=1.0)
                except asyncio.TimeoutError:
                    pass
        except (WebSocketDisconnect, RuntimeError):
            pass

    return app


def start_in_thread(host_obj, port: int | None = None):
    import uvicorn

    port = port or config.DASHBOARD_PORT
    server = uvicorn.Server(uvicorn.Config(create_app(host_obj, port), host=HOST, port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True, name="dashboard").start()
    print(f"[jarvis] dashboard http://{HOST}:{port}", flush=True)
    return server
