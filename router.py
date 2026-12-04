"""Router wa ngazi 3: pattern (haraka) → local LLM → Claude."""
import re
from pathlib import Path

import requests

import config
from tools import Toolbox

OPEN = r"\b(fungu\w*|fungo|nifungulie|open|anzisha|launch|washa)\b"  # fungua, nifungulie, fungueni...
APP_PATTERNS = {
    "code": r"\b(vs ?code|vscode|code|editor)\b",
    "browser": r"\b(firefox|browser|kivinjari|chrome)\b",
    "terminal": r"\b(terminal|ptyxis|console)\b",
    "files": r"\b(file manager|nautilus|files|folder|saraka)\b",
}
# Maneno haya si majina ya folder hata kama folder lenye jina hilo lipo.
PATH_STOPWORDS = {
    "fungua", "nifungulie", "open", "anzisha", "launch", "washa", "folder", "saraka", "kwenye", "katika",
    "the", "code", "vscode", "editor", "terminal", "console", "ptyxis", "files", "file", "nautilus",
    "browser", "firefox", "chrome", "kivinjari", "manager", "project", "projekti",
}
PATH_RE = re.compile(r"(~/[\w./-]*|~|/[\w./-]+|https?://\S+)")
STATUS_RE = re.compile(
    r"\b(ram|cpu|disk|diski|battery|betri|system status|hali ya (pc|kompyuta|mfumo))\b", re.I
)
REMEMBER_RE = re.compile(r"^(kumbuka|remember)\s+(kwamba\s+|that\s+)?(.+)$", re.I)
SEARCH_RE = re.compile(r"\b(tafuta|find)\s+(faili|file|folder)\s+(la\s+|ya\s+|named\s+|called\s+)?(\S+)", re.I)
# Small-talk: lazima sentensi nzima iwe salamu/asante/"uko?" (jarvis na alama zinaondolewa kwanza),
# ili "habari ya disk" au "hey jarvis fungua code" zisinaswe hapa.
SMALLTALK = [
    (re.compile(r"(shikamoo)"), "Marahaba! Nikusaidie nini?"),
    (re.compile(r"(habari( yako| zako| gani| za (asubuhi|mchana|jioni|leo|siku))?|za (asubuhi|mchana|jioni)"
                r"|hujambo|asubuhi njema|jioni njema)"), "Nzuri! Nikusaidie nini?"),
    (re.compile(r"(mambo( vipi)?|vipi|sasa|niaje)"), "Poa! Nikusaidie nini?"),
    (re.compile(r"(salama|salaam?)"), "Salama! Nikusaidie nini?"),
    (re.compile(r"(hi|hello|hey|good (morning|afternoon|evening))"), "Hello! How can I help?"),
    (re.compile(r"(asante|ahsante|shukrani?|nashukuru)( sana)?"), "Karibu!"),
    (re.compile(r"(thanks|thank you|thx)( (so|very) much)?"), "You're welcome!"),
    (re.compile(r"(uko|upo)( hapo)?|uko wapi"), "Niko hapa."),
    (re.compile(r"(are )?you there"), "I'm here."),
    (re.compile(r""), "Niko hapa."),  # "jarvis" peke yake
]
SMALLTALK_STRIP = re.compile(r"^(hey |ok |sawa )?jarvis[ ,]*|[ ,]*jarvis$")
# Viwakilishi vinavyorejelea mazungumzo yaliyopita: tier 2 haina history, kwa hiyo vinaenda tier 3.
REFERENCE_RE = re.compile(r"\b(hilo|hiyo|hicho|hizo|huo|that|it)\b", re.I)
ENGLISH_REF = {"that", "it"}

