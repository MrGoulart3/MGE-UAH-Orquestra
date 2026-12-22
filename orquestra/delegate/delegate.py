#!/usr/bin/env python3
"""Delegate a written brief to a cheaper executor agent and keep an audit trail.

Flow: brief -> executor (stdin) -> result in <cwd>/.delegacoes/<id>/.
Safeguards are PARTIAL, not a sandbox: the executor runs with YOUR privileges.
A PATH shim refuses the push subcommand and the prompt forbids commits and
cluster writes unless --autorizado is given. Runs stop on a PARAR file, on
inactivity or on a hard cap; all three are terminal (no fallback) and kill the
whole process group. An executor that reports "no quota" falls back to the next.
For real isolation use a separate user/container without push credentials.
Stdlib only; executors are plain commands from a JSON file (see example).
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import stat
import signal
import subprocess
import sys
import tempfile
import threading
import time

RULES = (
    "You are the EXECUTOR of a delegation. Do only what the brief asks, inside its scope. "
    "Do not delegate to other AIs, do not message other agents, never push, never use sudo, "
    "never delete recursively, never accept purchases or paid credits."
)
SHIM = """#!/bin/sh
# Generated shim: refuses the push subcommand, forwards everything else to the real git.
for a in "$@"; do
  case "$a" in
    push) echo "push is denied for executors" >&2; exit 77;;
    -*) continue;;
    *) break;;
  esac
done
exec "$REAL_GIT" "$@"
"""
EXIT_PARAR, EXIT_IDLE, EXIT_CAP, EXIT_DENIED = 126, 125, 124, 2
TERMINAL = {EXIT_PARAR, EXIT_IDLE, EXIT_CAP}
MAX_STDIN_BYTES = 1_000_000


def load_config(path: str | None = None) -> dict:
    """Load the executor table from JSON (path, $DELEGATE_CONFIG or default)."""
    file = Path(path or os.environ.get("DELEGATE_CONFIG")
                or "~/.config/mge-orchestra/delegate.json").expanduser()
    return json.loads(file.read_text(encoding="utf-8"))


def check_authorization(args: argparse.Namespace) -> None:
    """Commits and cluster writes require an explicit, non-empty --autorizado."""
    needs = args.commit or args.clusters == "escrita"
    if needs and not (args.autorizado or "").strip():
        raise PermissionError('--commit / --clusters escrita need --autorizado "<who> <date> <scope>"')


def build_prompt(args: argparse.Namespace, brief: str) -> str:
    """Prepend the fixed rules (and any authorization) to the brief text."""
    extra = []
    if args.commit:
        extra.append(f"COMMIT: allowed, local only, listed files only. Authorization: {args.autorizado}.")
    else:
        extra.append("COMMIT: forbidden.")
    if args.clusters == "escrita":
        extra.append(f"CLUSTERS: write allowed. Authorization: {args.autorizado}.")
    elif args.clusters == "leitura":
        extra.append("CLUSTERS: read-only commands only.")
    else:
        extra.append("CLUSTERS: forbidden (no ssh/scp/rsync).")
    return "\n".join([RULES, *extra, "", brief])


def make_shim(directory: Path) -> Path:
    """Write the git shim that denies the push subcommand into `directory`."""
    shim = directory / "git"
    shim.write_text(SHIM, encoding="utf-8")
    shim.chmod(shim.stat().st_mode | stat.S_IXUSR)
    return directory


def kill_group(proc: subprocess.Popen) -> None:
    """Terminate the executor's whole process group (it was started as a session leader).

    SIGTERM first, then SIGKILL to the group unconditionally: children may outlive the
    leader, so the leader exiting early is not proof that the group is gone.
    """
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass
    reap_group(proc)


def reap_group(proc: subprocess.Popen) -> None:
    """SIGKILL anything left in the executor's process group, then reap the leader."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    proc.wait()


def feed_stdin(proc: subprocess.Popen, data: bytes) -> None:
    """Write the prompt from a thread so a stuck reader cannot stall the clock."""
    try:
        proc.stdin.write(data)
        proc.stdin.close()
    except (BrokenPipeError, ValueError, OSError):
        pass


