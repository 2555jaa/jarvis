import threading
import time

import config
from memory import Memory
from router import Router
from tools import Toolbox


def confirm(name: str, args: dict) -> bool:
    ans = input(f"  ⚠  JARVIS anataka {name} {args}. Ruhusu? [y/N] ")
    return ans.strip().lower() in ("y", "yes", "ndio", "ndiyo")


def main() -> None:
    memory = Memory(config.DB_PATH)
    router = Router(Toolbox(memory, confirm))
    threading.Thread(target=router.warmup, daemon=True).start()

    warning = config.env_file_warning()
    if warning:
        print(warning)
    cloud = "ON" if router.claude else f"OFF (weka ANTHROPIC_API_KEY kwenye {config.ENV_FILE})"
    print(f"JARVIS Phase 1 | local: {config.LOCAL_MODEL} | cloud: {cloud}")
    print("Andika amri. 'toka' au Ctrl+C kuondoka.\n")

    while True:
        try:
            text = input("Wewe> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nKwaheri.")
            break
        if not text:
            continue
        if text.lower() in ("toka", "exit", "quit"):
            print("Kwaheri.")
            break

        t0 = time.perf_counter()
        reply, tier = router.handle(text)
        ms = int((time.perf_counter() - t0) * 1000)
        print(f"JARVIS [{tier} · {ms}ms]> {reply}\n")
        memory.log(text, reply, tier, ms)


if __name__ == "__main__":
    main()
