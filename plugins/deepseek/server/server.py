#!/usr/bin/env python3
"""MCP stdio server: runs headless Claude Code against DeepSeek's Anthropic-compatible API."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_URL = "https://api.deepseek.com/anthropic"
EFFORTS = ["low", "medium", "high", "xhigh", "max"]


def load_mapping():
    with open(os.path.join(ROOT, "mapping.json")) as f:
        return json.load(f)


def api_key():
    key = os.environ.get("DEEPSEEK_API_KEY")
    if key:
        return key
    r = subprocess.run(
        ["security", "find-generic-password", "-a", os.environ.get("USER", ""), "-s", "deepseek-api-key", "-w"],
        capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def resolve(args, m):
    """Explicit model/effort win; else map claude_model (+claude_effort, default medium); else default."""
    alias, effort = m["default"]
    cm, ce = args.get("claude_model"), args.get("claude_effort") or "medium"
    if cm:
        try:
            alias, effort = m["map"][cm.lower()][ce.lower()]
        except KeyError:
            raise ValueError(f"no mapping for claude_model={cm!r} claude_effort={ce!r}")
    alias = args.get("model") or alias
    effort = args.get("effort") or effort
    if alias not in m["models"]:
        raise ValueError(f"unknown model {alias!r}; use one of {list(m['models'])}")
    if effort not in EFFORTS:
        raise ValueError(f"unknown effort {effort!r}; use one of {EFFORTS}")
    return alias, m["models"][alias], effort


def deepseek_run(args):
    cwd = args.get("cwd")
    if not cwd or not os.path.isdir(cwd):
        raise ValueError("cwd must be an existing directory")
    key = api_key()
    if not key:
        raise RuntimeError("DEEPSEEK_API_KEY not set and not found in Keychain (service deepseek-api-key)")
    alias, model_id, effort = resolve(args, load_mapping())
    timeout = int(args.get("timeout", 900))

    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    env.update({
        "ANTHROPIC_BASE_URL": BASE_URL,
        "ANTHROPIC_AUTH_TOKEN": key,
        "ANTHROPIC_MODEL": model_id,
        "ANTHROPIC_SMALL_FAST_MODEL": model_id,
        "ANTHROPIC_DEFAULT_OPUS_MODEL": model_id,
        "ANTHROPIC_DEFAULT_SONNET_MODEL": model_id,
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": model_id,
        "CLAUDE_CODE_SUBAGENT_MODEL": model_id,
    })
    cmd = ["claude", "-p", args["prompt"], "--output-format", "json",
           "--permission-mode", "acceptEdits", "--effort", effort]
    if args.get("mcp_config"):
        cmd += ["--mcp-config", *args["mcp_config"]]
    if args.get("allowed_tools"):
        cmd += ["--allowedTools", *args["allowed_tools"]]
    for d in args.get("add_dirs") or []:
        if not os.path.isdir(d):
            raise ValueError(f"add_dirs entry is not an existing directory: {d}")
        cmd += ["--add-dir", d]

    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"timed out after {timeout}s (edits made so far are kept in {cwd})")

    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude exited {r.returncode}: {(r.stderr or r.stdout)[-1500:]}")
    usage = out.get("usage", {})
    lines = [out.get("result", "")]
    lines.append(f"\n---\nmodel={alias} ({model_id}) effort={effort} turns={out.get('num_turns')} "
                 f"tokens in={usage.get('input_tokens')} out={usage.get('output_tokens')} "
                 f"(cost not computed: claude's cost field uses Anthropic prices)")
    if out.get("is_error"):
        lines.insert(0, "[worker reported error]")
    denials = out.get("permission_denials")
    if isinstance(denials, list) and denials:
        def _d(d):
            if not isinstance(d, dict):
                return str(d)
            ti = d.get("tool_input") or {}
            arg = ti.get("command") or ti.get("file_path") or ""
            return f"{d.get('tool_name', '?')}({arg[:60]})" if arg else d.get("tool_name", "?")
        lines.append("denied: " + ", ".join(_d(d) for d in denials))
    return "\n".join(lines)


def deepseek_models(_):
    m = load_mapping()
    return json.dumps({"models": m["models"], "efforts": EFFORTS, "map": m["map"], "default": m["default"]}, indent=1)


TOOLS = {
    "deepseek_run": (deepseek_run, {
        "description": "Run a paid DeepSeek worker (headless Claude Code on DeepSeek) that can read/edit files and use your MCP servers and skills. Blocks until done. Give a self-contained prompt; verify with the project's tests/gate or spot checks.",
        "inputSchema": {"type": "object", "required": ["prompt", "cwd"], "properties": {
            "prompt": {"type": "string", "description": "Complete self-contained instructions"},
            "cwd": {"type": "string", "description": "Absolute working directory"},
            "claude_model": {"type": "string", "enum": ["haiku", "sonnet", "opus", "fable"], "description": "Claude model this replaces; mapped via mapping.json"},
            "claude_effort": {"type": "string", "enum": EFFORTS, "description": "Claude effort this replaces; with claude_model picks DeepSeek model+effort (default medium when claude_model is set)"},
            "model": {"type": "string", "enum": ["flash", "pro"], "description": "Explicit override"},
            "effort": {"type": "string", "enum": EFFORTS, "description": "Explicit override"},
            "allowed_tools": {"type": "array", "items": {"type": "string"}, "description": "Extra pre-approved tools, e.g. 'Bash(npm test:*)', 'mcp__code-review-graph__*'. Edits are always allowed; other tools are denied unless listed."},
            "add_dirs": {"type": "array", "items": {"type": "string"}, "description": "Extra absolute directories the worker may read AND edit besides cwd (--add-dir). Needed when the task touches paths outside cwd."},
            "mcp_config": {"type": "array", "items": {"type": "string"}, "description": "Extra MCP config files or JSON strings for the worker (--mcp-config). Needed for MCP servers that are project-scoped elsewhere, e.g. code-review-graph."},
            "timeout": {"type": "integer", "description": "Seconds, default 900"}}}}),
    "deepseek_models": (deepseek_models, {
        "description": "List DeepSeek model aliases and the Claude model+effort mapping.",
        "inputSchema": {"type": "object", "properties": {}}}),
}


def handle(msg):
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None  # notification
    if method == "initialize":
        res = {"protocolVersion": msg["params"].get("protocolVersion", "2025-03-26"),
               "capabilities": {"tools": {}}, "serverInfo": {"name": "deepseek", "version": "0.2.3"}}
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
