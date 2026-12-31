#!/usr/bin/env python3
"""MCP stdio server: runs headless Mistral Vibe (`vibe -p`) against the Mistral API."""
import json, os, re, shutil, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = "0.1.5"
EXTRA_BIN_DIRS = [os.path.expanduser("~/.local/bin"), "/opt/homebrew/bin", "/usr/local/bin"]
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
STOP_OUTCOMES = {"turn_limit", "token_limit", "price_limit", "deadline", "terminated", "length", "refusal"}
DEFAULT_READONLY_PREFIXES = ["rg", "grep", "head", "tail", "ls", "wc", "cat", "echo", "sed"]

WATCH_FILES = {"server.py": os.path.join(ROOT, "server", "server.py"),
               "mapping.json": os.path.join(ROOT, "mapping.json")}


def _mtimes():
    out = {}
    for name, path in WATCH_FILES.items():
        try:
            out[name] = os.path.getmtime(path)
        except OSError:
            out[name] = None
    return out


START_MTIMES = _mtimes()  # recorded at server start (module load)


def stale_warnings():
    """Footer warnings for watched files changed on disk since this server started."""
    now = _mtimes()
    return [f"stale: {name} ({WATCH_FILES[name]}) changed on disk since this server started; "
            f"restart the session to pick up the update"
            for name in WATCH_FILES if now.get(name) != START_MTIMES.get(name)]


def load_mapping():
    with open(os.path.join(ROOT, "mapping.json")) as f:
        return json.load(f)