# ---------- Phase 3: udhibiti wa PC (tier 1) ----------
UP = r"(ongeza|pandisha|panda|increase|raise|turn up)"
DOWN = r"(punguza|shusha|teremsha|decrease|lower|turn down)"
VOL = r"(sauti|volume|sound)"
BRI = r"(mwanga|brightness|mwangaza)"
PC_PATTERNS = [
    # (regex juu ya maandishi yaliyosafishwa, tool, args au callable(match)->args)
    (rf"{UP}( the| my)? {VOL}( juu)?|{VOL} up|{VOL} juu", "volume", {"action": "up"}),
    (rf"{DOWN}( the| my)? {VOL}|{VOL} down|{VOL} chini", "volume", {"action": "down"}),
    (rf"(zima|nyamazisha) {VOL}|mute|nyamaza", "volume", {"action": "mute"}),
    (rf"(washa|rudisha) {VOL}|unmute", "volume", {"action": "unmute"}),
    (rf"(weka )?{VOL} (ni |kwa |to |at )?(?P<n>\d{{1,3}})( ?%| asilimia)?", "volume",
     lambda m: {"action": "set", "level": int(m["n"])}),
    (rf"{VOL} (iko|ikoje|ni ngapi)|what('s| is) the {VOL}", "volume", {"action": "get"}),
    (rf"{UP}( the| my)? {BRI}|{BRI} up|{BRI} juu", "brightness", {"action": "up"}),
    (rf"{DOWN}( the| my)? {BRI}|{BRI} down|{BRI} chini", "brightness", {"action": "down"}),
    (rf"(weka )?{BRI} (ni |kwa |to |at )?(?P<n>\d{{1,3}})( ?%| asilimia)?", "brightness",
     lambda m: {"action": "set", "level": int(m["n"])}),
    (r"(cheza|endelea|play|resume)( muziki| music| wimbo)?", "media", {"action": "play"}),
    (r"(simamisha|sitisha|pause|stop)( muziki| music| wimbo)?", "media", {"action": "pause"}),
    (r"(wimbo )?(unaofuata|ujao|next( song| track)?)|ruka wimbo|skip", "media", {"action": "next"}),
    (r"(wimbo )?(uliopita|previous( song| track)?)|rudi nyuma", "media", {"action": "previous"}),
    (r"(nini )?kinacheza|what('s| is) playing", "media", {"action": "status"}),
    (r"(funga|lock) (skrini|screen|kompyuta|pc)|lock( the)? (screen|computer)", "lock_screen", {}),
    (r"(soma|nisomee|read)( the)? clipboard|clipboard ina nini", "clipboard_read", {}),
    (r"(mtandao|internet|intaneti|wifi|network)( uko| upo| iko| ukoje| ikoje| status)?( je)?|hali ya mtandao", "network_status", {}),
    (r"(fanya )?(ukaguzi|diagnostics?)( wa| ya)?( mfumo| pc| system)?|kagua (mfumo|pc)|check (the )?system", "diagnostics", {}),
    (r"(joto|temperature|temp)( la| ya| of the)?( pc| kompyuta| cpu| laptop)?( likoje| ikoje| liko| iko| je)?|pc ina joto", "hardware_status", {}),
]
PC_PATTERNS = [(re.compile(p), t, a) for p, t, a in PC_PATTERNS]
# STT huandika namba kwa maneno ("forty", "hamsini"): zigeuze kabla ya patterns.
NUMBER_WORDS = {
    "ten": 10, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
    "ninety": 90, "hundred": 100, "kumi": 10, "ishirini": 20, "thelathini": 30, "arobaini": 40, "hamsini": 50,
    "sitini": 60, "sabini": 70, "themanini": 80, "tisini": 90, "mia": 100,
}
NUMBER_RE = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")\b")
# "funga firefox" -> close_app (hatari: inaomba ruhusa). Iko baada ya "funga skrini".
CLOSE_RE = re.compile(r"(funga|close|kill|zima) (app (ya )?)?(?P<n>vs code|[\w.-]+)( app)?")
# "zima kompyuta" ni kuzima PC, si kufunga app: haiendi close_app.
NOT_APPS = {"kompyuta", "pc", "computer", "laptop", "skrini", "screen", "sauti", "volume", "mwanga", "brightness",
            "wifi", "mtandao", "internet", "taa", "simu"}
CLOSE_ALIASES = {"chrome": "chrome", "google-chrome": "chrome", "vs code": "code", "vscode": "code", "code": "code",
                 "terminal": "ptyxis", "files": "nautilus", "firefox": "firefox", "spotify": "spotify"}

