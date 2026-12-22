"""Model backends. Local first: Ollama and OpenAI-compatible local servers keep every text on this computer.

- OllamaBackend calls a model served by Ollama, so text never leaves the machine.
- LocalBackend calls any other OpenAI-compatible server (LM Studio, llama.cpp, Jan, vLLM), also local.
- detect_local() finds which of these servers are running and which models they offer.
- AnthropicBackend calls the Claude API (cloud: needs a key and the `anthropic` package; opt-in in the app).
- CloudBackend calls another cloud provider's OpenAI-compatible API (OpenAI, Gemini, Mistral, Azure OpenAI,
  OpenRouter; providers.py) with the person's key: LocalBackend's request, sent to the provider over HTTPS.
- Every backend says which cloud provider it is (`provider`; None: it reads on this computer), for access.py.
- BaselineBackend is a keyword heuristic with the same output format. It runs offline, drives the tests,
  and gives a floor that any model has to beat on the gold set.
- The file queue (tasks export / tasks import) lets any outside worker answer tasks, including Claude in a chat.
"""
from __future__ import annotations

import contextvars
import json
import os
import re
from typing import Protocol

from . import providers, taskkinds
from .textutil import content_words, overlap, split_sentences


class Backend(Protocol):
    name: str

    def complete(self, kind: str, system: str, user: str, model: str, payload: dict) -> str: ...


class BackendError(RuntimeError):
    """A problem the user can fix (server not running, model missing, key wrong, context too small)."""


class AnswerError(BackendError):
    """0.14.3: the model answered, but this answer cannot be used (cut off at the length limit, stuck writing blank
    space), and asking again may do better. Unlike a connection or settings problem (a full context, reasoning that
    uses up the whole allowance: BackendError, said at once) this is a rejected attempt of the task: it is stored
    with the problem and asked again (`tasks.run_one`), so a check goes on with its other parts. `text` is what the
    model wrote before it was stopped. A subclass of BackendError, so code that only knows that still stops on it."""

    def __init__(self, message: str, text: str = ""):
        super().__init__(message)
        self.text = text or ""


class MemoryShort(BackendError):
    """0.13.11: a local model was not started, as this computer has clearly too little memory free for it now.
    Loading it anyway pushes every other program into swap, which can all but freeze the computer."""

    def __init__(self, model: str, need: int, free: int):
        self.model, self.need, self.free = model, int(need), int(free)
        super().__init__(f"{model} was not started: it needs about {_gb(need)} of memory, and this computer has "
                         f"about {_gb(free)} free now, so starting it would make the computer very slow. Close "
                         "programs you do not need (a web browser with many tabs takes a lot) and try again, or choose "
                         "a smaller local model in Settings → AI.")


def _gb(n: int) -> str:
    return f"{n / (1 << 30):.1f} GB"


# 0.13.11: the working memory a model needs per token of context (its KV cache), roughly: 64 KiB, so 1 GB at 16,384
# tokens. Some models need more (qwen3:8b about 2.4 GB at 16,384), so a model's need is a lower bound: the check
# stops only a model that clearly cannot fit, such as a 7.6 GB model with 2.7 GB free.
KV_BYTES_PER_TOKEN = 64 * 1024
# I6: the memory guard of long local runs (OllamaBackend._guard): free the model's memory once it has grown this much
# past its first reading, or when free memory falls below this share; every GUARD_EVERY requests on MLX when Ollama
# does not say what it holds
GUARD_GROW_MIN = int(1.5 * (1 << 30))
GUARD_GROW_SHARE = 0.10
GUARD_FREE_SHARE = 0.20
GUARD_EVERY = 20
# "short of free memory" frees only an MLX model that has grown at least this much past its first reading (unloading a
# llama.cpp build, or a model on a graphics card, frees nothing that grows); and nothing is freed again within
# GUARD_COOLDOWN requests of the last free (each free costs a reload of about 3 s and the prompt cache)
GUARD_SHORT_GROWN = int(0.5 * (1 << 30))
GUARD_COOLDOWN = 5


def _windows_memory():
    """Windows' memory status (GlobalMemoryStatusEx), or None."""
    import ctypes

    class _Status(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    st = _Status()
    st.dwLength = ctypes.sizeof(_Status)
    return st if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)) else None  # type: ignore[attr-defined]


def free_memory() -> int | None:
    """Bytes of memory this computer can give a new program now without pushing others into swap, or None when it
    cannot tell. macOS: free, speculative and inactive pages (vm_stat); Linux: MemAvailable; Windows: the available
    physical memory."""
    import subprocess
    import sys

    try:
        if sys.platform == "darwin":
            out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout  # console: macOS
            m = re.search(r"page size of (\d+) bytes", out)
            pages = {k.strip().lower(): int(v) for k, v in re.findall(r"^Pages ([^:]+):\s+(\d+)\.", out, re.M)}
            if not m or "free" not in pages:
                return None
            return int(m.group(1)) * sum(pages.get(k, 0) for k in ("free", "speculative", "inactive"))
        if sys.platform.startswith("linux"):
            with open("/proc/meminfo", encoding="ascii") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1]) * 1024
            return None
        if os.name == "nt":
            st = _windows_memory()
            return int(st.ullAvailPhys) if st else None
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
        return None
    return None


def total_memory() -> int | None:
    """Bytes of memory this computer has (None when it cannot tell)."""
    try:
        if os.name == "nt":
            st = _windows_memory()
            return int(st.ullTotalPhys) if st else None
        return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except (AttributeError, ValueError, OSError):
        return None


class _BudgetReached(Exception):
    """A model reached its reasoning budget before starting its answer (handled inside OllamaBackend)."""

    def __init__(self, thinking: str):
        super().__init__("reasoning budget reached")
        self.thinking = thinking



_DIRECT = None   # the opener for this computer (`direct_open`), made at its first use


def direct_open(req, *args, **kwargs):
    """Hunt phase 1: open an address on this computer without any proxy. urllib's own urlopen hands every request to
    the proxy the environment (http_proxy) or the system's settings name, and neither exempts 127.0.0.1 unless the
    person listed it, so the passages of documents marked Only a local AI went to the proxy, another computer, with
    every request to the local model. This computer is never behind a proxy (bibliography.py and sync/_web.py do the
    same). Callers decide that the address is this computer (`local_urlopen`)."""
    global _DIRECT
    if _DIRECT is None:
        from urllib.request import ProxyHandler, build_opener

        _DIRECT = build_opener(ProxyHandler({}))
    return _DIRECT.open(req, *args, **kwargs)


def local_urlopen(req, *args, **kwargs):
    """0.19.10: urlopen for model servers on this computer. Windows looks "localhost" up as ::1 (IPv6) first, while
    Ollama, like most model servers, listens on 127.0.0.1 only, and Windows reports a refused connection only after
    about two seconds of trying again. So every request to http://localhost:… waited two seconds there, and the quick
    looks for a running server (0.6 s) never saw Ollama: the card kept saying "Starting Ollama…" or "not running"
    while Ollama ran. A request for localhost goes to 127.0.0.1 first, and to localhost as given only when nothing
    listens there (a server on ::1 alone). An address on this computer (providers.on_this_computer: localhost or a
    loopback address) is opened without a proxy, on both tries (`direct_open`); any other address (a model server on
    another computer, which counts as a provider) is opened as it is, through the proxy the system names."""
    from urllib.error import URLError
    from urllib.parse import urlsplit, urlunsplit
    from urllib.request import Request, urlopen

    if not isinstance(req, Request):
        req = Request(req)
    parts = urlsplit(req.full_url)
    if not providers.on_this_computer(req.full_url):
        return urlopen(req, *args, **kwargs)
    if (parts.hostname or "").lower() != "localhost":
        return direct_open(req, *args, **kwargs)
    user, at, _ = parts.netloc.rpartition("@")
    netloc = f"{user}{at}127.0.0.1" + (f":{parts.port}" if parts.port else "")
    v4 = Request(urlunsplit(parts._replace(netloc=netloc)), data=req.data, headers=dict(req.header_items()),
                 method=req.get_method())
    try:
        return direct_open(v4, *args, **kwargs)
    except URLError as e:
        if not isinstance(e.reason, ConnectionRefusedError):
            raise
    return direct_open(req, *args, **kwargs)


def _read_lines(opener, req, *, stall_timeout: float, timeout: float, t0: float, should_stop, report, on_line,
                stalled, slow, whole_body: bool = False) -> None:
    """The plumbing both streaming backends share (0.17.2; it was written out twice): one request, read by a thread
    that hands every line to this one, so a Stop, a silence or a total time limit is noticed even while the server
    sends nothing. `on_line(raw)` takes each line and returns True when the answer is complete; `report()` shows
    progress; `stalled()` and `slow()` give the error to raise after `stall_timeout` seconds without a line and
    after `timeout` seconds in all (each backend words them for its own server). With `whole_body`, a response that
    cannot be iterated (a server that ignores "stream") is handed over as one line. The response is closed when this
    returns or raises, and at once if a Stop came before the server had answered the headers (0.11.1). Anything the
    request raises is raised here."""
    import queue
    import threading
    import time

    q: queue.Queue = queue.Queue()
    held: dict = {}

    def reader():
        try:
            with opener(req, timeout=stall_timeout) as resp:
                held["resp"] = resp
                if held.get("stopped"):  # stopped while the model was still reading the prompt (0.11.1)
                    return
                if not whole_body or (hasattr(resp, "__iter__") and not hasattr(resp, "_fake_whole")):
                    for line in resp:
                        q.put(("line", line))
                else:
                    q.put(("line", resp.read()))
            q.put(("end", None))
        except Exception as e:  # handed to the waiting thread, which turns it into a readable message
            q.put(("error", e))

    last = time.time()
    threading.Thread(target=reader, daemon=True).start()
    try:
        while True:
            if should_stop and should_stop():
                raise BackendError("Stopped.")
            try:
                what, val = q.get(timeout=1.0)
            except queue.Empty:
                report()
                if time.time() - last > stall_timeout:
                    raise stalled()
                if time.time() - t0 > timeout:
                    raise slow()
                continue
            if what == "error":
                raise val
            if what == "end":
                return
            last = time.time()
            if on_line(val):
                return
            # hunt phase 1: the total limit holds while lines keep coming too (a server that streams a token a
            # second ran past it: only a silence looked at it), for every backend that reads through here
            if last - t0 > timeout:
                raise slow()
    finally:
        # Ollama answers the headers with the first token, so a Stop before that finds no response to close: the
        # flag makes the reader close it as soon as it arrives, so the model does not go on generating
        held["stopped"] = True
        try:
            if held.get("resp") is not None:
                held["resp"].close()
        except Exception:
            pass


JUDGING = taskkinds.NameSet(lambda k: k.judging)   # the task kinds where reasoning can help: judging excerpts


def estimate_tokens(text: str) -> int:
    """Rough upper estimate. English runs about 4 characters a token; PDF text and numbers need more tokens."""
    return int(len(text) / 3.5) + 1


# Longest answer each task kind needs, in tokens. A reasoning model gets THINK_ALLOWANCE on top for its reasoning.
# Without a cap a model that loops (endless blank space in the JSON, or reasoning that never ends) runs until the
# context is full, which on a laptop takes longer than any timeout.
OUTPUT_CAP = taskkinds.Table("output_cap")  # 0.13.6: a view of the registry (taskkinds.py)
DEFAULT_SEED = 42   # sent with every request (0.7): with temperature 0 the same input gives the same answer
THINK_ALLOWANCE = 4096

# Context lengths "auto" chooses from. The model's working memory (the KV cache) grows with the context length:
# for qwen3:8b about 1.2 GB at 8,192 tokens and 2.4 GB at 16,384, so the smallest length that fits is used.
CONTEXT_TIERS = (8192, 12288, 16384, 32768)
CONTEXT_MARGIN = 512   # tokens kept free on top of the estimate (chat template, rounding)


