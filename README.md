# JARVIS — Phase 1 (Brain)

Text-only. Sauti inakuja Phase 2.

## Setup

```bash
cd jarvis
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

ollama pull qwen2.5:3b
export ANTHROPIC_API_KEY=sk-ant-...      # hiari; bila hii ngazi ya 3 imezimwa
python main.py
```

Kubadilisha local model: `JARVIS_LOCAL_MODEL=qwen2.5:7b python main.py`

## Jinsi inavyofanya kazi

Kila amri inapita ngazi hizi kwa mpangilio:

1. **pattern**: regex za Kiswahili/Kiingereza. Haitumii LLM, inajibu chini ya 0.1s.
   Mfano: `fungua vs code ~/projects/vuka-pay`, `ram ikoje`, `kumbuka napenda dark mode`, `tafuta faili invoice`
2. **claude**: maombi mazito (andika, eleza, debug, kagua…) au marefu kuliko maneno 25, ikiwa API key ipo.
3. **local**: kila kitu kingine kinaenda Ollama na tools.

Kila jibu linaonyesha ngazi iliyotumika na muda: `JARVIS [pattern · 42ms]>`.
Angalia `~/.jarvis/memory.db` (jedwali `history`) uone amri zipi zinaangukia `local` mara nyingi. Hizo ndizo za kuongeza kama pattern.

## Usalama

`run_command` inaomba ruhusa (`y/N`) kila mara, na default ni **hapana**.

## Tools

| Tool | Inafanya nini |
|---|---|
| open_app | code, browser, terminal, files (+ path/URL) |
| system_status | CPU, RAM, disk, betri |
| search_files | tafuta kwa jina (inaruka node_modules, .git, hidden) |
| remember / recall | SQLite facts |
| run_command | shell, kwa ruhusa tu |