def write_private(path: Path, text: str) -> None:
    """Create a file readable only by the current user (0600)."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)


def run_executor(spec: dict, prompt: str, workdir: Path, out: Path, stop: Path,
                 idle: float, cap: float, deadline: float | None = None) -> int:
    """Run one executor; return its exit code or 124/125/126 on cap/idle/PARAR.

    The clock is monotonic and starts before anything is sent; `deadline` (a
    time.monotonic() value) bounds a whole delegation including fallbacks.
    """
    start = time.monotonic()
    limit = start + cap if deadline is None else min(start + cap, deadline)
    data = prompt.encode()
    if len(data) > MAX_STDIN_BYTES:
        raise PermissionError(f"prompt is {len(data)} bytes; limit is {MAX_STDIN_BYTES}")
    if stop.exists():
        return EXIT_PARAR
    if deadline is not None and start >= deadline:
        return EXIT_CAP   # the whole delegation's time is already used up: do not start a fallback
    cmd = [part.replace("{model}", spec.get("model", "")) for part in spec["cmd"]]
    env = dict(os.environ)
    env.update({k: str(Path(v).expanduser()) if v.startswith("~") else v
                for k, v in spec.get("env", {}).items()})
    with tempfile.TemporaryDirectory() as tmp:
        real = subprocess.run(["sh", "-c", "command -v git"], capture_output=True, text=True).stdout.strip()
        env["REAL_GIT"] = real or "git"
        env["PATH"] = f"{make_shim(Path(tmp))}{os.pathsep}{env.get('PATH', '')}"
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as sink:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=sink,
                                    stderr=subprocess.STDOUT, cwd=workdir, env=env,
                                    start_new_session=True)
            threading.Thread(target=feed_stdin, args=(proc, data), daemon=True).start()
            last, size = start, 0
            while proc.poll() is None:
                time.sleep(0.2)
                now = time.monotonic()
                if out.stat().st_size != size:
                    size, last = out.stat().st_size, now
                reason = (EXIT_PARAR if stop.exists() else EXIT_CAP if now >= limit
                          else EXIT_IDLE if now - last > idle else 0)
                if reason:
                    kill_group(proc)
                    return reason
            code = proc.returncode
            reap_group(proc)   # the leader is done; no child may keep running unsupervised
            return code


def delegate(args: argparse.Namespace, config: dict) -> int:
    """Run the chosen executor (with fallbacks) and write the audit folder."""
    check_authorization(args)
    brief = Path(args.brief).read_text(encoding="utf-8")
    state = args.state_dir or os.environ.get("DELEGATE_STATE_DIR") or config.get("state_dir")
    base = Path(state).expanduser().resolve() if state else Path(args.cwd).resolve() / ".delegacoes"
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = base / (time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}")
    folder.mkdir(mode=0o700)
    write_private(folder / "brief.md", brief)
    prompt = build_prompt(args, brief)
    patterns = [re.compile(p, re.I) for p in config.get("no_quota_patterns", [])]
    cap = args.max or config.get("max_seconds", 7200)
    deadline = time.monotonic() + cap
    name, tried, code = args.executor, [], 1
    while name and name not in tried:
        tried.append(name)
        spec = config["executors"][name]
        out = folder / f"saida-{name}.txt"
        code = run_executor(spec, prompt, Path(args.cwd), out, folder / "PARAR",
                            args.idle or config.get("idle_seconds", 900), cap, deadline)
        if code in TERMINAL:
            break  # PARAR, idle and cap never fall back to another executor
        text = out.read_text(errors="replace") if out.exists() else ""
        if code != 0 and any(p.search(text) for p in patterns):
            name = spec.get("fallback")
            continue
        break
    meta = {"executor": tried[-1], "tried": tried, "exit": code, "funcao": args.funcao,
            "autorizado": args.autorizado, "commit": args.commit, "clusters": args.clusters}
    write_private(folder / "meta.json", json.dumps(meta, indent=2))
    print(folder)
    return code


def parser() -> argparse.ArgumentParser:
    """Command-line interface."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("executor")
    p.add_argument("brief", type=Path)
    p.add_argument("--funcao", default="", help="short label shown by dashboards")
    p.add_argument("--commit", action="store_true", help="allow local commits (needs --autorizado)")
    p.add_argument("--clusters", choices=("leitura", "escrita"))
    p.add_argument("--autorizado", default="")
    p.add_argument("--cwd", default=".")
    p.add_argument("--config")
    p.add_argument("--state-dir", default="", help="keep briefs/logs here (0600), outside the checkout")
    p.add_argument("--idle", type=float, default=0)
    p.add_argument("--max", type=float, default=0)
    return p


def main(argv: list[str] | None = None) -> int:
    """Entry point; denied requests exit with code 2."""
    args = parser().parse_args(argv)
    try:
        return delegate(args, load_config(args.config))
    except PermissionError as error:
        print(f"denied: {error}", file=sys.stderr)
        return EXIT_DENIED


if __name__ == "__main__":
    raise SystemExit(main())