def prompt_room(be, settings: dict, kind: str) -> int | None:
    """The characters a prompt of this kind may hold for a reader that has a context length (`num_ctx`: a model on this
    computer), less a retry's problems; None for one that has none (Claude). It is what the context length leaves after
    the instructions, the answer and its reasoning, in characters as `estimate_tokens` counts them. A context length set
    to automatic is raised here to the one this kind of task needs; one the person set stays."""
    n = getattr(be, "num_ctx", None)
    if not n:
        return None
    from . import home, prompts

    if str(settings.get("num_ctx", "auto")).lower() == "auto":
        be.num_ctx = max(int(n), home.context_plan(settings, (kind,))["num_ctx"])
    think, only, budget = home.thinking(settings)
    reasons = think is not False and (only is None or kind in only)   # unknown ("default") counts as reasoning
    room = int(be.num_ctx) - estimate_tokens(prompts.system_prompt(kind)) - OUTPUT_CAP.get(kind, 2000) \
        - ((2 * budget + 64 if budget else THINK_ALLOWANCE) if reasons else 0) - CONTEXT_MARGIN
    return int(room * 3.5) - 1600


def fit_context(tokens: int) -> int:
    """The smallest context length of CONTEXT_TIERS that holds `tokens` (the largest tier when none does)."""
    for n in CONTEXT_TIERS:
        if tokens + CONTEXT_MARGIN <= n:
            return n
    return CONTEXT_TIERS[-1]


def is_chat_model(name: str) -> bool:
    """False for embedding and reranking models, which cannot answer tasks."""
    return not re.search(r"embed|bge-|e5-|minilm|rerank", name or "", re.I)


def _anthropic_install_hint() -> str:
    """How to add the Claude API's package to this copy (0.11.1: the one-line install has no pip to speak of)."""
    try:
        from .installation import kind
        k = kind()
    except Exception:  # noqa: BLE001
        k = "pip"
    if k == "script":
        from . import __version__
        from .installation import REPO

        url = f"https://github.com/{REPO}/releases/download/v{__version__}/enlens_claims-{__version__}-py3-none-any.whl"
        return ("The Claude API needs one more package, which the one-line install leaves out. In a terminal run: "
                f"uv tool install --force --python 3.12 \"enlens-claims[connector,fast,pdfminer,ocr,anthropic] @ {url}\" "
                "then quit ENLENS and open it again.")
    return "Install the API extra: pip install 'enlens-claims[anthropic]' (in ENLENS's own Python)."


class AnthropicBackend:
    """The Claude API. The system prompt is cached, so repeated tasks of one kind pay for it once."""

    name = "anthropic"
    provider = providers.ANTHROPIC

    def __init__(self, api_key: str | None = None, max_tokens: int = 8000, client=None, base_url: str | None = None,
                 timeout: float = 600):
        if client is None:
            try:
                import anthropic
            except ImportError as e:  # pragma: no cover - depends on the environment
                raise BackendError(_anthropic_install_hint()) from e
            key = api_key or os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                raise BackendError("No Claude API key. Enter one in Settings or set ANTHROPIC_API_KEY.")
            # one retry at most (0.11.1): with the SDK's default of two, a hung connection held a task for up to
            # three times the timeout, and a Stop pressed in the app took effect only when the call returned
            kw = {"api_key": key, "timeout": timeout, "max_retries": 1}
            if base_url:
                kw["base_url"] = base_url
            client = anthropic.Anthropic(**kw)
        self.client = client
        self.max_tokens = max_tokens

    def complete(self, kind: str, system: str, user: str, model: str, payload: dict) -> str:
        try:
            msg = self.client.messages.create(
                model=model,
                max_tokens=self.max_tokens,
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user}],
            )
        except Exception as e:  # the SDK's error classes vary by version; keep the message
            raise BackendError(_anthropic_message(e, model)) from e
        return "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")

    def check(self, model: str | None = None) -> dict:
        """Cheap connection test: list models (no tokens used). Says whether `model` is available."""
        try:
            page = self.client.models.list(limit=100)
            ids = [m.id for m in getattr(page, "data", page)]
        except Exception as e:
            raise BackendError(_anthropic_message(e, model or "")) from e
        out = {"ok": True, "models": ids}
        if model:
            out["model_available"] = model in ids
        return out


def _anthropic_message(e: Exception, model: str) -> str:
    text = str(e)
    status = getattr(e, "status_code", None)
    if status == 401 or "authentication" in text.lower():
        return "The Claude API rejected the key. Check it in Settings."
    if status == 404 or "not_found" in text.lower():
        return f"The Claude API does not know the model {model!r}. Check the model name in Settings."
    if status == 429:
        return "The Claude API is rate-limiting this key. Wait a minute and try again."
    if "connect" in text.lower():
        return "Could not reach the Claude API. Check the internet connection."
    return f"Claude API error: {text[:300]}"