# ---------- Phase 4: projects ----------
P = r"(project|projekti|mradi)"
REGISTER_RE = re.compile(rf"(sajili|register|ongeza) {P} (?P<name>[\w.-]+)( (?P<path>~?/\S+))?", re.I)
OPEN_PROJECT_RE = re.compile(rf"(fungua|nifungulie|open) {P} (?P<name>[\w.-]+( [\w.-]+)?)", re.I)
LIST_PROJECTS_RE = re.compile(rf"({P}s? zangu|list( my)? {P}s?|orodha ya {P}s?|{P}s? (zangu )?zipi)", re.I)
GIT_RE = re.compile(r"(git status|git log|git diff|hali ya git|mabadiliko|commits?)( (ya|za|in|of|for))? (?P<name>[\w.-]+)", re.I)
TODO_RE = re.compile(r"(todos?|fixmes?|orodha ya todo)( (za|ya|in|of|for))? (?P<name>[\w.-]+)", re.I)
TESTS_RE = re.compile(r"(endesha|run|pima) tests?( (za|ya|of|for|in))? (?P<name>[\w.-]+)", re.I)
CODE_WORDS = re.compile(
    r"\b(code|bug|error|kosa|function|func|faili|file|class|test|refactor|module|import|api|endpoint|component|"
    r"model|view|route|query|schema|migration)\b", re.I)
FILE_TOKEN = re.compile(r"\b[\w/.-]+\.(py|js|ts|tsx|jsx|go|rs|php|java|dart|rb|json|ya?ml|md|html|css|sql|toml)\b", re.I)
CODE_CONTEXT_FILE = 12_000   # herufi kwa faili moja
CODE_CONTEXT_TOTAL = 40_000  # jumla ya context inayotumwa kwa Claude

# Maombi mazito yanaenda moja kwa moja kwa Claude (kama ipo)
COMPLEX_RE = re.compile(
    r"\b(andika|eleza|explain|debug|kwa nini|why|review|kagua|fupisha|summari[sz]e|linganisha|compare|plan|mpango)\b",
    re.I,
)