def api_key():
    key = os.environ.get("MISTRAL_API_KEY")
    if key:
        return key
    r = subprocess.run(
        ["security", "find-generic-password", "-a", os.environ.get("USER", ""), "-s", "mistral-api-key", "-w"],
        capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def find_vibe():
    path = os.pathsep.join([os.environ.get("PATH", ""), *EXTRA_BIN_DIRS])
    return shutil.which("vibe", path=path)


def resolve(args, m):
    """Explicit model/effort win; else map claude_model (+claude_effort, default medium); else default. Invalid model/thinking pairs are errors, never substituted."""
    alias, thinking = m["default"]
    cm, ce = args.get("claude_model"), args.get("claude_effort") or "medium"
    if cm:
        try:
            alias, thinking = m["map"][cm.lower()][ce.lower()]
        except KeyError:
            raise ValueError(f"no mapping for claude_model={cm!r} claude_effort={ce!r}")
    if args.get("model"):
        alias = args["model"]
    if args.get("effort"):
        thinking = args["effort"]
    if alias not in m["models"]:
        raise ValueError(f"unknown model {alias!r} with thinking {thinking!r}; use one of {list(m['models'])}")
    levels = m["models"][alias]["thinking"]
    if thinking not in levels:
        raise ValueError(f"model {alias!r} supports thinking levels {levels}, got thinking {thinking!r}")
    return alias, m["models"][alias]["id"], thinking


def bash_prefixes(allowed):
    """Accept 'Bash(npm test:*)' (Claude style) or plain prefixes like 'npm test'; ignore other tool rules."""
    out = []
    for a in allowed or []:
        mt = re.fullmatch(r"Bash\((.*?)(:\*)?\)", a.strip())
        if mt:
            out.append(mt.group(1).strip())
        elif not re.fullmatch(r"(Read|Edit|Write|Glob|Grep|WebFetch|WebSearch|Task)(\(.*\))?|mcp__.*", a.strip()):
            out.append(a.strip())
    return [p for p in out if p]


def _marketplace_skills_dir(name, installed):
    """Skills dir of plugin `name` via its marketplace checkout (live repo for directory marketplaces).

    Returns None when marketplace resolution fails for any reason; the caller then falls back
    to the versioned cache installPath."""
    try:
        with open(os.path.expanduser("~/.claude/plugins/known_marketplaces.json")) as f:
            marketplaces = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
    mp_names = [k.split("@", 1)[1] for k in installed if k.split("@")[0] == name and "@" in k]
    for mp_name in mp_names:
        loc = (marketplaces.get(mp_name) or {}).get("installLocation")
        if not loc:
            continue
        try:
            with open(os.path.join(loc, ".claude-plugin", "marketplace.json")) as f:
                catalog = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        for entry in catalog.get("plugins") or []:
            if entry.get("name") != name:
                continue
            src = entry.get("source")
            if isinstance(src, dict):
                src = src.get("path")
            if not src:
                continue
            skills = os.path.join(os.path.normpath(os.path.join(loc, src)), "skills")
            if os.path.isdir(skills):
                return skills
    return None


def _resolve_plugin(name, installed):
    """(skills_dir, source_tag) for plugin `name`. source_tag is 'repo' when resolved through the
    marketplace checkout, 'cache-<version>' when the installPath fallback was used (version taken
    from the cache path). Raises ValueError when neither resolves."""
    resolved = _marketplace_skills_dir(name, installed)
    if resolved:
        return resolved, "repo"
    paths = [e["installPath"] for k, v in installed.items() if k.split("@")[0] == name for e in v]
    if not paths:
        raise ValueError(f"no installed Claude plugin named {name!r}")
    install = paths[-1]
    return os.path.join(install, "skills"), "cache-" + os.path.basename(os.path.normpath(install))


def resolve_skills(plugins):
    """(dirs, provenance): dirs for VIBE_SKILL_PATHS (including ~/.claude/skills), provenance as
    ['plan@repo', 'ponytail@cache-5.3.3'] for the footer. Marketplace checkout first (live repo
    for directory marketplaces, matching what Claude loads); installPath fallback only on failure."""
    dirs = [os.path.expanduser("~/.claude/skills")]
    prov = []
    if plugins:
        try:
            with open(os.path.expanduser("~/.claude/plugins/installed_plugins.json")) as f:
                installed = json.load(f)["plugins"]
        except (OSError, KeyError, json.JSONDecodeError):
            raise RuntimeError("cannot read ~/.claude/plugins/installed_plugins.json to resolve `skills`")
        for name in plugins:
            d, tag = _resolve_plugin(name, installed)
            dirs.append(d)
            prov.append(f"{name}@{tag}")
    return [d for d in dirs if os.path.isdir(d)], prov


def skill_dirs(plugins):
    """~/.claude/skills plus the skills dir of each named installed Claude plugin (e.g. 'plan', 'ponytail')."""
    return resolve_skills(plugins)[0]


def mistral_run(args):
    cwd = args.get("cwd")
    if not cwd or not os.path.isdir(cwd):
        raise ValueError("cwd must be an existing directory")
    vibe = find_vibe()
    if not vibe:
        raise RuntimeError("`vibe` not found. Install: uv tool install --python 3.14 mistral-vibe")
    key = api_key()
    if not key:
        raise RuntimeError("MISTRAL_API_KEY not set and not found in Keychain (service mistral-api-key)")
    alias, model_id, thinking = resolve(args, load_mapping())
    timeout = int(args.get("timeout", 900))
    max_turns = int(args.get("max_turns", 100))

    env = dict(os.environ)
    env["MISTRAL_API_KEY"] = key
    env["PATH"] = os.pathsep.join([env.get("PATH", ""), *EXTRA_BIN_DIRS])
    sdirs, sprov = resolve_skills(args.get("skills"))
    if sdirs:
        env["VIBE_SKILL_PATHS"] = json.dumps(sdirs)
    prefixes = list(dict.fromkeys([*DEFAULT_READONLY_PREFIXES, *bash_prefixes(args.get("allowed_tools"))]))
    env["VIBE_TOOLS__BASH__ALLOWLIST_EXTRA"] = json.dumps(prefixes)

    with tempfile.TemporaryDirectory(prefix="mistral-run-") as tmp:
        prompt_file, out_dir = os.path.join(tmp, "prompt.md"), os.path.join(tmp, "out")
        with open(prompt_file, "w") as f:
            f.write(args["prompt"])
        cmd = [vibe, "--workdir", cwd, "--trust", "--prompt-file", prompt_file,
               "--model", model_id, "--thinking", thinking, "--approval-policy", "accept-edits",
               "--max-turns", str(max_turns), "--time-limit", str(timeout), "--output-dir", out_dir]
        for d in args.get("add_dirs") or []:
            if not os.path.isdir(d):
                raise ValueError(f"add_dirs entry is not an existing directory: {d}")
            cmd += ["--add-dir", d]
        try:
            # vibe stops itself at --time-limit; the hard limit here only guards against a hung process
            t0 = time.monotonic()
            r = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               timeout=timeout + 60)
            wall = time.monotonic() - t0
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"vibe hung past {timeout + 60}s (edits made so far are kept in {cwd})")
        try:
            with open(os.path.join(out_dir, "export.json")) as f:
                exp = json.load(f)
        except (OSError, json.JSONDecodeError):
            exp = None

    if exp is None:
        raise RuntimeError(f"vibe exited {r.returncode} with no export: {(r.stderr or r.stdout)[-1500:]}")
    outcome = exp.get("outcome")
    usage = exp.get("usage") or {}
    lines = [r.stdout.strip()]
    if outcome != "finished":
        err = (exp.get("error") or {}).get("message") if isinstance(exp.get("error"), dict) else exp.get("error")
        lines.insert(0, f"[worker stopped: {outcome}{': ' + str(err) if err else ''}]"
                     + (" Work may be unfinished; edits so far are kept." if outcome in STOP_OUTCOMES else ""))
    toks = (f"tokens in={usage.get('input_tokens')} (cached={usage.get('cached_input_tokens')}) "
            f"out={usage.get('output_tokens')}")
    if usage.get("reasoning_tokens") is not None:  # only if export.json usage carries it
        toks += f" reason={usage['reasoning_tokens']}"
    lines.append(f"\n---\nmodel={alias} ({model_id}) thinking={thinking} wall={wall:.0f}s "
                 f"steps={exp.get('steps')} {toks}")
    lines.append(f"server={VERSION} skills={','.join(sprov) if sprov else 'none'}")
    lines.extend(stale_warnings())
    warns = exp.get("warnings") or []
    denied_all = [w.get("source", "?") for w in warns
                  if isinstance(w, dict) and "denied" in w.get("message", "")]
    if denied_all:
        names = list(dict.fromkeys(denied_all))
        lines.append(f"denied: {len(denied_all)} ({', '.join(names)})"
                     + " (add bash command prefixes to allowed_tools, dirs to add_dirs)")
    return "\n".join(lines)