class OllamaBackend:
    """A model served by Ollama on this computer (or another one you trust), through Ollama's own API.

    - The context length is set on every request (`num_ctx`). Ollama otherwise uses a small default and cuts longer
      prompts without warning; the extraction prompt alone is about 10,000 tokens.
    - The answer is constrained to the task's JSON schema (`format`), so even small models return valid JSON.
      Every answer is still validated and quote-checked like any other.
    - One context length for all tasks: changing it between requests makes Ollama reload the model.
    """

    name = "ollama"

    @property
    def provider(self) -> str | None:
        """None on this computer; on another computer the provider of its address (`other` for a lab's server)."""
        return providers.of_url(self.base_url)

    def __init__(self, base_url: str | None = None, num_ctx: int = 16384, think: bool | None = None,
                 keep_alive: str = "15m", timeout: int = 1800, opener=None,
                 stall_timeout: int = 600, think_kinds: frozenset | set | None = None, think_budget: int = 0,
                 seed: int | None = DEFAULT_SEED):
        url = (base_url or os.environ.get("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
        if not url.startswith("http"):
            url = "http://" + url
        self.base_url = url[:-3] if url.endswith("/v1") else url
        self.num_ctx = int(num_ctx)
        self.think = think
        self.think_kinds = frozenset(think_kinds) if think_kinds is not None else None  # reason for these kinds only
        self.think_budget = int(think_budget or 0)  # reasoning tokens before the model is asked to answer (0: none)
        self.keep_alive = keep_alive
        self.timeout = timeout
        self.stall_timeout = stall_timeout   # longest silence: loading the model and reading a long prompt included
        self.progress = None                 # optional callable(info) while an answer streams in
        self.should_stop = None              # optional callable() -> bool, checked every second: True stops the call
        # 0.13.11: refuse to load a model this computer has clearly no room for now (MemoryShort). The app turns it on
        # for the local model that reads documents marked Only a local AI (home.make_restricted_backend), which
        # starts beside Claude without being asked; the memory measured is this computer's.
        self.memory_guard = False
        self._caps: dict[str, list[str] | None] = {}
        self.seed = seed
        self._digests: dict[str, str] = {}
        self._woken = False                  # 0.19.15: Ollama was started (or found running) for a request already
        # I6: the memory guard of long runs (`_guard`): on for the app's backends (home._ollama); the model's memory
        # after its first answer, the requests answered, and what /api/tags says of each model (runner, quantisation)
        self.memory_watch = False
        self._base_vram: dict[str, int] = {}
        self._requests = 0
        self._details: dict[str, dict] = {}
        self._version: str | None = None
        self.freed = 0                       # how often the guard freed the memory in this run
        self._freed_at: int | None = None    # the request count at the last free (the cooldown)
        self.on_freed = None                 # optional callable(str) told when it did (the job's log line)
        if opener is None:
            opener = local_urlopen   # 0.19.10: 127.0.0.1 before ::1 (Windows)
        self.opener = opener

    def wake(self) -> None:
        """0.19.15: start Ollama on this computer when it is not running, at the first request of a model only: ENLENS
        no longer starts it when it opens, and a chat model is asked only after a person's click (in the app, the job's
        local gate). Once per backend; not with an opener of the caller's own (a test's stand-in)."""
        if self._woken or self.opener is not local_urlopen:
            return
        from .ollama_setup import wake

        with _WAKE_LOCK:   # two requests at once: the second waits for the first's start, not beside it
            if not self._woken:
                # only once it answers: a start stopped or timed out is tried again at the next request
                self._woken = wake(self.base_url, should_stop=lambda: bool(self.should_stop and self.should_stop()))

    def digest(self, model: str) -> str | None:
        """The digest Ollama reports for the model (/api/tags): the exact weights, whatever the tag points to."""
        if model not in self._digests:
            try:
                for m in self._call("/api/tags", timeout=10).get("models", []):
                    name = m.get("name") or m.get("model")
                    if name and m.get("digest"):
                        self._digests[name] = m["digest"]
            except BackendError:
                return None
        return self._digests.get(model) or self._digests.get(f"{model}:latest")

    def _can_think(self, model: str) -> bool | None:
        """Whether the model reports the thinking capability (None when Ollama does not say)."""
        if model not in self._caps:
            try:
                self._caps[model] = self.model_info(model).get("capabilities") or None
            except BackendError:
                return None  # not cached: Ollama may just be starting
        caps = self._caps[model]
        return None if caps is None else "thinking" in caps

    # -- plumbing -------------------------------------------------------------------------------
    def _call(self, path: str, body: dict | None = None, timeout: int | None = None) -> dict:
        from urllib.error import HTTPError, URLError
        from urllib.request import Request

        data = json.dumps(body).encode() if body is not None else None
        req = Request(f"{self.base_url}{path}", data=data, method="POST" if body is not None else "GET",
                      headers={"Content-Type": "application/json"})
        try:
            with self.opener(req, timeout=timeout or self.timeout) as resp:
                return json.loads(resp.read().decode() or "{}")
        except HTTPError as e:
            detail = ""
            try:
                detail = json.loads(e.read().decode()).get("error", "")
            except Exception:
                pass
            if e.code == 404 and body and body.get("model"):
                raise BackendError(f"Ollama has no model {body['model']!r}. Install it with: ollama pull {body['model']}") from e
            raise BackendError(f"Ollama returned an error ({e.code}): {detail or e.reason}") from e
        except (URLError, ConnectionError, TimeoutError) as e:
            reason = getattr(e, "reason", e)
            if "timed out" in str(reason).lower():
                raise BackendError(f"Ollama did not answer within {timeout or self.timeout} seconds. "
                                   "The model may be too large for this computer.") from e
            raise BackendError(f"Could not reach Ollama at {self.base_url}. Start the Ollama app, or run `ollama serve`.") from e

    # -- tasks ----------------------------------------------------------------------------------
    def _think_for(self, kind: str) -> bool | None:
        """Reasoning for this task kind: on/off, or None for the model's default. With `think_kinds`, reasoning is on
        for those kinds only (judging excerpts) and off for the rest (splitting a hypothesis, search words)."""
        if self.think_kinds is not None:
            return kind in self.think_kinds
        return self.think

    def complete(self, kind: str, system: str, user: str, model: str, payload: dict) -> str:
        """Stream the answer, so a stuck model is noticed early and progress can be shown while it works.

        The answer is read in a background thread; this thread wakes every second to report progress (through
        `self.progress`, if set) and to enforce the limits. Stopping early closes the connection, which makes Ollama
        stop generating.

        With a reasoning budget (`think_budget` tokens), a model that is still reasoning when it reaches the budget
        is stopped and asked again, without reasoning, to answer at once; its reasoning so far goes along as notes.
        A task with reasoning then takes a bounded time, and the answer is not lost to the output cap.
        """
        import time

        from .schema import output_schema

        self.wake()   # 0.19.15: Ollama starts here, for this request, not before
        if self.opener is local_urlopen:
            note_used(self.base_url, model)   # 0.19.15: its job's Stop lets go of it
        can_think = self._can_think(model)
        want = self._think_for(kind)
        thinks = want is True or (want is None and can_think is True)
        budget = int(self.think_budget or 0) if thinks else 0
        allowance = (budget + 64 if budget else THINK_ALLOWANCE) if thinks else 0
        answer_cap = OUTPUT_CAP.get(kind, 2000)
        if kind == "point":   # I6: the pointer's limit follows its number of excerpts (pointing.cap)
            from .pointing import cap as point_cap

            answer_cap = point_cap(len(payload.get("passages") or []))
        cap = answer_cap + allowance
        prompt_tokens = estimate_tokens(system) + estimate_tokens(user)
        need = prompt_tokens + cap + budget  # a forced answer carries the reasoning so far as notes
        if need > self.num_ctx:
            hint = " or switch reasoning off" if thinks else ""
            raise BackendError(f"This task needs about {need:,} tokens of context, but the context length is "
                               f"{self.num_ctx:,}. Raise it in Settings{hint}.")
        body = {"model": model, "stream": True, "format": output_schema(kind, payload), "keep_alive": self.keep_alive,
                "options": {"temperature": 0, "num_ctx": self.num_ctx, "num_predict": cap,
                            **({"seed": int(self.seed)} if self.seed is not None else {})},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if want is not None and can_think is not False:
            body["think"] = want  # sent only to models that can think; others may reject the field
        info = {"task": kind, "model": model, "phase": "waiting", "prompt_tokens": prompt_tokens, "thinking_tokens": 0,
                "answer_tokens": 0, "seconds": 0.0, "first_token_after": None, "rate": None, "tail": "", "cap": cap,
                "thinks": thinks, "budget": budget or None, "budget_reached": False, "memory_freed": self.freed}
        t0 = time.time()
        self._report(info, t0, force=True)  # 0.13.11: said before loading starts, not after the first second
        self._guard(model)   # I6: frees the model's memory when its runner's cache has grown (it reloads for this request)
        self.check_memory(model)
        try:
            content, final = self._stream(body, model, info, t0, budget)
        except _BudgetReached as b:
            info["budget_reached"] = True
            info["phase"] = "writing"
            notes = b.thinking[-6 * budget:].strip()
            forced = {**body, "options": {**body["options"], "num_predict": answer_cap},
                      "messages": [{"role": "system", "content": system},
                                   {"role": "user", "content": user + "\n\nYOUR REASONING SO FAR (notes for yourself; "
                                    "quote only from the passages above, never from these notes):\n" + notes +
                                    "\n\nStop reasoning now and give your answer in the required format."}]}
            if can_think is not False:
                forced["think"] = False
            cap = answer_cap
            content, final = self._stream(forced, model, info, t0, 0)

        text = "".join(content)
        ns = 1e9
        stats = {"load_seconds": (final.get("load_duration") or 0) / ns,
                 "prompt_tokens": final.get("prompt_eval_count"), "prompt_seconds": (final.get("prompt_eval_duration") or 0) / ns,
                 "output_tokens": final.get("eval_count"), "output_seconds": (final.get("eval_duration") or 0) / ns,
                 "total_seconds": time.time() - t0, "thinking_tokens": info["thinking_tokens"],
                 "budget_reached": info["budget_reached"]}
        self.last_stats = stats
        self._requests += 1
        info.update(phase="done", stats=stats)
        self._report(info, t0, force=True)
        evaluated = int(final.get("prompt_eval_count") or 0)
        # a setting to change (the context length, reasoning): said at once, not asked again
        if evaluated and evaluated >= self.num_ctx - 16:
            raise BackendError(f"Ollama filled the whole context ({evaluated:,} tokens), so the prompt was probably cut. "
                               "Raise the context length in Settings.")
        if final.get("done_reason") == "length":
            if not text.strip():
                raise BackendError(f"{model} used its whole allowance of {cap:,} tokens on reasoning without answering. "
                                   "Give reasoning a budget, or switch it off, in Settings, or choose another model.")
            # 0.14.3: a problem of this one answer (AnswerError): the task records a rejected attempt, asked again
            raise AnswerError(f"{model}'s answer was cut off at {cap:,} tokens, far longer than this task needs; the "
                              "model is probably repeating itself. Try again or choose another model.", text)
        return text

    def _report(self, info: dict, t0: float, force: bool = False) -> None:
        import time

        if not force and time.time() - info.get("_last_report", 0.0) < 1.0:
            return
        info["_last_report"] = time.time()
        info["seconds"] = time.time() - t0
        made = info["thinking_tokens"] + info["answer_tokens"]
        if made and info["first_token_after"] is not None:
            spent = info["seconds"] - info["first_token_after"]
            info["rate"] = made / spent if spent > 0.5 else None
        if self.progress:
            try:
                self.progress({k: v for k, v in info.items() if not k.startswith("_")})
            except Exception:
                pass  # a display problem must never stop the model

    def _stream(self, body: dict, model: str, info: dict, t0: float, budget: int) -> tuple[list[str], dict]:
        """One streamed request: the answer's pieces and Ollama's final chunk. Raises _BudgetReached when the model
        has reasoned for `budget` tokens without starting its answer."""
        import time
        from urllib.error import HTTPError
        from urllib.request import Request

        req = Request(f"{self.base_url}/api/chat", data=json.dumps(body).encode(), method="POST",
                      headers={"Content-Type": "application/json"})
        slow = (f"{model} was still answering after {self.timeout} seconds. It is too slow on this computer for this "
                "task: give reasoning a budget or switch it off in Settings, or choose a smaller model.")
        content: list[str] = []
        thinking: list[str] = []
        thought = 0
        final: dict = {}

        def silent() -> BackendError:
            said = "before starting its answer" if info["phase"] == "waiting" else "in the middle of its answer"
            return BackendError(f"{model} sent nothing for {self.stall_timeout} seconds {said}. The computer may "
                                "be short of memory (check Activity Monitor), or the model is too large for it.")

        def on_line(val) -> bool:
            nonlocal thought, final
            if not val.strip():
                return False
            try:  # a line that does not parse (cut in two, or not JSON at all) is skipped, as LocalBackend does
                chunk = json.loads(val)
            except (json.JSONDecodeError, UnicodeDecodeError):
                return False
            if not isinstance(chunk, dict):
                return False
            if chunk.get("error"):
                raise BackendError(f"Ollama stopped with an error: {chunk['error']}")
            if info["first_token_after"] is None:
                info["first_token_after"] = time.time() - t0
            # hunt phase 1.5: a chunk of another shape (a "message" that is no object, a piece that is no text) is
            # skipped as a line that does not parse is; it raised AttributeError out of `complete`, past every handler
            msg = chunk.get("message")
            msg = {k: v for k, v in msg.items() if isinstance(v, str)} if isinstance(msg, dict) else {}
            if msg.get("thinking"):
                info["thinking_tokens"] += 1
                thought += 1
                info["phase"] = "thinking"
                thinking.append(msg["thinking"])
                info["tail"] = "".join(thinking[-80:])[-400:]
                if budget and thought >= budget and not content:
                    raise _BudgetReached("".join(thinking))
            if msg.get("content"):
                content.append(msg["content"])
                info["answer_tokens"] += 1
                info["phase"] = "writing"
                info["tail"] = "".join(content)[-400:]
            if info["answer_tokens"] > 50 and len("".join(content[-60:]).strip()) == 0:
                raise AnswerError(f"{model} got stuck writing blank space instead of an answer (a known problem of "
                                  "some models with fixed-format answers). Try again, switch reasoning off, or "
                                  "choose another model.", "".join(content))
            if time.time() - t0 > self.timeout:
                raise BackendError(slow)
            self._report(info, t0)
            if chunk.get("done"):
                final = chunk
                return True
            return False

        try:
            _read_lines(self.opener, req, stall_timeout=self.stall_timeout, timeout=self.timeout, t0=t0,
                        should_stop=self.should_stop, report=lambda: self._report(info, t0), on_line=on_line,
                        stalled=silent, slow=lambda: BackendError(slow))
        except HTTPError as e:
            detail = ""
            try:
                detail = json.loads(e.read().decode()).get("error", "")
            except Exception:
                pass
            if e.code == 404:
                raise BackendError(f"Ollama has no model {model!r}. Install it with: ollama pull {model}") from e
            raise BackendError(f"Ollama returned an error ({e.code}): {detail or e.reason}") from e
        except (BackendError, _BudgetReached):
            raise
        except (TimeoutError, OSError) as e:
            if "timed out" in str(e).lower() or isinstance(e, TimeoutError):
                raise silent() from e
            raise BackendError(f"Could not reach Ollama at {self.base_url}. Start the Ollama app, or run `ollama serve`.") from e
        return content, final

    # -- information ----------------------------------------------------------------------------
    def version(self) -> str:
        return self._call("/api/version", timeout=10).get("version", "")

    def models(self) -> list[str]:
        return sorted(m.get("name") or m.get("model", "") for m in self._call("/api/tags", timeout=10).get("models", []))

    def loaded(self, timeout: float = 10) -> list[str]:
        """Models Ollama holds in memory right now (`/api/ps`), most recently used first."""
        rows = self._call("/api/ps", timeout=timeout).get("models", []) or []
        rows = sorted(rows, key=lambda m: str(m.get("expires_at") or ""), reverse=True)
        return [m.get("name") or m.get("model", "") for m in rows if m.get("name") or m.get("model")]

    def inventory(self, timeout: float = 10) -> dict:
        """The models this server offers (`models`), the ones in memory now (`loaded`) and when each was pulled
        (`modified`, ISO times), for choosing a default model without loading anything extra."""
        tags = [m for m in self._call("/api/tags", timeout=timeout).get("models", []) if not m.get("remote_host")]
        names = sorted(m.get("name") or m.get("model", "") for m in tags)
        try:
            loaded = self.loaded(timeout)
        except BackendError:
            loaded = []
        return {"models": names, "loaded": [m for m in loaded if m in names],
                "modified": {(m.get("name") or m.get("model", "")): str(m.get("modified_at") or "") for m in tags}}

    @staticmethod
    def _same(a: str, b: str) -> bool:
        def full(n: str) -> str:
            return n if ":" in n else f"{n}:latest"

        return bool(a) and bool(b) and full(a) == full(b)

    def memory_need(self, model: str) -> int | None:
        """About how many bytes the model takes in memory at this context length: its weights (the size Ollama lists)
        and its working memory (KV_BYTES_PER_TOKEN a token). None when Ollama does not say its size."""
        try:
            rows = self._call("/api/tags", timeout=10).get("models", []) or []
        except BackendError:
            return None
        size = next((int(m.get("size") or 0) for m in rows
                     if self._same(m.get("name") or m.get("model") or "", model)), 0)
        return size + self.num_ctx * KV_BYTES_PER_TOKEN if size > 0 else None

    def memory_status(self, model: str) -> dict | None:
        """0.19.4: the model's memory against what this computer has free now, for the page that would start it:
        {"loaded": True} when Ollama holds it already, else {"need", "free", "short"} in bytes (the memory of the other
        models Ollama holds counts as free: Ollama lets go of them to make room). None when Ollama or the computer
        do not say enough."""
        try:
            held = self._call("/api/ps", timeout=5).get("models", []) or []
        except BackendError:
            return None
        if any(self._same(m.get("name") or m.get("model") or "", model) for m in held):
            return {"loaded": True, "short": False}
        need = self.memory_need(model)
        free = free_memory() if need else None
        if not need or free is None:
            return None
        free += sum(int(m.get("size") or 0) for m in held)
        return {"loaded": False, "need": int(need), "free": int(free), "short": free < need}

    # -- I6: the engine, and the memory guard of long runs -----------------------------------------
    def details(self, model: str) -> dict:
        """What Ollama's list says of a model (`/api/tags` `details`): {"runner": "mlx" | "llamacpp" | …,
        "quantization", "format"}; {} when it does not say. Loads nothing."""
        if model not in self._details:
            try:
                rows = self._call("/api/tags", timeout=10).get("models", []) or []
            except BackendError:
                return {}
            for m in rows:
                name = m.get("name") or m.get("model") or ""
                det = m.get("details") or {}
                self._details[name] = {"runner": det.get("runner") or "", "quantization": det.get("quantization_level")
                                       or "", "format": det.get("format") or ""}
                if m.get("digest"):
                    self._digests.setdefault(name, m["digest"])
        return self._details.get(model) or self._details.get(f"{model}:latest") or {}

    def engine_version(self) -> str | None:
        """Ollama's version (`/api/version`), asked once per backend; None when it does not answer."""
        if self._version is None:
            try:
                self._version = self.version() or ""
            except BackendError:
                return None
        return self._version or None

    def _vram(self, model: str) -> int | None:
        """The memory Ollama says the model holds now (`/api/ps` size_vram, else size); None when it is not loaded or
        Ollama does not answer. Loads nothing."""
        try:
            held = self._call("/api/ps", timeout=5).get("models", []) or []
        except BackendError:
            return None
        row = next((m for m in held if self._same(m.get("name") or m.get("model") or "", model)), None)
        if row is None:
            return None
        return int(row.get("size_vram") or row.get("size") or 0) or None

    def _guard(self, model: str) -> bool:
        """I6 (research section 2): Ollama's MLX runner keeps a prompt cache that grows by about 0.17 GB a check up to
        8 GiB, which a 16 GB computer cannot spare. Before each request of a long run, the model's memory is freed
        (`let_go`: only a model Ollama holds; nothing is loaded to unload it) when it has grown past its first reading
        by GROW (`max(1.5 GB, 10 % of the memory)`), or, for an MLX model that has grown at least GUARD_SHORT_GROWN, when
        free memory is below a fifth; when /api/ps does not answer, every GUARD_EVERY-th request of an MLX model. Never
        within GUARD_COOLDOWN requests of the last free. The next request, part of the same job the person started,
        loads it again (about 3 s). Returns whether it freed it."""
        if not self.memory_watch:
            return False
        # within the cooldown the model's first reading after the reload is still noted (below), nothing is freed
        cooling = self._freed_at is not None and self._requests - self._freed_at < GUARD_COOLDOWN
        total = total_memory() or 0
        grow = max(GUARD_GROW_MIN, int(GUARD_GROW_SHARE * total))
        why = None
        try:
            held = self._call("/api/ps", timeout=5).get("models", []) or []
            row = next((m for m in held if self._same(m.get("name") or m.get("model") or "", model)), None)
        except BackendError:
            row, held = None, None
        if held is None:   # Ollama did not say: the fallback, by count, on MLX only
            if self._requests and self._requests % GUARD_EVERY == 0 and self.details(model).get("runner") == "mlx":
                why = "every"
        elif row is not None:
            now = int(row.get("size_vram") or row.get("size") or 0)
            base = self._base_vram.get(model)
            if base is None or now < base:
                self._base_vram[model] = now
            elif now > base + grow:
                why = "grown"
            elif now >= base + GUARD_SHORT_GROWN and self.details(model).get("runner") == "mlx":
                free = free_memory()
                if total and free is not None and free < GUARD_FREE_SHARE * total:
                    why = "short"
        if why is None or cooling:
            return False
        # only a model Ollama lists as held (or, when it does not answer, the one this run's last request used): the
        # unload never loads it (let_go's rule)
        if held is not None and row is None:
            return False
        if not self.unload(model):
            return False
        self._base_vram.pop(model, None)
        self.freed += 1
        self._freed_at = self._requests
        if self.on_freed:
            try:
                self.on_freed("Freed the local model's memory; it loads again for the next excerpts (about 3 s).")
            except Exception:  # noqa: BLE001 - a log line never stops the model
                pass
        return True

    def p_yes(self, model: str, question: str) -> float | None:
        """I6 (off until measured: pointing.LEAN): the model's probability of answering "yes" to a yes/no question, from
        the log-probabilities of its first token (one token, no format, no reasoning). None when Ollama gives none."""
        import math

        body = {"model": model, "stream": False, "keep_alive": self.keep_alive, "think": False,
                "logprobs": True, "top_logprobs": 10,
                "options": {"temperature": 0, "num_ctx": self.num_ctx, "num_predict": 1,
                            **({"seed": int(self.seed)} if self.seed is not None else {})},
                "messages": [{"role": "user", "content": question + "\nAnswer yes or no."}]}
        out = self._call("/api/chat", body, timeout=120)
        lps = out.get("logprobs") or []
        if not lps:
            return None
        yes = no = 0.0
        for alt in lps[0].get("top_logprobs") or []:
            tok = str(alt.get("token") or "").strip().lower()
            p = math.exp(float(alt.get("logprob") or -1e9))
            if tok == "yes":
                yes += p
            elif tok == "no":
                no += p
        return yes / (yes + no) if yes + no > 0 else None

    def check_memory(self, model: str) -> None:
        """0.13.11: raise MemoryShort when the model is not in memory yet and this computer has clearly too little
        free for it (see memory_status). Nothing is checked without `memory_guard`, or when Ollama or the computer
        do not say enough."""
        if not self.memory_guard:
            return
        st = self.memory_status(model)
        if st and st.get("short"):
            raise MemoryShort(model, st["need"], st["free"])

    def unload(self, model: str) -> bool:
        """Free the memory a model holds (Ollama unloads it at once with keep_alive 0). False if Ollama refused."""
        try:
            self._call("/api/generate", {"model": model, "keep_alive": 0}, timeout=60)
            return True
        except BackendError:
            return False

    def pull(self, model: str, on_progress=None, should_stop=None) -> str:
        """Download a model from Ollama's library into this Ollama (0.13.7: a local model needs no terminal).

        Ollama fetches it from ollama.com itself; nothing of the person's is sent. `on_progress(info)` gets
        {"status", "done", "total"} (bytes, over every part seen so far) as Ollama reports them; `should_stop()`
        True stops reading, which stops the download (Ollama keeps the parts it has and goes on from there next
        time). Returns "success" or "stopped"; a refusal or a broken-off download is a BackendError in plain words.
        """
        from urllib.error import HTTPError, URLError
        from urllib.request import Request

        req = Request(f"{self.base_url}/api/pull", data=json.dumps({"model": model, "stream": True}).encode(),
                      method="POST", headers={"Content-Type": "application/json"})
        parts: dict[str, tuple[int, int]] = {}
        status = ""
        try:
            with self.opener(req, timeout=self.stall_timeout) as resp:
                for raw in resp:
                    if should_stop and should_stop():
                        return "stopped"
                    try:
                        d = json.loads(raw.decode("utf-8", "replace").strip() or "{}")
                    except ValueError:
                        continue
                    if d.get("error"):
                        raise BackendError(pull_error(model, str(d["error"])))
                    status = str(d.get("status") or status)
                    if d.get("digest") and d.get("total"):
                        parts[str(d["digest"])] = (int(d.get("completed") or 0), int(d["total"]))
                    if on_progress:
                        on_progress({"status": status, "done": sum(c for c, _ in parts.values()),
                                     "total": sum(t for _, t in parts.values())})
        except HTTPError as e:
            detail = ""
            try:
                detail = json.loads(e.read().decode()).get("error", "")
            except Exception:
                pass
            raise BackendError(pull_error(model, detail or f"{e.code} {e.reason}")) from e
        except (URLError, ConnectionError, TimeoutError, OSError) as e:
            if should_stop and should_stop():
                return "stopped"
            if not status:
                raise BackendError(f"Could not reach Ollama at {self.base_url}. Open the Ollama app and try "
                                   "again.") from e
            raise BackendError(f"Ollama at {self.base_url} stopped answering while it downloaded {model}. Open the "
                               "Ollama app and try again: the download goes on from where it stopped.") from e
        if status != "success":
            raise BackendError(f"Ollama stopped before {model} was complete. Try again: the download goes on from "
                               "where it stopped.")
        return "success"

    def _remote(self, model: str) -> bool:
        for m in self._call("/api/tags", timeout=10).get("models", []):
            if model in (m.get("name"), m.get("model")) and m.get("remote_host"):
                return True
        return False

    def model_info(self, model: str) -> dict:
        """Size, quantisation and the longest context the model was trained for, where Ollama reports them."""
        d = self._call("/api/show", {"model": model}, timeout=30)
        det = d.get("details") or {}
        trained = next((v for k, v in (d.get("model_info") or {}).items() if k.endswith(".context_length")), None)
        return {"parameters": det.get("parameter_size"), "quantization": det.get("quantization_level"),
                "family": det.get("family"), "trained_context": trained,
                "capabilities": d.get("capabilities") or []}

    def check(self, model: str | None = None) -> dict:
        out: dict = {"ok": True, "version": self.version(), "models": self.models()}
        if model:
            out["model_available"] = model in out["models"] or f"{model}:latest" in out["models"]
            if out["model_available"]:
                info = self.model_info(model)
                out["model"] = info
                if self._remote(model):
                    out["warning"] = (f"{model} runs on Ollama's cloud, not on this computer. Ollama's cloud does not "
                                      "support the JSON format this app needs, and the text leaves the computer. "
                                      "Choose a local model.")
                    return out
                if info.get("trained_context") and info["trained_context"] < self.num_ctx:
                    out["warning"] = (f"{model} was trained for {info['trained_context']:,} tokens of context, less than "
                                      f"the {self.num_ctx:,} set here; long prompts may be read poorly.")
        return out


class LocalBackend:
    """Any OpenAI-compatible chat endpoint on this computer: LM Studio, llama.cpp's server, Jan, vLLM, LocalAI.

    - The answer is constrained to the task's JSON schema (`response_format` json_schema). Servers that do not
      accept that get json_object, then no format; the first that works is remembered.
    - The answer is streamed, so progress can be shown, a stuck model is noticed and a check can be stopped.
      Servers that ignore `stream` and send one JSON body work too.
    - The context length has to be set on the server: this endpoint has no way to pass it. For Ollama use
      OllamaBackend instead, which sets it on every request.
    """

    name = "local"
    FORMATS = ("json_schema", "json_object", "none")

    @property
    def provider(self) -> str | None:
        """None on this computer; on another computer the provider of its address: an OpenAI address typed into the
        local server field is OpenAI, any other server `other` (access.py: neither reads a document that allows
        Anthropic only)."""
        return providers.of_url(self.base_url)

    def __init__(self, base_url: str | None = None, api_key: str | None = None, timeout: int = 1800, opener=None,
                 stall_timeout: int = 600, stream: bool = True, seed: int | None = DEFAULT_SEED):
        url = (base_url or os.environ.get("ENLENS_LOCAL_URL") or "http://localhost:8080/v1").rstrip("/")
        if not url.startswith("http"):
            url = "http://" + url
        self.base_url = url if url.endswith("/v1") else url + "/v1"
        self.api_key = api_key or os.environ.get("ENLENS_LOCAL_KEY", "local")
        self.timeout = timeout
        self.stall_timeout = stall_timeout
        self.stream = stream
        self.progress = None      # optional callable(info) while an answer streams in
        self.should_stop = None   # optional callable() -> bool
        self._format = "json_schema"
        self.seed = seed
        if opener is None:
            opener = local_urlopen   # 0.19.10: 127.0.0.1 before ::1 (Windows)
        self.opener = opener

    def _request(self, path: str, body: dict | None = None):
        from urllib.request import Request

        return Request(f"{self.base_url}{path}", data=json.dumps(body).encode() if body is not None else None,
                       method="POST" if body is not None else "GET",
                       headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"})

    def _error(self, e: Exception, model: str = "") -> BackendError:
        from urllib.error import HTTPError

        if isinstance(e, BackendError):
            return e
        if isinstance(e, HTTPError):
            detail = ""
            try:
                d = json.loads(e.read().decode())
                detail = d.get("error", "") if isinstance(d, dict) else ""
                if isinstance(detail, dict):
                    detail = detail.get("message", "")
            except Exception:
                pass
            if e.code == 404 and model and ("model" in str(detail).lower() or not detail):
                return BackendError(f"The local server at {self.base_url} has no model {model!r}. Load it first "
                                    "(in LM Studio: load the model; with llama.cpp: start the server with it).")
            if e.code in (401, 403):
                return BackendError(f"The local server at {self.base_url} refused the request ({e.code}). "
                                    "Set its API key in ENLENS_LOCAL_KEY.")
            return BackendError(f"The local server returned an error ({e.code}): {str(detail)[:300] or e.reason}")
        if "timed out" in str(e).lower() or isinstance(e, TimeoutError):
            return BackendError(f"{model or 'The model'} sent nothing for {self.stall_timeout} seconds. The computer may be "
                                "short of memory, or the model is too large for it.")
        return BackendError(f"Could not reach the local server at {self.base_url}. Start it (LM Studio: Developer > "
                            "Start server; llama.cpp: llama-server), or check the address in Settings.")

    def complete(self, kind: str, system: str, user: str, model: str, payload: dict) -> str:
        from urllib.error import HTTPError

        from .schema import output_schema

        cap = OUTPUT_CAP.get(kind, 2000) + THINK_ALLOWANCE
        base = self._body(model, system, user, cap)
        formats = tuple(getattr(self, "formats", self.FORMATS))
        order = list(formats[formats.index(self._format):]) if self._format in formats else list(formats)
        last: Exception | None = None
        for fmt in order:
            body = dict(base)
            if fmt == "json_schema":
                body["response_format"] = {"type": "json_schema",
                                           "json_schema": {"name": kind, "schema": output_schema(kind, payload), "strict": False}}
            elif fmt == "json_object":
                body["response_format"] = {"type": "json_object"}
            try:
                text = self._run(kind, model, body, estimate_tokens(system) + estimate_tokens(user), cap)
                self._format = fmt
                return text
            except HTTPError as e:
                last = e
                try:
                    detail = e.read().decode()
                except Exception:
                    detail = ""
                e.read = lambda d=detail.encode(): d  # keep the body readable for _error
                if self._drop_refused(e.code, detail, base):
                    return self.complete(kind, system, user, model, payload)  # asked again without the field
                if e.code in (400, 422, 500) and ("response_format" in detail or "json" in detail.lower()
                                                  or "schema" in detail.lower() or "grammar" in detail.lower()):
                    continue  # this server does not take this answer format: try the next one
                raise self._error(e, model) from e
            except Exception as e:
                raise self._error(e, model) from e
        raise self._error(last or RuntimeError("no answer"), model)

    def _body(self, model: str, system: str, user: str, cap: int) -> dict:
        """The request's fields besides the answer format."""
        base = {"model": model, "temperature": 0, "max_tokens": cap, "stream": self.stream,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if self.seed is not None:  # llama.cpp, vLLM and LM Studio take a seed; a server that does not ignores it
            base["seed"] = int(self.seed)
        return base

    def _drop_refused(self, code: int, detail: str, body: dict) -> bool:
        """A field the server refused, left out from now on (CloudBackend: a model that takes no temperature of 0)."""
        return False

    def _run(self, kind: str, model: str, body: dict, prompt_tokens: int, cap: int) -> str:
        import time

        req = self._request("/chat/completions", body)
        info = {"task": kind, "model": model, "phase": "waiting", "prompt_tokens": prompt_tokens, "thinking_tokens": 0,
                "answer_tokens": 0, "seconds": 0.0, "first_token_after": None, "rate": None, "tail": "", "cap": cap,
                "thinks": False}
        content: list[str] = []
        whole: list[bytes] = []
        finish = None
        t0 = time.time()
        last_report = [0.0]

        def report(force: bool = False):
            if not self.progress or (not force and time.time() - last_report[0] < 1.0):
                return
            last_report[0] = time.time()
            info["seconds"] = time.time() - t0
            made = info["thinking_tokens"] + info["answer_tokens"]
            if made and info["first_token_after"] is not None:
                spent = info["seconds"] - info["first_token_after"]
                info["rate"] = made / spent if spent > 0.5 else None
            try:
                self.progress(dict(info))
            except Exception:
                pass

        def on_line(val) -> bool:
            nonlocal finish
            line = val.decode("utf-8", errors="replace") if isinstance(val, bytes) else str(val)
            stripped = line.strip()
            if not stripped.startswith("data:"):
                whole.append(val if isinstance(val, bytes) else line.encode())
                return False
            data = stripped[5:].strip()
            if data == "[DONE]":
                return True
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                return False
            # hunt phase 1.5: a chunk of another shape is skipped as a line that does not parse is (it was said as
            # "Could not reach the local server", which sent the person looking for a server that was answering)
            if not isinstance(chunk, dict):
                return False
            if chunk.get("error"):
                err = chunk["error"]
                raise BackendError(f"The local server stopped with an error: {err.get('message') if isinstance(err, dict) else err}")
            chs = chunk.get("choices")
            ch = chs[0] if isinstance(chs, list) and chs and isinstance(chs[0], dict) else {}
            delta = ch.get("delta")
            delta = {k: v for k, v in delta.items() if isinstance(v, str)} if isinstance(delta, dict) else {}
            if info["first_token_after"] is None and (delta.get("content") or delta.get("reasoning_content")
                                                      or delta.get("reasoning")):
                info["first_token_after"] = time.time() - t0
            if delta.get("reasoning_content") or delta.get("reasoning"):
                info["thinking_tokens"] += 1
                info["phase"] = "thinking"
                info["thinks"] = True
            if delta.get("content"):
                content.append(delta["content"])
                info["answer_tokens"] += 1
                info["phase"] = "writing"
                info["tail"] = "".join(content[-60:])[-400:]
            if ch.get("finish_reason"):
                finish = ch["finish_reason"]
            if info["answer_tokens"] > 50 and len("".join(content[-60:]).strip()) == 0:
                raise AnswerError(f"{model} got stuck writing blank space instead of an answer. Try again or "
                                  "choose another model.", "".join(content))
            report()
            return False

        _read_lines(self.opener, req, stall_timeout=self.stall_timeout, timeout=self.timeout, t0=t0,
                    should_stop=self.should_stop, report=report, on_line=on_line, whole_body=True,
                    stalled=lambda: BackendError(f"{model} sent nothing for {self.stall_timeout} seconds."),
                    slow=lambda: BackendError(f"{model} was still answering after {self.timeout} seconds. It is too slow "
                                              "on this computer for this task: choose a smaller model."))
        if whole and not content:  # the server ignored "stream" and sent one JSON body
            try:
                data = json.loads(b"".join(whole).decode("utf-8", errors="replace"))
            except json.JSONDecodeError as e:
                raise BackendError("The local server sent an answer that is not JSON.") from e
            if isinstance(data, dict) and data.get("error"):
                err = data["error"]
                raise BackendError(f"The local server returned an error: {err.get('message') if isinstance(err, dict) else err}")
            chs = data.get("choices") if isinstance(data, dict) else None
            ch = chs[0] if isinstance(chs, list) and chs and isinstance(chs[0], dict) else {}
            msg = ch.get("message")
            text = msg.get("content") if isinstance(msg, dict) else None
            content = [text if isinstance(text, str) else ""]   # (another shape: no answer, as an empty one)
            finish = ch.get("finish_reason")
        info.update(phase="done", stats={"total_seconds": time.time() - t0, "output_tokens": info["answer_tokens"]})
        report(force=True)
        text = "".join(content)
        if finish == "length":  # 0.14.3: a rejected attempt of the task (AnswerError), asked again
            raise AnswerError(f"{model}'s answer was cut off at {cap:,} tokens; the model is probably repeating "
                              "itself or reasoning at length. Try again or choose another model.", text)
        return text

    # -- information ----------------------------------------------------------------------------
    def models(self, timeout: float = 10) -> list[str]:
        try:
            with self.opener(self._request("/models"), timeout=timeout) as resp:
                data = json.loads(resp.read().decode() or "{}")
        except Exception as e:
            raise self._error(e) from e
        return sorted(str(m.get("id")) for m in (data.get("data") or []) if isinstance(m, dict) and m.get("id"))

    def loaded(self, timeout: float = 3) -> list[str]:
        """Models the server holds in memory now. Only LM Studio says so (its `/api/v0/models`, `state: loaded`);
        for other servers this is empty."""
        from urllib.request import Request

        root = self.base_url[:-3] if self.base_url.endswith("/v1") else self.base_url
        try:
            req = Request(f"{root}/api/v0/models", method="GET", headers={"Authorization": f"Bearer {self.api_key}"})
            with self.opener(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode() or "{}")
        except Exception:
            return []
        return [str(m["id"]) for m in (data.get("data") or []) if isinstance(m, dict) and m.get("id")
                and m.get("state") == "loaded" and m.get("type", "llm") in ("llm", "vlm")]

    def inventory(self, timeout: float = 10) -> dict:
        return {"models": self.models(), "loaded": self.loaded(min(timeout, 3)), "modified": {}}

    def digest(self, model: str) -> str | None:
        """OpenAI-compatible servers report no digest: the model file the server lists (LM Studio's path) or the
        model's name is recorded instead."""
        from urllib.request import Request

        root = self.base_url[:-3] if self.base_url.endswith("/v1") else self.base_url
        try:
            req = Request(f"{root}/api/v0/models/{model}", method="GET", headers={"Authorization": f"Bearer {self.api_key}"})
            with self.opener(req, timeout=3) as resp:
                data = json.loads(resp.read().decode() or "{}")
            path = data.get("path") or data.get("id")
            if path:
                return f"file:{path}"
        except Exception:
            pass
        return f"name:{model}"

    def unload(self, model: str) -> bool:
        """OpenAI-compatible servers have no standard way to unload a model (LM Studio unloads idle models itself,
        after its own time-to-live): nothing is done."""
        return False

    def check(self, model: str | None = None) -> dict:
        out: dict = {"ok": True, "url": self.base_url, "models": self.models()}
        if model:
            out["model_available"] = model in out["models"]
        return out


def _no_redirect_opener():
    """urlopen that follows no redirect: a 3xx answer is an error, so the key is never sent on to another address and
    HTTPS cannot be left on the way (CloudBackend)."""
    import urllib.request

    class _Refuse(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None   # urllib then raises HTTPError with the 3xx code

    opener = urllib.request.build_opener(_Refuse)

    def open_(req, *a, **k):
        return opener.open(req, *a, **k)
    return open_


_KEY_SHAPES = re.compile(r"\b(sk-[A-Za-z0-9_*.\-]{6,}|AIza[A-Za-z0-9_\-]{10,})")


class CloudBackend(LocalBackend):
    """Another cloud provider's chat API (stage 1 of other cloud providers): OpenAI, Google Gemini, Mistral, Azure
    OpenAI or OpenRouter, all in the OpenAI chat-completions format (providers.py). LocalBackend's request, with:

    - the person's key (kept in the system's keychain, home.cloud_key), sent as the provider wants it (a Bearer token,
      or Azure's api-key header), and nowhere else: never in settings.json, a log, an error message, the provenance of
      an answer or a move zip (errors are cleaned of anything shaped like a key);
    - HTTPS only (an address on this computer, such as a test's stand-in or a local gateway, may use http);
    - only the fields each provider documents (providers.TABLE's quirks: Mistral's random_seed in place of seed,
      OpenAI's max_completion_tokens, no seed for Gemini); a field a model refuses (temperature 0 on OpenAI's
      reasoning models) is left out and the task asked again;
    - none of LM Studio's own calls; the models from GET {base}/models where the provider lists them (Azure: the
      deployment's name is typed);
    - errors in plain words, with the provider's name: the key refused (401, 403, Gemini's 400 API_KEY_INVALID), a
      limit reached (429), a redirect refused (3xx: the key is never sent on);
    - timeouts for a server far away: an answer that sends nothing for 5 minutes (a reasoning model may think that
      long before its first word), or takes over 10, is given up.
    """

    name = providers.CLOUD_ROUTE

    def __init__(self, provider: str, key: str, base_url: str | None = None, timeout: int = 600, opener=None,
                 stall_timeout: int = 300, stream: bool = True, seed: int | None = DEFAULT_SEED):
        spec = providers.get(provider)
        if spec is None or provider == providers.ANTHROPIC:
            raise BackendError(f"Unknown cloud provider {provider!r}: choose one in Settings → AI.")
        if not key:
            raise BackendError(f"No API key for {spec.title} is stored on this computer. Enter one in Settings → AI.")
        url = (base_url or spec.base_url or "").strip().rstrip("/")
        if not url or "{" in url:
            raise BackendError(f"Give the address of your {spec.title} resource in Settings → AI.")
        if not url.lower().startswith("https://") and not providers.on_this_computer(url):
            raise BackendError(f"{spec.title} is reached only over HTTPS, so the text read is encrypted on its way: "
                               f"{url} is not an https:// address.")
        super().__init__(base_url=url, api_key="-", timeout=timeout, opener=opener or _no_redirect_opener(),
                         stall_timeout=stall_timeout, stream=stream, seed=seed)
        self.base_url = url            # as the provider gives it (Gemini's ends in /openai, not /v1)
        self.api_key = None            # the key is sent in the request's header only (`_headers`)
        self._provider = provider
        self._spec = spec
        self.__key = key
        q = spec.quirks
        self._seed_field = q.get("seed", "seed")
        if not self._seed_field:
            self.seed = None           # a provider that takes no seed: none is sent, and none is recorded
        self._max_field = q.get("max_tokens", "max_tokens")
        self.formats = tuple(q.get("formats") or self.FORMATS)
        self._format = self.formats[0]
        self._dropped: dict[str, set[str]] = {}   # per model: the fields it refused, left out from then on
        self._model = ""                          # the model of the request being made
        self.model_note = None

    @property
    def provider(self) -> str:
        return self._provider

    def dropped(self, model: str) -> set[str]:
        """The fields this model refused (temperature 0 on a reasoning model, a seed)."""
        return self._dropped.get(model, set())

    def seed_sent(self, model: str) -> int | None:
        """The seed sent with this model's requests (None: none is sent)."""
        if not self._seed_field or self.seed is None or self._seed_field in self.dropped(model):
            return None
        return int(self.seed)

    @property
    def title(self) -> str:
        return self._spec.title

    def __repr__(self) -> str:   # never the key
        return f"CloudBackend({self._provider!r}, {self.base_url!r})"

    def _scrub(self, text: str) -> str:
        """A message without the key (or anything shaped like a key a provider may echo back)."""
        t = str(text or "")
        if self.__key:
            t = t.replace(self.__key, "[key]")
        return _KEY_SHAPES.sub("[key]", t)

    def _headers(self) -> dict:
        if self._spec.auth == "api-key":
            return {"api-key": self.__key}
        return {"Authorization": f"Bearer {self.__key}"}

    def _request(self, path: str, body: dict | None = None):
        from urllib.request import Request

        return Request(f"{self.base_url}{path}", data=json.dumps(body).encode() if body is not None else None,
                       method="POST" if body is not None else "GET",
                       headers={"Content-Type": "application/json", **self._headers()})

    def _body(self, model: str, system: str, user: str, cap: int) -> dict:
        body = {"model": model, "stream": self.stream,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                self._max_field: cap}
        if "temperature" not in self.dropped(model):
            body["temperature"] = 0
        if self.seed_sent(model) is not None:
            body[self._seed_field] = self.seed_sent(model)
        return body

    def _drop_refused(self, code: int, detail: str, body: dict) -> bool:
        if code not in (400, 422):
            return False
        low = (detail or "").lower()
        model = body.get("model", "")
        for f in ("temperature", self._seed_field):
            if f and f in body and f not in self.dropped(model) and f in low:
                self._dropped.setdefault(model, set()).add(f)
                return True
        return False

    def complete(self, kind: str, system: str, user: str, model: str, payload: dict) -> str:
        try:
            return super().complete(kind, system, user, model, payload)
        except BackendError as e:
            msg = self._scrub(str(e)).replace("The local server", self.title).replace("the local server", self.title)
            if msg != str(e):
                e.args = (msg,)
            raise

    def _error(self, e: Exception, model: str = "") -> BackendError:
        from urllib.error import HTTPError

        t = self.title
        if isinstance(e, BackendError):
            return BackendError(self._scrub(str(e))) if self._scrub(str(e)) != str(e) else e
        if isinstance(e, HTTPError):
            detail, raw = "", ""
            try:
                raw = e.read().decode()
                d = json.loads(raw)
                if isinstance(d, list) and d:   # Gemini: [{"error": {...}}]
                    d = d[0]
                detail = d.get("error", "") if isinstance(d, dict) else ""
                if isinstance(detail, dict):
                    detail = detail.get("message", "")
                elif isinstance(d, dict) and not detail:
                    detail = d.get("message", "") or d.get("detail", "")
            except Exception:
                pass
            detail = self._scrub(str(detail or ""))[:300]
            if 300 <= e.code < 400:
                return BackendError(f"{t} answered with a redirect ({e.code}); ENLENS follows none, so the key is "
                                    "never sent on. Check the address in Settings → AI.")
            if e.code in (401, 403) or (e.code == 400 and ("API_KEY_INVALID" in raw or "API key not valid" in raw)):
                err = BackendError(f"{t} refused the key ({e.code}). Check it in Settings → AI, or make a new one"
                                   + (f" ({self._spec.key_hint})." if self._spec.key_hint else "."))
                err.refused = True   # the key itself is wrong (the app's set-up forgets it), not a network problem
                return err
            if e.code == 429:
                return BackendError(f"{t}: the limit of this key is reached (too many requests, or no credit left). "
                                    f"Wait a minute and try again, or check your {t} account.")
            if e.code == 404:
                return BackendError(f"{t} does not offer the model {model!r} to this key. Check the model's name in "
                                    "Settings → AI." if model else f"{t} did not find this address ({e.code}).")
            if e.code >= 500:
                return BackendError(f"{t} had a problem on its side ({e.code}). Try again in a few minutes.")
            return BackendError(f"{t} refused the request ({e.code}): {detail or e.reason}")
        if "timed out" in str(e).lower() or isinstance(e, TimeoutError):
            return BackendError(f"{t} sent nothing for {self.stall_timeout} seconds. Try again later.")
        return BackendError(f"Could not reach {t}. Check the internet connection.")

    # -- information: no LM Studio calls ---------------------------------------------------------
    def models(self, timeout: float = 10) -> list[str]:
        if not self._spec.lists_models:
            return []
        ids = super().models(timeout)
        prefix = self._spec.quirks.get("model_prefix")
        if prefix:
            ids = sorted(i[len(prefix):] if i.startswith(prefix) else i for i in ids)
        return ids

    def loaded(self, timeout: float = 3) -> list[str]:
        return []

    def inventory(self, timeout: float = 10) -> dict:
        return {"models": self.models(timeout), "loaded": [], "modified": {}}

    def digest(self, model: str) -> str | None:
        return f"name:{self._provider}/{model}"

    def check(self, model: str | None = None) -> dict:
        out: dict = {"ok": True, "provider": self._provider, "models": self.models()}
        if model:
            out["model_available"] = model in out["models"] if self._spec.lists_models else True
        if not self._spec.lists_models:
            out["warning"] = (f"{self.title} does not list its models: the first task says whether "
                              f"{model or 'the deployment name'} is right.")
        return out


# ---------------------------------------------------------------------------------------------
# finding local servers
# ---------------------------------------------------------------------------------------------
# Default addresses of local model servers: LM Studio, llama.cpp, Jan, vLLM, KoboldCpp.
# 0.13.7: the models the app offers to download into Ollama with one button, so a model on this computer needs no
# terminal. The first reads and judges; the second is for search by meaning (optional).
SUGGESTED_MODELS = (
    {"name": "qwen3.5:4b", "use": "chat", "size": "about 3.7 GB"},   # I6: modeladvice.MEDIUM_MODEL
    {"name": "nomic-embed-text", "use": "embed", "size": "about 0.3 GB"},
)
_MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*){0,2}(:[A-Za-z0-9][A-Za-z0-9._-]*)?")


def valid_model_name(name: str) -> bool:
    """A name Ollama's library could hold (`qwen3:8b`, `library/qwen3:8b`, `hf.co/user/model:Q4_K_M`)."""
    return isinstance(name, str) and len(name) <= 120 and bool(_MODEL_NAME.fullmatch(name))


def pull_error(model: str, error: str) -> str:
    """Ollama's reason a download failed, in plain words (its own words follow for whoever needs them)."""
    low = error.lower()
    if "does not exist" in low or "not found" in low or "manifest unknown" in low:
        return f"Ollama's library has no model called {model}. Check the name on ollama.com/library."
    if "no space" in low or ("disk" in low and "full" in low):
        return f"There is not enough free disk space for {model}. Free some space and try again."
    if any(w in low for w in ("no such host", "dial tcp", "network", "timeout", "connection refused", "i/o timeout")):
        return f"Ollama could not reach ollama.com to download {model}. Is this computer online? ({error})"
    return f"Ollama could not download {model}: {error}"


OPENAI_PORTS = ("http://localhost:1234/v1", "http://localhost:8080/v1", "http://localhost:1337/v1",
                "http://localhost:8000/v1", "http://localhost:5001/v1")
_DETECTED: dict = {}


_WAKE_LOCK = __import__("threading").Lock()   # 0.19.15: one start of Ollama at a time (OllamaBackend.wake, embed)

# 0.19.15: the local models a job of the app asked, as (server address, model), so that its Stop lets go of their memory
# at once instead of leaving them in Ollama for its next 15 minutes. The app's job sets a set of its own here (copied into
# the threads it starts); outside a job there is none and nothing is noted.
USED: contextvars.ContextVar["set[tuple[str, str]] | None"] = contextvars.ContextVar("enlens_used_models", default=None)


def note_used(url: str, model: str) -> None:
    got = USED.get()
    if got is not None and model:
        got.add((url.rstrip("/"), model))


def let_go(models, runner: str | None = None) -> list[str]:
    """Free the memory of these Ollama models, those still held (`/api/ps`): nothing is loaded to unload it. Returns
    the models let go of. I6: with `runner` ("mlx"), only the models Ollama runs on that runner (`/api/tags`): at the
    end of a local job its MLX model's prompt cache is not kept for Ollama's 15 minutes."""
    done: list[str] = []
    by_url: dict[str, set[str]] = {}
    for url, model in models or ():
        by_url.setdefault(url, set()).add(model)
    for url, names in by_url.items():
        be = OllamaBackend(base_url=url, timeout=10)
        try:
            held = set(be.loaded(timeout=5))
        except BackendError:
            continue
        for m in sorted(names):
            if runner is not None and be.details(m).get("runner") != runner:
                continue
            if any(be._same(m, h) for h in held) and be.unload(m):
                done.append(m)
    return done


def ollama_version(url: str, timeout: float = 1.5) -> str | None:
    """The one probe of "does an Ollama answer here" (0.17.2: it was written three times): the version it reports
    ("" when it answers without one), or None when nothing answers within `timeout` seconds. Any 200 counts as
    answering. Each caller keeps its own time limit."""
    try:
        with local_urlopen(f"{url.rstrip('/')}/api/version", timeout=timeout) as r:
            if r.status != 200:
                return None
            try:
                return str(json.loads(r.read().decode() or "{}").get("version", ""))
            except (ValueError, AttributeError):
                return ""
    except (OSError, ValueError):
        return None


def detect_local(ollama_url: str | None = None, extra: list[str] | None = None, timeout: float = 0.6,
                 cache_seconds: float = 10.0) -> list[dict]:
    """Local model servers that answer right now, with their models: [{"kind", "url", "models", "version"?}].

    Probes Ollama and the usual ports of OpenAI-compatible servers in parallel; only this computer is asked
    (plus any address given). Results are cached for a few seconds.
    """
    import threading
    import time

    ollama = (ollama_url or os.environ.get("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
    if not ollama.startswith("http"):
        ollama = "http://" + ollama
    cands = [u.rstrip("/") for u in [*(extra or []), *OPENAI_PORTS] if u]
    cands = list(dict.fromkeys(u if u.endswith("/v1") else u + "/v1" for u in cands))
    key = (ollama, tuple(cands))
    hit = _DETECTED.get(key)
    if hit and time.time() - hit[0] < cache_seconds:
        return [dict(x) for x in hit[1]]
    found: dict[int, dict] = {}

    def probe_ollama():
        try:
            be = OllamaBackend(base_url=ollama, timeout=timeout)
            version = ollama_version(be.base_url, timeout)
            if version is None:
                return
            inv = be.inventory(timeout=max(timeout, 2))
            found[0] = {"kind": "ollama", "url": be.base_url, "version": version, **inv}
        except Exception:
            pass

    def probe_openai(i: int, url: str):
        if url.rstrip("/").removesuffix("/v1") == ollama.removesuffix("/v1"):
            return  # Ollama's own OpenAI endpoint: already listed as Ollama
        try:
            lb = LocalBackend(base_url=url, timeout=2)
            models = lb.models(timeout)
            found[i] = {"kind": "openai", "url": url, "models": models, "loaded": lb.loaded(timeout), "modified": {}}
        except Exception:
            pass

    threads = [threading.Thread(target=probe_ollama, daemon=True)]
    threads += [threading.Thread(target=probe_openai, args=(i + 1, u), daemon=True) for i, u in enumerate(cands)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout + 2.5)
    out = [found[i] for i in sorted(found)]
    _DETECTED[key] = (time.time(), out)
    return [dict(x) for x in out]



# ---------------------------------------------------------------------------------------------
# keyword baseline
# ---------------------------------------------------------------------------------------------
LEXICON: list[tuple[str, str]] = [
    (r"groundwater|fresh ?water|water (stress|scarcity|use|demand|consumption|withdrawal)|desalinat", "6.4"),
    (r"drinking water|sanitation", "6.1"),
    (r"\bjobs?\b|employment|unemploy|workforce|decent work|working conditions|labou?r", "8.5"),
    (r"economic growth|\bgdp\b", "8.1"),
    (r"poverty|\bpoor\b", "1.1"),
    (r"emission|decarboni[sz]|greenhouse|climate change|co2", "13.2"),
    (r"renewable", "7.2"),
    (r"energy access|access to (electricity|energy)|electrification", "7.1"),
    (r"energy efficiency", "7.3"),
    (r"fertili[sz]er|food|agricultur|farming|crop", "2.4"),
    (r"air pollution|health", "3.9"),
    (r"gender|women", "5.5"),
    (r"inequalit|disparit", "10.1"),
    (r"land use|land degradation|desertif", "15.3"),
    (r"biodiversity|habitat", "15.5"),
    (r"marine|ocean|brine", "14.1"),
    (r"infrastructure|pipeline|port\b|ports\b", "9.1"),
    (r"industriali[sz]|industrial", "9.2"),
    (r"innovation|research and development|r&d", "9.5"),
    (r"waste|recycl", "12.5"),
    (r"natural resources|raw material|critical mineral", "12.2"),
    (r"corruption|bribery", "16.5"),
    (r"conflict|violence|geopolitic", "16.1"),
    (r"technology transfer", "17.7"),
    (r"foreign (direct )?investment|financ", "17.3"),
    (r"\bexports?\b|\btrade\b", "17.11"),
]
NEG = re.compile(r"\b(increas\w* (the )?(water )?(stress|scarcity|risk|pressure|emission|cost|conflict|inequalit)|compet\w*|threat\w*|"
                 r"worsen\w*|risk\w*|displac\w*|harm\w*|pollut\w*|scarcit\w*|depend\w* on import|negative|hinder\w*|"
                 r"limit\w*|exacerbat\w*|undermin\w*|red flag)", re.I)
POS = re.compile(r"\b(reduc\w* (the )?(ghg |co2 |greenhouse gas )?emission|creat\w* (new )?jobs|improv\w*|opportunit\w*|"
                 r"benefit\w*|enhanc\w*|boost\w*|support\w*|enabl\w*|decarboni[sz]\w*|positive|green flag|access to)", re.I)
H2 = re.compile(r"hydrogen|\bh2\b|electroly|ammonia|fuel cell|e-?fuel", re.I)


def _segment(s: str) -> str:
    if re.search(r"pipeline|shipping|transport|storage|port\b|ports\b|carrier", s, re.I):
        return "transportation"
    if re.search(r"fuel cell|steel|fertili|industr|mobility|end[- ]use|vehicle|refiner", s, re.I):
        return "end_use"
    if re.search(r"electroly|production|plant|renewable electricity|water (use|demand|consumption)", s, re.I):
        return "production"
    return "whole_chain"


def _direction(s: str) -> str:
    n, p = bool(NEG.search(s)), bool(POS.search(s))
    if n and p:
        return "mixed"
    if n:
        return "negative"
    return "positive" if p else ""


def _horizon(s: str) -> str:
    if re.search(r"\b(2035|2040|2045|2050|2060|long[- ]term|medium[- ]term)\b", s, re.I):
        return "medium_long_term"
    if re.search(r"\b(2025|2030|short[- ]term|near[- ]term|currently|today)\b", s, re.I):
        return "short_term"
    return "not_stated"


class BaselineBackend:
    name = "baseline"
    provider = None

    def complete(self, kind: str, system: str, user: str, model: str, payload: dict) -> str:
        if kind == "extract":
            return json.dumps(self._extract(payload["text"]))
        if kind == "split":
            return json.dumps(self._split(payload["justification"]))
        if kind == "verify":
            return json.dumps(self._verify(payload["claim"], payload["text"]))
        if kind == "verify_set":
            ev = []
            for i, p in enumerate(payload["passages"], 1):
                v = self._verify(payload["claim"], p["text"])
                if v["verdict"] == "supports":
                    ev.append({"passage": i, "verdict": "supports", "confidence": v["confidence"], "quote": v["quote"]})
            return json.dumps({"evidence": ev, "rationale": "word overlap"})
        if kind in ("check", "reread", "second"):
            ev = []
            for i, p in enumerate(payload["passages"], 1):
                v = self._verify(payload["claim"], p["text"], partial=0.2)
                if v["verdict"] != "not_enough_info":
                    ev.append({"passage": i, "verdict": v["verdict"], "confidence": v["confidence"], "quote": v["quote"]})
            return json.dumps({"evidence": ev, "rationale": "Offline demo: graded by word overlap, not by reading."})
        if kind == "expand":
            words = sorted(content_words(payload["claim"]))
            return json.dumps({"terms": words[:20] or [payload["claim"][:60]]})
        if kind == "decompose":
            return json.dumps(self._decompose(payload["hypothesis"]))
        if kind == "label":
            return json.dumps(self._label(payload))
        if kind == "link":
            return json.dumps(self._link(payload))
        if kind == "theme":
            return json.dumps(self._theme(payload))
        if kind == "resolve":
            return json.dumps({"chains": []})  # the demo finds no references (it cannot read)
        k = taskkinds.get(kind)
        if k is not None and k.demo is not None:  # 0.13.6: an add-on's kind gives its own offline answer
            return json.dumps(k.demo(payload))
        raise ValueError(kind)

    def _label(self, payload: dict) -> dict:
        """The candidate codes whose description shares the most words with a sentence of the passage."""
        text = payload["text"]
        out = []
        for c in payload.get("candidates") or []:
            cw = content_words(c["description"])
            best, best_s = 0.0, None
            for a, b in split_sentences(text):
                ov = overlap(cw, content_words(text[a:b]))
                if ov > best:
                    best, best_s = ov, text[a:b]
            if best >= 0.15 and best_s:
                out.append({"code": c["code"], "relevance": "main" if best >= 0.3 else "mentioned",
                            "direction": "not_stated", "confidence": round(min(0.9, 0.4 + best), 2), "quote": best_s,
                            "reason": "Offline demo: shares words with the code's text."})
        return {"labels": out, "note": "Offline demo: labelled by word overlap, not by reading."}

    def _link(self, payload: dict) -> dict:
        t = payload["terms"]
        a, b = t[0], t[1]
        sa = set(a["label"].lower().split()) & set(b["label"].lower().split())
        qa = " ".join(a["snippets"][0]["text"].split()[:8]) if a["snippets"] else a["label"]
        qb = " ".join(b["snippets"][0]["text"].split()[:8]) if b["snippets"] else b["label"]
        # link-v2: needs, shapes, clashes with, when a passage says so in the text patterns' words (either way round)
        from .textrelations import stated

        texts = [sn["text"] for sn in a["snippets"] + b["snippets"]]
        fwd = next((r for r in (stated(x, a["label"], b["label"]) for x in texts) if r), None)
        back = None if fwd else next((r for r in (stated(x, b["label"], a["label"]) for x in texts) if r), None)
        if fwd or back:
            one, two, q1, q2 = (1, 2, qa, qb) if fwd else (2, 1, qb, qa)
            return {"relations": [{"a": one, "b": two, "relation": fwd or back, "confidence": 0.5,
                                   "quote_a": q1, "quote_b": q2}]}
        return {"relations": [{"a": 1, "b": 2, "relation": "related" if sa else "different", "confidence": 0.5,
                               "quote_a": qa, "quote_b": qb}]}

    def _theme(self, payload: dict) -> dict:
        terms = payload.get("terms") or ["theme"]
        p = payload["passages"]
        q1 = " ".join(p[0]["text"].split()[:8])
        q2 = " ".join(p[-1]["text"].split()[:8])
        name = " and ".join(terms[:2]) if len(" and ".join(terms[:2]).split()) <= 6 else terms[0]
        return {"name": " ".join(name.split()[:6]), "name_quote": {"passage": 1, "quote": q1},
                "description": f"Passages about {', '.join(terms[:3])} (offline demo, from the key terms).",
                "description_quote": {"passage": len(p), "quote": q2}}

    def _decompose(self, text: str) -> dict:
        """Split at sentence ends, semicolons and ', and' / 'because' / 'which': a demo, not an analysis."""
        parts = []
        for a, b in split_sentences(text):
            for piece in re.split(r";|,\s+and\s+|\s+because\s+|,\s+which\s+|\s+and therefore\s+", text[a:b]):
                piece = piece.strip(" ,.")
                if len(piece) >= 10:
                    parts.append({"text": piece[0].upper() + piece[1:] + ".", "role": "component"})
        return {"parts": parts[:5] or [{"text": text, "role": "component"}], "note": "Offline demo: split at punctuation."}

    def check(self, model: str | None = None) -> dict:
        return {"ok": True, "models": ["baseline"], "model_available": True}

    def _extract(self, text: str) -> dict:
        claims = []
        for a, b in split_sentences(text):
            s = text[a:b]
            if not H2.search(s):
                continue
            d = _direction(s)
            if not d:
                continue
            tg = [code for pat, code in LEXICON if re.search(pat, s, re.I)]
            if not tg:
                continue
            claims.append({
                "claim": s[:300], "activity": "green hydrogen", "segment": _segment(s),
                "targets": [{"target": c, "direction": d, "influence": "unclear"} for c in dict.fromkeys(tg)][:3],
                "horizon": _horizon(s), "confidence": 0.5, "evidence": [{"field": "claim", "quote": s}],
            })
        return {"claims": claims, "interactions": []}

    def _split(self, text: str) -> dict:
        out = []
        for a, b in split_sentences(text):
            s = text[a:b]
            if len(s) < 15:
                continue
            out.append({"text": s, "quote": s, "segment": _segment(s), "direction": _direction(s) or "mixed",
                        "horizon": _horizon(s)})
        if not out:
            out = [{"text": text[:300] or "empty", "quote": text[:300], "direction": "mixed"}]
        return {"claims": out}

    def _verify(self, claim: str, passage: str, partial: float | None = None) -> dict:
        cw = content_words(claim)
        best, best_s = 0.0, None
        for a, b in split_sentences(passage):
            s = passage[a:b]
            ov = overlap(cw, content_words(s))
            if ov > best:
                best, best_s = ov, s
        if best >= 0.35 and best_s:
            return {"verdict": "supports", "confidence": round(min(0.95, best + 0.2), 2), "quote": best_s,
                    "rationale": "word overlap"}
        if partial is not None and best >= partial and best_s:
            return {"verdict": "partially_supports", "confidence": round(best + 0.2, 2), "quote": best_s,
                    "rationale": "some word overlap"}
        return {"verdict": "not_enough_info", "confidence": 0.6, "quote": None, "rationale": "low word overlap"}


class ClaudeCodeBackend:
    """Claude Code on the researcher's own plan (0.8): nothing is asked from here. The app's runs prepare tasks and
    wait for them in the queue (`taskqueue.wait_for`), which Claude Code answers through the connector
    (`/enlens-run` in Claude Code, typed by the researcher or started by the app's "Start Claude Code", 0.9). ENLENS
    never handles its login."""

    name = "claude_code"
    provider = providers.ANTHROPIC

    def __init__(self, router=None):
        self.router = router
        self.should_stop = None   # callable() -> bool: stop waiting
        self.progress = None      # callable(info): what waits in the queue

    def complete(self, kind: str, system: str, user: str, model: str, payload: dict) -> str:
        raise BackendError("Claude Code answers through the task queue; type /enlens-run in Claude Code.")

    def check(self, model: str | None = None) -> dict:
        return {"ok": True, "models": ["haiku", "sonnet", "opus", "fable"], "model_available": True}

    def digest(self, model: str) -> str | None:
        return None  # Claude Code reports no digest: the model is recorded as set for the helper


class AgentCliBackend(ClaudeCodeBackend):
    """An agent CLI of another provider on the person's own plan (stage 2 of other cloud providers: Codex, OpenAI;
    Antigravity, Google): like Claude Code, nothing is asked from here; the app's runs prepare tasks and wait for them
    in the queue, which the CLI answers through the ENLENS connector (agentcli.py starts it). The queue's models are
    the ladder's aliases; the runner sends the provider's own (routing.Router.api_id)."""

    def __init__(self, route: str, router=None):
        super().__init__(router)
        cli = providers.AGENT_CLIS[route]
        self.name = route
        self.provider = cli.provider
        self.title = cli.title

    def complete(self, kind: str, system: str, user: str, model: str, payload: dict) -> str:
        raise BackendError(f"{self.title} answers through the task queue: press Start {self.title} in ENLENS.")


NOT_REPEATABLE_MLX = ("Not guaranteed: this model runs on Ollama's MLX engine, which can word an answer differently "
                      "when asked again, even with no randomness and a fixed seed (it does its sums in a slightly "
                      "different order depending on what it read just before). In our tests the same words came back "
                      "about 6 times in 10, and the same overall suggestion 19 times in 20.")


def provenance(backend, model: str) -> dict:
    """What exactly answers: {"digest", "seed", "settings": {backend, num_ctx, think, think_budget, temperature}}."""
    name = getattr(backend, "name", "") or ""
    digest = None
    if hasattr(backend, "digest"):
        try:
            digest = backend.digest(model)
        except Exception:
            digest = None
    elif name in ("anthropic", "baseline"):
        digest = f"name:{model}"
    from .routing import ROUTE_NAMES

    settings = {"backend": name, "temperature": 0, "route": ROUTE_NAMES.get(name, name)}
    if name in ("claude_code", "anthropic") or name in providers.AGENT_CLIS:
        # Claude Code sets no temperature and no seed; nor does the Claude API request (0.18.1: it was recorded as 0),
        # nor the agent CLIs
        settings.pop("temperature")
    if name in providers.AGENT_CLIS:   # which provider, and the provider's own model id the alias stood for
        settings["provider"] = getattr(backend, "provider", None)
        router = getattr(backend, "router", None)
        if router is not None and getattr(router, "lineup", None):
            settings["model_id"] = router.api_id(model)
    if name == providers.CLOUD_ROUTE:  # another cloud provider: which one (never its key)
        settings["provider"] = getattr(backend, "provider", None)
        settings["route"] = providers.title(settings["provider"])
        if "temperature" in backend.dropped(model):
            settings.pop("temperature")
    if getattr(backend, "num_ctx", None):
        settings["num_ctx"] = int(backend.num_ctx)
    if name == "ollama":
        settings["think"] = ("judging" if getattr(backend, "think_kinds", None) else
                             {True: "on", False: "off", None: "default"}[getattr(backend, "think", None)])
        settings["think_budget"] = int(getattr(backend, "think_budget", 0) or 0)
        # I6 (research section 3): the engine that ran it, as the results' Engine column says it: the runner Ollama
        # chose for the build (mlx, llamacpp), its quantisation and Ollama's version. Asked once per backend; nothing
        # loads a model
        try:
            det = backend.details(model) if hasattr(backend, "details") else {}
            ver = backend.engine_version() if hasattr(backend, "engine_version") else None
        except Exception:  # noqa: BLE001 - the record is made without them rather than not at all
            det, ver = {}, None
        if det.get("runner"):
            settings["runner"] = det["runner"]
        if det.get("quantization"):
            settings["quantization"] = det["quantization"]
        if ver:
            settings["ollama"] = ver
    seed = backend.seed_sent(model) if name == providers.CLOUD_ROUTE else getattr(backend, "seed", None)
    return {"digest": digest, "seed": seed, "settings": settings}


def repeatable(backend, model: str) -> dict:
    """Ask the same short question twice: the same answer twice means this server is repeatable with a fixed seed
    and temperature 0 ("repeatable"); otherwise "not guaranteed". Two short model calls."""
    from .prompts import system_prompt, user_prompt

    name = getattr(backend, "name", "")
    if name == "baseline":
        return {"repeatable": True, "seed": False, "note": "The offline demo has no model: it always answers the same."}
    if name == "anthropic":
        return {"repeatable": False, "seed": False, "note": "The Claude API takes no seed: answers are not guaranteed "
                                                            "to be the same twice, even at temperature 0."}
    if name == "claude_code" or name in providers.AGENT_CLIS:
        # nothing is asked: an agent route is sent no seed and no temperature, so the answer is known beforehand.
        # Named by its own title and its provider's model id (Antigravity's showed "Claude Code" and "sonnet")
        title = getattr(backend, "title", None) or "Claude Code"
        router = getattr(backend, "router", None)
        shown = router.api_id(model) if router is not None and getattr(router, "lineup", None) else model
        return {"repeatable": False, "seed": False, "asked": False, "model": shown,
                "note": f"{title} takes no seed and no temperature, so no question was sent: its answers are not "
                        "guaranteed to be the same twice. To see how its models do, use Test a model before trusting "
                        "it below, or compare two readings of a sample of labels."}
    if name == "ollama" and hasattr(backend, "details"):
        # I6 (research section 3): Ollama's MLX runner sums in another order depending on what it read just before
        # (its prompt cache, ollama/ollama#16860), so two short questions in a row would look repeatable when a long
        # run is not. Said without asking the model (which would load it).
        try:
            runner = backend.details(model).get("runner")
        except Exception:  # noqa: BLE001
            runner = None
        if runner == "mlx":
            return {"repeatable": False, "seed": getattr(backend, "seed", None) is not None, "runner": "mlx",
                    "digest": backend.digest(model), "note": NOT_REPEATABLE_MLX}
    payload = {"claim": "Green hydrogen production can increase water stress in arid regions."}
    if name == providers.CLOUD_ROUTE:  # another cloud provider: asked like a server, and named
        a = backend.complete("expand", system_prompt("expand"), user_prompt("expand", payload), model, payload)
        b = backend.complete("expand", system_prompt("expand"), user_prompt("expand", payload), model, payload)
        same = a.strip() == b.strip()
        who = f"{providers.title(backend.provider)} ({model})"
        return {"repeatable": same, "seed": backend.seed_sent(model) is not None, "provider": backend.provider,
                "model": model, "digest": backend.digest(model),
                "note": (f"{who} gave the same answer twice. Cloud providers do not promise it: check again "
                         "now and then." if same else
                         f"{who} gave two different answers to the same question: it does not guarantee repeatable "
                         "answers.")}
    a = backend.complete("expand", system_prompt("expand"), user_prompt("expand", payload), model, payload)
    b = backend.complete("expand", system_prompt("expand"), user_prompt("expand", payload), model, payload)
    same = a.strip() == b.strip()
    try:
        dig = backend.digest(model) if hasattr(backend, "digest") else None
    except Exception:  # noqa: BLE001 - the test's answer does not depend on it
        dig = None
    return {"repeatable": same, "seed": getattr(backend, "seed", None) is not None, "digest": dig,
            "note": ("The same question gave the same answer twice." if same else
                     "The same question gave two different answers: this server does not guarantee repeatable answers "
                     "(it may ignore the seed, or run its arithmetic in a different order each time).")}


def get_backend(name: str, **kw) -> Backend:
    """A backend by name. 'auto' picks the first local server that is running (Ollama first)."""
    if name == "auto":
        found = detect_local(ollama_url=kw.get("base_url"))
        if not found:
            raise BackendError("No local model server is running. Start Ollama (ollama.com) or LM Studio (lmstudio.ai), "
                               "or choose a backend with --backend.")
        srv = found[0]
        if srv["kind"] == "ollama":
            return OllamaBackend(**{**kw, "base_url": srv["url"]})
        return LocalBackend(base_url=srv["url"])
    if name == "anthropic":
        return AnthropicBackend(**kw)
    if name == "ollama":
        return OllamaBackend(**kw)
    if name == "local":
        return LocalBackend(**kw)
    if name == "baseline":
        return BaselineBackend()
    if name == "claude_code":
        return ClaudeCodeBackend()
    if name in providers.AGENT_CLIS:
        return AgentCliBackend(name)
    if name == providers.CLOUD_ROUTE:
        return CloudBackend(**kw)
    raise ValueError(f"unknown backend {name!r}; use 'auto', 'ollama', 'local', 'anthropic', 'claude_code' or "
                     "'baseline', or the file queue (export-tasks / import-results)")
