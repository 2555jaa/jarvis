import os
from pathlib import Path

# Local model (Ollama). Badilisha kwa env: JARVIS_LOCAL_MODEL=qwen2.5:7b
LOCAL_MODEL = os.getenv("JARVIS_LOCAL_MODEL", "qwen2.5:3b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
LOCAL_TIMEOUT = int(os.getenv("JARVIS_LOCAL_TIMEOUT", "60"))

# Cloud model (Claude). Ikiwa ANTHROPIC_API_KEY haipo, ngazi ya 3 inazimwa.
CLOUD_MODEL = os.getenv("JARVIS_CLOUD_MODEL", "claude-sonnet-5-5")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Folders ambamo "fungua folder ya X" / "fungua vs code X" hutafuta jina X (kwa mpangilio).
# Kwenye PC hii projects ziko ~/Documents/projects/Projects (hakuna ~/projects).
PROJECT_ROOTS = os.getenv(
    "JARVIS_ROOTS", "~/Documents/projects/Projects:~:~/projects:~/Documents/projects:~/Documents"
).split(":")

DATA_DIR = Path(os.getenv("JARVIS_HOME", str(Path.home() / ".jarvis")))
DB_PATH = DATA_DIR / "memory.db"

# Prompt hii haibadiliki ili Ollama iweze ku-cache prefix (amri ya pili inakuwa haraka).
SYSTEM_PROMPT = (
    "You are JARVIS, a local assistant on the user's Ubuntu PC. "
    "The user speaks Swahili or English; reply in the language they used, briefly. "
    "Use a tool whenever the request is an action on the PC. "
    "Never invent file paths or results."
)
