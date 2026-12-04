import os
from pathlib import Path

from dotenv import load_dotenv

# Siri (ANTHROPIC_API_KEY) zinakaa ~/.jarvis/.env (chmod 600), si kwenye repo.
# Env iliyokwisha wekwa kwenye shell inashinda faili.
ENV_FILE = Path(os.getenv("JARVIS_HOME", str(Path.home() / ".jarvis"))) / ".env"
load_dotenv(ENV_FILE, override=False)

# Local model (Ollama). Badilisha kwa env: JARVIS_LOCAL_MODEL=qwen2.5:7b
LOCAL_MODEL = os.getenv("JARVIS_LOCAL_MODEL", "qwen2.5:3b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
LOCAL_TIMEOUT = int(os.getenv("JARVIS_LOCAL_TIMEOUT", "60"))
# Kikomo cha tokens za jibu. Bila hiki qwen2.5:3b ilijirudia tokens 2,784 (dakika 5) kwenye bench.
LOCAL_MAX_TOKENS = int(os.getenv("JARVIS_LOCAL_MAX_TOKENS", "200"))
# 0 = chaguo la tool lisibadilike kati ya mara mbili (default ya Ollama 0.8 ilitoa majibu tofauti).
LOCAL_TEMPERATURE = float(os.getenv("JARVIS_LOCAL_TEMPERATURE", "0"))

# Cloud model (Claude). Ikiwa ANTHROPIC_API_KEY haipo, ngazi ya 3 inazimwa.
CLOUD_MODEL = os.getenv("JARVIS_CLOUD_MODEL", "claude-sonnet-5-5")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Folders ambamo "fungua folder ya X" / "fungua vs code X" hutafuta jina X (kwa mpangilio).
# Kwenye PC hii projects ziko ~/Documents/projects/Projects (hakuna ~/projects).
PROJECT_ROOTS = os.getenv(
    "JARVIS_ROOTS", "~/Documents/projects/Projects:~:~/projects:~/Documents/projects:~/Documents"
).split(":")

# Ngazi 3 inapewa mazungumzo haya mangapi ya mwisho kutoka history.
CONTEXT_EXCHANGES = int(os.getenv("JARVIS_CONTEXT_EXCHANGES", "4"))

# ---------- Phase 2: sauti ----------
WAKE_THRESHOLD = float(os.getenv("JARVIS_WAKE_THRESHOLD", "0.5"))
STT_MODEL = os.getenv("JARVIS_STT_MODEL", "base")
# Bench (bench/STT_RESULTS.md): base, lugha "sw" + prompt ilishinda kwa sw NA en (Kiingereza kinabaki sahihi).
# Chaguzi: "sw", "en", "swen" (Whisper ichague kati ya sw/en, polepole x2), "" (auto: ilichagua Kiarabu).
STT_LANGUAGE = os.getenv("JARVIS_STT_LANGUAGE", "sw")
# Maneno ya amri yanasaidia Whisper kuandika Kiswahili (bench: WER 106% -> 37% kwa base)
STT_PROMPT = os.getenv("JARVIS_STT_PROMPT", (
    "fungua vs code, nifungulie terminal, ongeza sauti, punguza mwanga, hali ya pc, kumbuka, tafuta faili, "
    "funga firefox, mtandao, anza kazi, jarvis, open, volume, brightness, project")) or None
DASHBOARD_PORT = int(os.getenv("JARVIS_DASHBOARD_PORT", "8765"))
APPROVAL_TIMEOUT = float(os.getenv("JARVIS_APPROVAL_TIMEOUT", "60"))

DATA_DIR = Path(os.getenv("JARVIS_HOME", str(Path.home() / ".jarvis")))
DB_PATH = DATA_DIR / "memory.db"
MODELS_DIR = DATA_DIR / "models"  # wake word, whisper, piper: kamwe si kwenye git
SOCKET_PATH = DATA_DIR / "jarvis.sock"

# Prompt hii haibadiliki ili Ollama iweze ku-cache prefix (amri ya pili inakuwa haraka).
SYSTEM_PROMPT = (
    "You are JARVIS, a local assistant on the user's Ubuntu PC. "
    "The user speaks Swahili or English; reply in the language they used, briefly. "
    "Use a tool whenever the request is an action on the PC. "
    "Never invent file paths or results."
)


def env_file_warning() -> str | None:
    """Onyo ikiwa .env inasomeka na watu wengine (inatakiwa chmod 600)."""
    if ENV_FILE.exists() and ENV_FILE.stat().st_mode & 0o077:
        return f"⚠  {ENV_FILE} inasomeka na wengine. Endesha: chmod 600 {ENV_FILE}"
    return None