class Router:
    def __init__(self, tools: Toolbox):
        self.tools = tools
        try:
            import workflows

            self.workflows = workflows.load_all()
        except ImportError:  # pyyaml haipo
            self.workflows = {}
        self.claude = None
        if config.ANTHROPIC_API_KEY:
            from anthropic import Anthropic

            self.claude = Anthropic()

    # ---------- ngazi 1: patterns, bila LLM ----------
    @staticmethod
    def smalltalk(text: str) -> str | None:
        t = re.sub(r"[?!.,]+", " ", text.lower())
        t = SMALLTALK_STRIP.sub("", " ".join(t.split())).strip()
        for pat, reply in SMALLTALK:
            if pat.fullmatch(t):
                return reply
        return None

    def tier1(self, text: str) -> str | None:
        t = text.lower().strip()

        reply = self.smalltalk(text)
        if reply is not None:
            return reply

        reply = self.project_commands(text)
        if reply is not None:
            return reply

        if self.workflows:
            import workflows

            hit = workflows.match(text, self.workflows)
            if hit:
                return workflows.run(hit[0], self.tools, hit[1], interactive=True)

        if re.search(OPEN, t):
            for app, pat in APP_PATTERNS.items():
                if re.search(pat, t):
                    return self.tools.execute("open_app", {"app": app, "path": self._find_path(text)})

        if STATUS_RE.search(t):
            return self.tools.execute("system_status", {})

        m = REMEMBER_RE.match(text.strip())
        if m:
            fact = m.group(3).strip()
            return self.tools.execute("remember", {"key": fact[:60], "value": fact})

        m = SEARCH_RE.search(text)
        if m:
            return self.tools.execute("search_files", {"name": m.group(4)})

        clean = " ".join(re.sub(r"[?!.,]+", " ", t).split())
        clean = SMALLTALK_STRIP.sub("", clean).strip()
        clean = NUMBER_RE.sub(lambda m: str(NUMBER_WORDS[m.group(1)]), clean)
        for pat, tool, args in PC_PATTERNS:
            m = pat.fullmatch(clean)
            if m:
                return self.tools.execute(tool, args(m) if callable(args) else dict(args))
        m = CLOSE_RE.fullmatch(clean)
        if m and m["n"] not in NOT_APPS:
            name = m["n"]
            return self.tools.execute("close_app", {"name": CLOSE_ALIASES.get(name, name)})

        return None

    def project_commands(self, text: str) -> str | None:
        t = " ".join(re.sub(r"[?!,]+", " ", text.strip()).split())
        ex = self.tools.execute
        if m := REGISTER_RE.fullmatch(t):
            return ex("register_project", {"name": m["name"], "path": m["path"]})
        if LIST_PROJECTS_RE.fullmatch(t):
            return ex("list_projects", {})
        if m := OPEN_PROJECT_RE.fullmatch(t):
            proj = self.tools.memory.get_project(m["name"])
            if not proj:
                return f"Project '{m['name']}' haijasajiliwa. Sema: sajili project {m['name']}"
            return ex("open_app", {"app": "code", "path": proj["path"]})
        for rx, tool, extra in ((GIT_RE, "git_info", None), (TODO_RE, "list_todos", None), (TESTS_RE, "run_tests", None)):
            m = rx.fullmatch(t)
            if m and self.tools.memory.get_project(m["name"]):
                args = {"project": m["name"]}
                if tool == "git_info":
                    w = m.group(1).lower()
                    args["what"] = "log" if "log" in w or "commit" in w else "diff" if "diff" in w else "status"
                return ex(tool, args)
        return None

    def mentioned_project(self, text: str) -> dict | None:
        from code_tools import norm

        words = re.findall(r"[\w.-]+", text.lower())
        grams = words + [a + b for a, b in zip(words, words[1:])]
        normed = {norm(w) for w in grams}
        return next((p for p in self.tools.memory.list_projects() if norm(p["name"]) in normed), None)

    def coding_context(self, project: dict, text: str) -> tuple[str, list[str]]:
        """Faili zilizotajwa kwenye swali + git status, ndani ya kikomo. Inarudisha (context, vilivyokatwa)."""
        ct = self.tools.code
        names = [m.group(0) for m in FILE_TOKEN.finditer(text)]
        files = ct.find_files(project["name"], names) if names else []
        parts = [f"Project: {project['name']} ({project['stack'] or 'stack haijulikani'}) at {project['path']}",
                 ct.git_info(project["name"], "status")]
        cut: list[str] = []
        missing = [n for n in names if not any(str(f).lower().endswith(n.lower()) for f in files)]
        if missing:
            cut.append("sijapata: " + ", ".join(missing))
        total = sum(len(p) for p in parts)
        for f in files:
            body = ct.read_file(project["name"], str(f), limit=CODE_CONTEXT_FILE)
            if "[IMEKATWA" in body:
                cut.append(f"{f} (herufi {CODE_CONTEXT_FILE} za kwanza tu)")
            room = CODE_CONTEXT_TOTAL - total
            if room <= 500:
                cut.append(f"{f} (haikutumwa: kikomo cha {CODE_CONTEXT_TOTAL} kimefikiwa)")
                continue
            if len(body) > room:
                body = body[:room]
                cut.append(f"{f} (imekatwa kufikia kikomo cha jumla)")
            parts.append(f"--- {f} ---\n{body}")
            total += len(body)
        if cut:
            parts.append("NOTE: truncated/omitted: " + "; ".join(cut))
        return "\n\n".join(parts), cut

    @staticmethod
    def _find_path(text: str) -> str | None:
        """Path kamili (~/x, /x, URL), au jina la folder lililopo ndani ya PROJECT_ROOTS ("folder ya projects")."""
        m = PATH_RE.search(text)
        if m:
            return m.group(1)
        home = Path.home()
        roots = [Path(r).expanduser() for r in config.PROJECT_ROOTS]
        roots = [r for r in roots if r.is_dir()]
        for word in reversed(re.findall(r"[\w.-]+", text.lower())):
            if len(word) <= 2 or word in PATH_STOPWORDS:
                continue
            for root in roots:
                hit = None
                if root != home and root.name.lower() == word:
                    hit = root
                else:
                    hit = next((c for c in root.iterdir() if c.is_dir() and c.name.lower() == word), None)
                if hit:
                    return "~/" + str(hit.relative_to(home)) if hit.is_relative_to(home) else str(hit)
        return None

    # ---------- ngazi 2: local LLM ----------
    def local_chat(self, text: str, model: str | None = None) -> dict:
        """Ombi moja kwa Ollama (pia linatumiwa na bench/local_bench.py ili lipime kitu kile kile)."""
        r = requests.post(
            f"{config.OLLAMA_URL}/api/chat",
            json={
                "model": model or config.LOCAL_MODEL,
                "stream": False,
                "keep_alive": -1,  # model ibaki RAM, isipakiwe upya kila amri
                "options": {"num_predict": config.LOCAL_MAX_TOKENS, "temperature": config.LOCAL_TEMPERATURE},
                "messages": [
                    {"role": "system", "content": config.SYSTEM_PROMPT},
                    {"role": "user", "content": text},
                ],
                "tools": self.tools.ollama_schema(),
            },
            timeout=config.LOCAL_TIMEOUT,
        )
        r.raise_for_status()
        return r.json()

    def tier2(self, text: str) -> str:
        msg = self.local_chat(text)["message"]
        calls = msg.get("tool_calls") or []
        if calls:
            # Hatuiti LLM mara ya pili kufupisha matokeo: inaokoa sekunde kadhaa.
            # Kinga ya pili: hata model ikibuni jina la tool hatari, tier 2 haiiendeshi.
            safe = self.tools.safe_names()
            return "\n".join(
                self.tools.execute(c["function"]["name"], c["function"].get("arguments"))
                if c["function"]["name"] in safe
                else f"Tool '{c['function']['name']}' hairuhusiwi bila mtandao (tier 2)."
                for c in calls
            )
        return msg.get("content", "").strip() or "Sijaelewa amri hiyo."

    # ---------- ngazi 3: Claude ----------
    def tier3(self, text: str, extra_context: str = "") -> str:
        facts = self.tools.memory.all_facts()
        system = config.SYSTEM_PROMPT
        if extra_context:
            system += "\n\nProject context (read-only, may be truncated):\n" + extra_context
        if facts:
            system += "\n\nKnown facts about the user:\n" + "\n".join(f"- {k}: {v}" for k, v in facts)

        messages = self._context_messages() + [{"role": "user", "content": text}]
        for _ in range(6):  # kikomo cha mizunguko ya tools
            resp = self.claude.messages.create(
                model=config.CLOUD_MODEL,
                max_tokens=1500,
                system=system,
                tools=self.tools.anthropic_schema(),
                messages=messages,
            )
            if resp.stop_reason != "tool_use":
                return "".join(b.text for b in resp.content if b.type == "text").strip()
            messages.append({"role": "assistant", "content": resp.content})
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {"type": "tool_result", "tool_use_id": b.id, "content": self.tools.execute(b.name, b.input)}
                        for b in resp.content
                        if b.type == "tool_use"
                    ],
                }
            )
        return "Nimefikia kikomo cha hatua. Jaribu kugawa ombi."

    def _context_messages(self) -> list[dict]:
        """Ngazi 3 pekee: mazungumzo CONTEXT_EXCHANGES ya mwisho kutoka history."""
        msgs: list[dict] = []
        for user, reply in self.tools.memory.recent_exchanges(config.CONTEXT_EXCHANGES):
            msgs.append({"role": "user", "content": user})
            msgs.append({"role": "assistant", "content": reply})
        return msgs

    # ---------- uamuzi ----------
    def handle(self, text: str) -> tuple[str, str]:
        reply = self.tier1(text)
        if reply is not None:
            return reply, "pattern"

        # Swali la code kuhusu project iliyosajiliwa -> Claude pamoja na faili husika.
        project = self.mentioned_project(text)
        if project and (CODE_WORDS.search(text) or FILE_TOKEN.search(text)):
            if not self.claude:
                return "Swali la code linahitaji Claude (tier 3), ambayo haipo sasa.", "none"
            context, cut = self.coding_context(project, text)
            try:
                answer = self.tier3(text, extra_context=context)
            except Exception as e:
                return f"Claude imeshindwa: {e}", "error"
            if cut:
                answer += "\n\n(Context iliyokatwa: " + "; ".join(cut) + ")"
            return answer, "claude"

        ref = REFERENCE_RE.search(text)
        if ref:
            english = ref.group(1).lower() in ENGLISH_REF
            if self.claude:
                try:
                    return self.tier3(text), "claude"
                except Exception as e:
                    print(f"  (Claude imeshindwa: {e})")
            if english:
                return "I can't tell what that refers to without Claude (offline). Please say the full command.", "none"
            return "Siwezi kujua unarejelea nini bila Claude (tier 3 haipo). Tafadhali sema amri kamili.", "none"

        wants_cloud = bool(COMPLEX_RE.search(text)) or len(text.split()) > 25
        if wants_cloud and self.claude:
            try:
                return self.tier3(text), "claude"
            except Exception as e:
                print(f"  (Claude imeshindwa: {e}; najaribu local)")

        try:
            return self.tier2(text), "local"
        except Exception as e:
            if self.claude:
                return self.tier3(text), "claude"
            return f"Local model imeshindwa: {e}", "error"

    def warmup(self) -> None:
        """Pakia model RAM mapema ili amri ya kwanza isichelewe."""
        try:
            requests.post(
                f"{config.OLLAMA_URL}/api/generate",
                json={"model": config.LOCAL_MODEL, "prompt": "", "keep_alive": -1},
                timeout=120,
            )
        except Exception:
            pass
