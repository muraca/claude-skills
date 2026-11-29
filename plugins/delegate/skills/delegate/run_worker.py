#!/usr/bin/env python3
import argparse
import json
import os
import re
import stat
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

SKILL_DIR = Path(__file__).parent
CONFIG_PATH = SKILL_DIR / "workers.json"
STATE_PATH = Path.home() / ".cache" / "opencode-router-state.json"

MAX_FILE_BYTES = 200 * 1024  # 200 KB cap per attached file

RATE_LIMIT_KEYWORDS = (
    "429",
    "rate limit",
    "usage limit",
    "quota",
    "too many requests",
    "capacity",
    "free usage",
    "overloaded",
)

PERMANENT_ERROR_KEYWORDS = (
    "model not found",
    "does not exist",
    "not supported",
    "not available",
    "region",
    "unauthorized",
    "invalid model",
)

ANSI_ESCAPE_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] [router] {msg}", file=sys.stderr)


def strip_ansi(text: str) -> str:
    return ANSI_ESCAPE_RE.sub("", text)


def load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def is_in_cooldown(cooldowns: dict, model: str) -> bool:
    expires_at = cooldowns.get(model, 0)
    return time.time() < expires_at


def set_cooldown(cooldowns: dict, model: str, seconds: int) -> None:
    cooldowns[model] = time.time() + seconds


def validate_files(file_paths: list[str]) -> list[str]:
    """Filter out missing, special (/dev/null, pipes, sockets), binary, empty, or oversized files."""
    valid = []
    for raw_path in file_paths:
        if not raw_path or raw_path.startswith("/dev/"):
            log(f"Skipping special path: {raw_path}")
            continue

        p = Path(raw_path)
        try:
            st = p.stat()
        except OSError as exc:
            log(f"Skipping inaccessible file '{raw_path}': {exc}")
            continue

        if not stat.S_ISREG(st.st_mode):
            log(f"Skipping non-regular file: {raw_path}")
            continue

        if st.st_size == 0:
            log(f"Skipping empty file: {raw_path}")
            continue

        if st.st_size > MAX_FILE_BYTES:
            log(f"Skipping oversized file '{raw_path}' ({st.st_size} bytes > {MAX_FILE_BYTES})")
            continue

        try:
            sample = p.read_bytes()[:4096]
            if b"\x00" in sample:
                log(f"Skipping binary file: {raw_path}")
                continue
        except OSError:
            continue

        valid.append(str(p))

    return valid


