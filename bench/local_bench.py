"""Tier-2 benchmark: amri 10 zisizo za pattern dhidi ya models za Ollama.

Tools HAZITEKELEZWI: tunapima tu kama model ilichagua tool sahihi na hoja sahihi.
Inatumia Router.local_chat ile ile ya tier 2 (num_predict, timeout).
Model inapakiwa na kupashwa (warmup kwa prompt ile ile ya system+tools) kabla ya kupima,
kama itakavyokuwa kwenye daemon. Model nyingine inatolewa RAM kwanza ili zisishindane.

    .venv/bin/python bench/local_bench.py qwen2.5:3b qwen2.5:7b
"""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests  # noqa: E402

import config  # noqa: E402
from memory import Memory  # noqa: E402
from router import REFERENCE_RE, Router  # noqa: E402
from tools import Toolbox  # noqa: E402

# (amri, tool inayotarajiwa au None kwa mazungumzo, {hoja: kipande kinachotakiwa})
CASES = [
    ("nionyeshe matumizi ya kumbukumbu ya kompyuta", "system_status", {}),
    ("how much storage do I have left?", "system_status", {}),
    ("nisaidie kupata picha ya passport yangu", "search_files", {"name": "passport"}),
    ("where is my resume pdf", "search_files", {"name": "resume"}),
    ("nataka kuandika code ya vukapay", "open_app", {"app": "code"}),
    ("start google so I can browse", "open_app", {"app": "browser"}),
    ("napenda kahawa bila sukari, kumbuka", "remember", {"*": "kahawa"}),  # "*" = hoja yoyote
    ("what do you know about my coffee preferences?", "recall", {"query": "coffee"}),
    ("show me my downloads folder", "open_app", {"app": "files", "path": "Downloads"}),
    ("unaweza kunisaidia na nini", None, {}),
]


def chat(router: Router, model: str, text: str) -> dict:
    try:
        return router.local_chat(text, model=model)
    except requests.exceptions.Timeout:
        return {"message": {"content": f"TIMEOUT >{config.LOCAL_TIMEOUT}s"}}


def judge(resp: dict, want_tool, want_args: dict) -> tuple[bool, str]:
    calls = resp["message"].get("tool_calls") or []
    if not calls:
        content = resp["message"].get("content", "").strip().replace("\n", " ")
        return want_tool is None, f"(text) {content[:50]}"
    fn = calls[0]["function"]
    name, args = fn["name"], fn.get("arguments") or {}
    shown = f"{name}({json.dumps(args, ensure_ascii=False)[:60]})"
    if name != want_tool:
        return False, shown
    def has(k, frag):
        hay = json.dumps(args, ensure_ascii=False) if k == "*" else str(args.get(k, ""))
        return frag.lower() in hay.lower()

    ok = all(has(k, frag) for k, frag in want_args.items())
    return ok, shown


def unload(model: str) -> None:
    requests.post(f"{config.OLLAMA_URL}/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)


def main(models: list[str]) -> None:
    tb = Toolbox(Memory(Path(tempfile.mkdtemp()) / "bench.db"), confirm=lambda n, a: False)
    router = Router(tb)
    for text, *_ in CASES:
        assert router.tier1(text) is None, f"{text!r} inanaswa na tier 1; si kipimo cha tier 2"
        assert not REFERENCE_RE.search(text), f"{text!r} inaenda tier 3 (hilo/that); si kipimo cha tier 2"

    results = {}
    for model in models:
        for other in models:
            if other != model:
                unload(other)
        t0 = time.perf_counter()
        chat(router, model, "hello")  # pakia model + cache ya prefix (system + tools)
        load_s = time.perf_counter() - t0
        rows = []
        for text, want_tool, want_args in CASES:
            t0 = time.perf_counter()
            resp = chat(router, model, text)
            secs = time.perf_counter() - t0
            ok, shown = judge(resp, want_tool, want_args)
            pe_n, pe_ns = resp.get("prompt_eval_count", 0), resp.get("prompt_eval_duration", 1)
            ev_n, ev_ns = resp.get("eval_count", 0), resp.get("eval_duration", 1)
            rows.append({
                "text": text, "expected": want_tool or "(no tool)", "got": shown, "ok": ok, "secs": secs,
                "prompt_tok": pe_n, "prompt_tps": pe_n / (pe_ns / 1e9), "gen_tok": ev_n, "gen_tps": ev_n / (ev_ns / 1e9),
            })
            print(f"{model:12} {secs:6.1f}s {'OK ' if ok else 'BAD'} {text[:40]:40} -> {shown}", flush=True)
        results[model] = {"load_and_warm_s": load_s, "rows": rows}

    out_dir = Path(__file__).parent / "results"
    out_dir.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (out_dir / f"local_{stamp}.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))

    print("\n| # | Command | Expected | " + " | ".join(f"{m} s / ok" for m in models) + " |")
    print("|---|---|---|" + "---|" * len(models))
    for i, (text, want, _) in enumerate(CASES):
        cells = []
        for m in models:
            r = results[m]["rows"][i]
            cells.append(f"{r['secs']:.1f} / {'✓' if r['ok'] else '✗ ' + r['got']}")
        print(f"| {i + 1} | {text} | {want or '(no tool)'} | " + " | ".join(cells) + " |")
    print("\n| Model | Load+warm s | Median s | Mean s | Max s | Correct | Prompt tok/s | Gen tok/s |")
    print("|---|---|---|---|---|---|---|---|")
    for m in models:
        rows = results[m]["rows"]
        secs = sorted(r["secs"] for r in rows)
        med = (secs[4] + secs[5]) / 2 if len(secs) == 10 else secs[len(secs) // 2]
        print(
            f"| {m} | {results[m]['load_and_warm_s']:.1f} | {med:.1f} | {sum(secs) / len(secs):.1f} | {secs[-1]:.1f} | "
            f"{sum(r['ok'] for r in rows)}/{len(rows)} | "
            f"{sum(r['prompt_tps'] for r in rows) / len(rows):.0f} | {sum(r['gen_tps'] for r in rows) / len(rows):.1f} |"
        )


if __name__ == "__main__":
    main(sys.argv[1:] or ["qwen2.5:3b", "qwen2.5:7b"])