def mistral_models(_):
    m = load_mapping()
    return json.dumps({"models": m["models"], "efforts": EFFORTS, "map": m["map"], "default": m["default"]}, indent=1)


TOOLS = {
    "mistral_run": (mistral_run, {
        "description": "Run a paid Mistral worker (headless Mistral Vibe) that can read/edit files and run allowed shell commands. Blocks until done. Give a self-contained prompt; verify with the project's tests or spot checks.",
        "inputSchema": {"type": "object", "required": ["prompt", "cwd"], "properties": {
            "prompt": {"type": "string", "description": "Complete self-contained instructions"},
            "cwd": {"type": "string", "description": "Absolute working directory"},
            "claude_model": {"type": "string", "enum": ["haiku", "sonnet", "opus", "fable"], "description": "Claude model this replaces; mapped via mapping.json"},
            "claude_effort": {"type": "string", "enum": EFFORTS, "description": "Claude effort this replaces; with claude_model picks Mistral model+thinking (default medium when claude_model is set)"},
            "model": {"type": "string", "enum": ["nano", "flash", "large"], "description": "Explicit override"},
            "effort": {"type": "string", "enum": ["none", "low", "medium", "high", "max"], "description": "Explicit thinking level override; must be valid for the model (see mistral_models)"},
            "allowed_tools": {"type": "array", "items": {"type": "string"}, "description": "Shell command prefixes the worker may run, e.g. 'npm test', 'python3', or 'Bash(cargo test:*)'. Edits in cwd/add_dirs are always allowed; the read-only set rg, grep, head, tail, ls, wc, cat, echo, sed is always merged in; any other command is denied. Chained commands (a && b) need every part allowed."},
            "add_dirs": {"type": "array", "items": {"type": "string"}, "description": "Extra absolute directories the worker may read AND edit besides cwd (--add-dir)."},
            "skills": {"type": "array", "items": {"type": "string"}, "description": "Installed Claude plugin names whose skills the worker should load, e.g. ['plan', 'ponytail']. ~/.claude/skills and ~/.agents/skills always load."},
            "max_turns": {"type": "integer", "description": "Max assistant turns, default 100"},
            "timeout": {"type": "integer", "description": "Seconds, default 900"}}}}),
    "mistral_models": (mistral_models, {
        "description": "List Mistral model aliases, thinking levels and the Claude model+effort mapping.",
        "inputSchema": {"type": "object", "properties": {}}}),
}


def handle(msg):
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None  # notification
    if method == "initialize":
        res = {"protocolVersion": msg["params"].get("protocolVersion", "2025-03-26"),
               "capabilities": {"tools": {}}, "serverInfo": {"name": "mistral", "version": VERSION}}
    elif method == "tools/list":
        res = {"tools": [{"name": n, **spec} for n, (_, spec) in TOOLS.items()]}
    elif method == "tools/call":
        p = msg["params"]
        fn = TOOLS.get(p["name"], (None,))[0]
        if not fn:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "unknown tool"}}
        try:
            res = {"content": [{"type": "text", "text": fn(p.get("arguments") or {})}]}
        except Exception as e:
            res = {"isError": True, "content": [{"type": "text", "text": str(e)}]}
    elif method == "ping":
        res = {}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}}
    return {"jsonrpc": "2.0", "id": mid, "result": res}


if __name__ == "__main__":
    for line in sys.stdin:
        if line.strip():
            out = handle(json.loads(line))
            if out:
                print(json.dumps(out), flush=True)