def discover_free_models(state: dict, cache_ttl_sec: int) -> list[str]:
    cached = state.get("_discovered_free", {})
    if cached and (time.time() - cached.get("timestamp", 0)) < cache_ttl_sec:
        models = cached.get("models", [])
        if models:
            return models

    try:
        res = subprocess.run(
            ["opencode", "models"],
            input="",
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode != 0:
            log(f"Model discovery failed: {strip_ansi(res.stderr).strip()}")
            return []
    except Exception as exc:
        log(f"Model discovery error: {exc}")
        return []

    discovered = [
        strip_ansi(line).strip()
        for line in res.stdout.splitlines()
        if "/" in line and "free" in line.lower()
    ]

    if discovered:
        state["_discovered_free"] = {
            "timestamp": time.time(),
            "models": discovered,
        }
        save_state(state)

    return discovered


def resolve_models(raw_models, state: dict, cache_ttl_sec: int) -> list[str]:
    if raw_models == "auto-free":
        return discover_free_models(state, cache_ttl_sec)

    if isinstance(raw_models, list):
        resolved = []
        for entry in raw_models:
            if entry == "auto-free":
                for m in discover_free_models(state, cache_ttl_sec):
                    if m not in resolved:
                        resolved.append(m)
            elif entry not in resolved:
                resolved.append(entry)
        return resolved

    return []


def snapshot_mtimes(files: list[str]) -> dict[str, float]:
    snap = {}
    for f in files:
        try:
            snap[f] = os.path.getmtime(f)
        except OSError:
            pass
    return snap


def run_opencode(model: str, prompt: str, files: list[str]) -> tuple[int, str, str, str]:
    """
    Returns (exit_code, clean_stdout, clean_stderr, failure_type)
    where failure_type is '', 'rate_limit', 'permanent', or 'empty'.
    """
    cmd = ["opencode", "run", "--model", model]
    for f in files:
        cmd.extend(["--file", f])
    cmd.append(prompt)

    env = os.environ.copy()
    env.setdefault("NO_COLOR", "1")
    env.setdefault("CI", "true")
    # Prevent interactive permission prompts from hanging headless runs
    env.setdefault("OPENCODE_CONFIG_CONTENT", json.dumps({"permission": "allow"}))

    before_mtimes = snapshot_mtimes(files)

    try:
        # input="" opens a real empty pipe so OpenCode never sees /dev/null as stdin
        res = subprocess.run(
            cmd,
            input="",
            capture_output=True,
            text=True,
            timeout=180,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return 124, "", "Execution timed out after 180s", "rate_limit"
    except Exception as exc:
        return 1, "", str(exc), ""

    out = strip_ansi(res.stdout).strip()
    err = strip_ansi(res.stderr).strip()
    combined = f"{out}\n{err}".lower()

    if any(k in combined for k in PERMANENT_ERROR_KEYWORDS):
        return res.returncode or 1, out, err, "permanent"

    if any(k in combined for k in RATE_LIMIT_KEYWORDS):
        return res.returncode or 1, out, err, "rate_limit"

    if res.returncode != 0:
        return res.returncode, out, err, ""

    after_mtimes = snapshot_mtimes(files)
    files_modified = after_mtimes != before_mtimes

    if not out and not files_modified:
        return 1, out, "Model returned empty output and modified no files.", "empty"

    return 0, out, err, ""


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Delegate a self-contained task to an OpenCode model profile with auto-discovery and fallback."
    )
    parser.add_argument("--profile", required=True, help="Profile name defined in workers.json")
    parser.add_argument("--prompt", default="", help="Self-contained task instructions for the worker")
    parser.add_argument("--file", action="append", default=[], help="Target file path to attach (repeatable)")
    parser.add_argument("--list-models", action="store_true", help="Print resolved models for the profile and exit")
    parser.add_argument("--user-requested", action="store_true", help="Required for paid (manual) profiles, only when the user named the profile")
    args = parser.parse_args()

    if not CONFIG_PATH.exists():
        log(f"Config file not found at {CONFIG_PATH}")
        sys.exit(1)

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    profiles = config.get("profiles", {})

    if args.profile not in profiles:
        log(f"Profile '{args.profile}' not found in workers.json.")
        sys.exit(1)

    cooldown_sec = config.get("cooldown_minutes", 60) * 60
    cache_ttl_sec = config.get("discovery_cache_minutes", 15) * 60

    state = load_state()
    cooldowns = state.setdefault("cooldowns", {})

    profile = profiles[args.profile]
    if profile.get("manual") and not args.user_requested and not args.list_models:
        log(f"Profile '{args.profile}' is paid and manual-only. Use it only when the user names it, then pass --user-requested.")
        sys.exit(3)

    raw_models = profile.get("models", [])
    models = resolve_models(raw_models, state, cache_ttl_sec)

    if args.list_models:
        for m in models:
            status = "cooldown" if is_in_cooldown(cooldowns, m) else "ready"
            print(f"{m} [{status}]")
        sys.exit(0)

    if not args.prompt.strip():
        log("--prompt is required unless --list-models is specified.")
        sys.exit(1)

    if not models:
        log(f"No models resolved for profile '{args.profile}'. Fallback required.")
        sys.exit(2)

    valid_files = validate_files(args.file)

    for model in models:
        if is_in_cooldown(cooldowns, model):
            log(f"Skipping {model} (in cooldown)")
            continue

        log(f"Trying {model}...")
        code, out, err, failure_type = run_opencode(model, args.prompt, valid_files)

        if code == 0:
            log(f"Success with {model}.")
            print(out)
            sys.exit(0)

        if failure_type == "permanent":
            log(f"{model} unavailable ({err}); placing in 24h cooldown.")
            set_cooldown(cooldowns, model, 24 * 3600)
            save_state(state)
        elif failure_type == "rate_limit":
            log(f"{model} hit rate limit or timeout; placing in cooldown.")
            set_cooldown(cooldowns, model, cooldown_sec)
            save_state(state)
        else:
            log(f"{model} failed (code {code}): {err}")

    log(f"All models in profile '{args.profile}' are exhausted or unavailable. Fallback required.")
    sys.exit(2)


if __name__ == "__main__":
    main()
