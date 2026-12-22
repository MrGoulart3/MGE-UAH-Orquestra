"""Offline tests for the generic delegation (fake executors, no network)."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: Path):
    """Import a script by path (also files without .py suffix)."""
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


D = load("delegate", ROOT / "delegate/delegate.py")
QA = load("qual_agente", ROOT / "bin/qual_agente")


class DelegateTest(unittest.TestCase):
    def run_cli(self, tmp, executors, name, *flags, **extra):
        config = tmp / "c.json"
        config.write_text(json.dumps({"executors": executors, **extra}))
        brief = tmp / "b.md"
        brief.write_text("do the thing")
        return D.main([name, str(brief), "--cwd", str(tmp), "--config", str(config), *flags])

    def folder(self, tmp):
        return next((tmp / ".delegacoes").iterdir())

    def test_brief_to_result_and_meta(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            self.assertEqual(0, self.run_cli(tmp, {"fake": {"cmd": ["cat"]}}, "fake", "--funcao", "demo"))
            out = (self.folder(tmp) / "saida-fake.txt").read_text()
            self.assertIn("do the thing", out)
            self.assertIn("EXECUTOR", out)
            self.assertEqual("demo", json.loads((self.folder(tmp) / "meta.json").read_text())["funcao"])

    def test_commit_and_cluster_write_need_authorization(self):
        with tempfile.TemporaryDirectory() as t:
            ex = {"fake": {"cmd": ["cat"]}}
            self.assertEqual(2, self.run_cli(Path(t), ex, "fake", "--commit"))
            self.assertEqual(2, self.run_cli(Path(t), ex, "fake", "--clusters", "escrita"))
            self.assertEqual(0, self.run_cli(Path(t), ex, "fake", "--commit", "--autorizado", "op 01/01 scope"))

    def test_push_subcommand_is_denied_by_shim(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            subprocess.run(["git", "init", "-q", str(tmp)], check=True)
            cmd = ["sh", "-c", "git $0; echo rc=$?", "push"]
            self.run_cli(tmp, {"fake": {"cmd": cmd}}, "fake")
            out = (self.folder(tmp) / "saida-fake.txt").read_text()
            self.assertIn("denied", out)
            self.assertIn("rc=77", out)

    def test_other_git_commands_still_work(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            subprocess.run(["git", "init", "-q", str(tmp)], check=True)
            self.run_cli(tmp, {"fake": {"cmd": ["sh", "-c", "git -C . status -s; echo rc=$?"]}}, "fake")
            self.assertIn("rc=0", (self.folder(tmp) / "saida-fake.txt").read_text())

    def test_idle_timeout_and_cap(self):
        with tempfile.TemporaryDirectory() as t:
            ex = {"slow": {"cmd": ["sleep", "30"]}}
            self.assertEqual(125, self.run_cli(Path(t), ex, "slow", "--idle", "1"))
            self.assertEqual(124, self.run_cli(Path(t), ex, "slow", "--max", "1"))

    def test_parar_file_stops_run(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            stop = tmp / "PARAR"
            stop.write_text("")
            code = D.run_executor({"cmd": ["sleep", "30"]}, "x", tmp, tmp / "o.txt", stop, 100, 100)
            self.assertEqual(126, code)

    def test_fallback_when_no_quota(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            ex = {"a": {"cmd": ["sh", "-c", "echo usage limit reached; exit 1"], "fallback": "b"},
                  "b": {"cmd": ["cat"]}}
            code = self.run_cli(tmp, ex, "a", no_quota_patterns=["usage limit"])
            meta = json.loads((self.folder(tmp) / "meta.json").read_text())
            self.assertEqual((0, ["a", "b"]), (code, meta["tried"]))

    def test_parar_is_terminal_even_with_fallback_configured(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            marker = tmp / "second-ran"
            ex = {"a": {"cmd": ["sh", "-c", "echo quota; touch PARAR_NOW; sleep 30"], "fallback": "b"},
                  "b": {"cmd": ["sh", "-c", f"touch {marker}"]}}
            config = tmp / "c.json"
            config.write_text(json.dumps({"executors": ex, "no_quota_patterns": ["quota"]}))
            brief = tmp / "b.md"
            brief.write_text("x")
            state = tmp / "state"
            import threading, time
            def stopper():
                for _ in range(100):
                    time.sleep(0.1)
                    for f in state.glob("*"):
                        (f / "PARAR").write_text("")
                        return
            threading.Thread(target=stopper, daemon=True).start()
            code = D.main(["a", str(brief), "--cwd", str(tmp), "--config", str(config),
                           "--state-dir", str(state)])
            self.assertEqual(126, code)
            self.assertFalse(marker.exists())
            meta = json.loads(next(state.iterdir()).joinpath("meta.json").read_text())
            self.assertEqual(["a"], meta["tried"])

    def test_idle_and_cap_are_terminal_with_fallback(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            ex = {"a": {"cmd": ["sh", "-c", "echo quota; sleep 30"], "fallback": "b"},
                  "b": {"cmd": ["cat"]}}
            for flag, expected in (("--idle", 125), ("--max", 124)):
                code = self.run_cli(tmp, ex, "a", flag, "1", no_quota_patterns=["quota"])
                self.assertEqual(expected, code)
                meta = json.loads(sorted((tmp / ".delegacoes").iterdir())[-1].joinpath("meta.json").read_text())
                self.assertEqual(["a"], meta["tried"])

    def test_timeout_kills_the_whole_process_group(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            pidfile = tmp / "child.pid"
            cmd = ["sh", "-c", f"sleep 60 & echo $! > {pidfile}; wait"]
            code = D.run_executor({"cmd": cmd}, "x", tmp, tmp / "o.txt", tmp / "PARAR", 100, 1)
            self.assertEqual(124, code)
            pid = int(pidfile.read_text())
            import os, time
            time.sleep(0.3)
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_children_ignoring_sigterm_die_after_leader_exits(self):
        import os, time
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            pidfile = tmp / "child.pid"
            inner = "trap '' TERM; sleep 60"
            cmd = ["sh", "-c", f"sh -c \"{inner}\" & echo $! > {pidfile}; trap 'exit 0' TERM; sleep 60 & wait"]
            code = D.run_executor({"cmd": cmd}, "x", tmp, tmp / "o.txt", tmp / "PARAR", 100, 1)
            self.assertEqual(124, code)
            pid = int(pidfile.read_text())
            time.sleep(0.3)
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_expired_deadline_does_not_start_executor(self):
        import time
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            marker = tmp / "started"
            code = D.run_executor({"cmd": ["touch", str(marker)]}, "x", tmp, tmp / "o.txt", tmp / "PARAR",
                                  10, 10, deadline=time.monotonic() - 1)
            self.assertEqual(124, code)
            self.assertFalse(marker.exists())

    def test_oversized_prompt_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            with self.assertRaises(PermissionError):
                D.run_executor({"cmd": ["cat"]}, "x" * (D.MAX_STDIN_BYTES + 1), tmp,
                               tmp / "o.txt", tmp / "PARAR", 10, 10)

    def test_audit_files_are_private_and_state_dir_is_honored(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            state = tmp / "outside"
            self.run_cli(tmp, {"fake": {"cmd": ["cat"]}}, "fake", "--state-dir", str(state))
            folder = next(state.iterdir())
            for f in folder.iterdir():
                self.assertEqual(0o600, f.stat().st_mode & 0o777, f.name)
            self.assertEqual(0o700, folder.stat().st_mode & 0o777)
            self.assertFalse((tmp / ".delegacoes").exists())

    def test_advisor_tiers(self):
        self.assertEqual("FREE", QA.advise(10, 5))
        self.assertEqual("PREMIUM", QA.advise(85, 2))
        self.assertEqual("WAIT", QA.advise(96, 2))


if __name__ == "__main__":
    unittest.main()
