# JARVIS

Msaidizi wa sauti wa ndani kwa Ubuntu (Wayland), Kiswahili na Kiingereza.

```
sauti / maandishi -> Router.handle(text)
   tier 1 "pattern": regex, bila LLM, < 100 ms   (amri za kila siku)
   tier 2 "local":   Ollama qwen2.5:3b + tools salama tu (hakuna tool hatari)
   tier 3 "claude":  Claude API + tools zote (maswali magumu, "hilo/that", maswali ya code)
```

## Setup

```bash
cd ~/Documents/projects/Projects/jarvis
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
ollama pull qwen2.5:3b
# hiari: ANTHROPIC_API_KEY=... ndani ya ~/.jarvis/.env (chmod 600)
```

Models za sauti zinakaa `~/.jarvis/models/` (Whisper, Piper), kamwe si kwenye git.

## Kuendesha

| Amri | Inafanya nini |
|---|---|
| `python main.py` | daemon: wake word "hey jarvis" + hotkey + dashboard |
| `python main.py --text` | REPL ya maandishi (+ dashboard) |
| `python main.py --daemon --no-voice` | socket + dashboard bila mic |
| `python main.py --workflow anza-kazi --arg vuka-pay` | endesha workflow |
| `python main.py --diagnostics` | ukaguzi wa mfumo -> arifa |
| `bin/jarvis-trigger` | mwambie daemon asikilize sasa (kwa shortcut) |
| `bin/jarvis-trigger text ongeza sauti` | tuma amri ya maandishi kwa daemon |

Dashboard: <http://127.0.0.1:8765> (127.0.0.1 tu). Ruhusa za tools hatari zinaweza kutolewa hapo
au kwenye terminal; jibu la kwanza linashinda, muda ukiisha ni **hapana**.

### Services (`systemd --user`)

```bash
cp systemd/*.service systemd/*.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now jarvis.service                 # daemon ya sauti
systemctl --user enable --now jarvis-workflow-backup.timer   # backup ya memory.db kila siku
systemctl --user enable jarvis-diagnostics.service           # ukaguzi kila ukiingia
journalctl --user -u jarvis -f                               # logs + muda wa kila hatua
```

### Hotkey (GNOME)

Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts → **+**
- Name: `JARVIS`
- Command: `/home/jafarmkoko/Documents/projects/Projects/jarvis/bin/jarvis-trigger`
- Shortcut: mfano `Super+J`

## Mifano ya amri (tier 1)

`fungua vs code ~/projects/X`, `fungua folder ya projects`, `ram ikoje`, `kumbuka ...`, `tafuta faili ...`,
`ongeza sauti`, `sauti 50`, `punguza mwanga`, `cheza muziki`, `wimbo unaofuata`, `funga firefox` (inaomba ruhusa),
`funga skrini`, `mtandao uko?`, `joto la pc`, `sajili project vuka-pay`, `fungua project vuka-pay`,
`git status ya vuka-pay`, `todo za vuka-pay`, `endesha tests za vuka-pay` (ruhusa), `anza kazi vuka-pay`,
`fanya backup`, `fanya ukaguzi`, `habari za asubuhi`, `asante`, `uko?`.

## Usalama

- Tools hatari (`run_command`, `close_app`, `run_tests`, `write_file`) zinaomba ruhusa kila mara; tier 2 haizioni kabisa.
- `write_file`: unaona diff kabla ya kuruhusu, na ndani ya project iliyosajiliwa tu.
- `clipboard_read` haitumwi kwa Claude.
- Ratiba (timers) haziwezi kuidhinisha: hatua hatari zinarukwa na kuripotiwa.
- Kila tool inaandikwa `~/.jarvis/audit.log` (append-only, 0600).

## Benchmarks

- `bench/local_bench.py` + `bench/RESULTS.md`: tier 2, 3b vs 7b.
- `bench/stt_bench.py`: Whisper base vs small. Rekodi sauti yako kwanza kwa `bench/record_commands.py`
  (vinginevyo inatumia sauti bandia ya Piper).
- `bench/wake_test.py 10`: false wakes kwa dakika 10.
