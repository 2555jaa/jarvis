"""Ruhusa kwa tools hatari, kutoka chanzo chochote (terminal, dashboard).

Toolbox.confirm = broker.request. Ombi linasubiri mpaka mtu aamue au muda uishe.
Jibu la msingi ni HAPANA: muda ukiisha, au hakuna wa kuamua, ombi linakataliwa.
"""
import itertools
import threading
import time
from typing import Callable


class ApprovalBroker:
    def __init__(self, timeout: float = 60.0):
        self.timeout = timeout
        self._ids = itertools.count(1)
        self._lock = threading.Lock()
        self._pending: dict[int, dict] = {}
        self.listeners: list[Callable[[], None]] = []  # dashboard inasikiliza mabadiliko
        self.prompters: list[Callable[[dict], None]] = []  # terminal: inaonyeshwa ombi jipya
        self.interactive = True  # False = ratiba bila mtu: kataa mara moja

    def request(self, name: str, args: dict) -> bool:
        if not self.interactive:
            return False
        req = {"id": next(self._ids), "tool": name, "args": args, "created": time.time(),
               "event": threading.Event(), "approved": False, "by": None}
        with self._lock:
            self._pending[req["id"]] = req
        self._notify()
        for p in self.prompters:
            p(self.public(req))
        decided = req["event"].wait(self.timeout)
        with self._lock:
            self._pending.pop(req["id"], None)
        self._notify()
        return decided and req["approved"]

    def decide(self, req_id: int, approved: bool, by: str) -> bool:
        with self._lock:
            req = self._pending.get(req_id)
            if not req or req["event"].is_set():
                return False
            req["approved"], req["by"] = approved, by
            req["event"].set()
        return True

    def pending(self) -> list[dict]:
        with self._lock:
            return [self.public(r) for r in self._pending.values()]

    @staticmethod
    def public(req: dict) -> dict:
        return {k: req[k] for k in ("id", "tool", "args", "created")}

    def _notify(self) -> None:
        for fn in self.listeners:
            try:
                fn()
            except Exception:
                pass
