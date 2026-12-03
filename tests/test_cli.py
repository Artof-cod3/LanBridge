"""CLI: exit codes, error messages and machine-readable output."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from lanbridge.cli import main
from lanbridge.settings import Settings


def run(argv):
    """Run the CLI with both streams captured, returning (code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def write_config(tmp, text):
    path = Path(tmp) / "lanbridge.toml"
    path.write_text(text, encoding="utf-8")
    return path


class ErrorPathTest(unittest.TestCase):
    def test_bad_config_exits_2_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_config(tmp, '[site]\nsubnet = "banana"\n')
            code, out, err = run(["-c", str(path), "doctor"])
        self.assertEqual(code, 2)
        self.assertIn("site.subnet", err)
        self.assertNotIn("Traceback", err)

    def test_missing_config_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "absent.toml"
            code, out, err = run(["-c", str(path), "plan"])
        self.assertEqual(code, 0)
        self.assertIn("192.168.50.0/24", out)


class InitTest(unittest.TestCase):
    def test_init_writes_once_then_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "lanbridge.toml"
            self.assertEqual(run(["init", str(target)])[0], 0)
            self.assertTrue(target.exists())
            code, out, err = run(["init", str(target)])
        self.assertEqual(code, 1)
        self.assertIn("already exists", err)

    def test_force_overwrites_an_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "lanbridge.toml"
            target.write_text("# stale\n", encoding="utf-8")
            self.assertEqual(run(["init", "--force", str(target)])[0], 0)
            self.assertIn("[site]", target.read_text(encoding="utf-8"))


class GenJsonTest(unittest.TestCase):
    def test_gen_json_lists_files_that_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Settings().save(Path(tmp) / "lanbridge.toml")
            out = Path(tmp) / "out"
            code, stdout, err = run([
                "-c", str(cfg), "gen", "-t", "softether", "-r", "client",
                "-o", str(out), "--json",
            ])
            data = json.loads(stdout)
            self.assertEqual(code, 0)
            self.assertEqual(data["transport"], "softether")
            self.assertTrue(data["files"])
            for item in data["files"]:
                self.assertTrue((out / item["path"]).is_file(), item["path"])
                self.assertGreater(item["size"], 0)


class DoctorJsonTest(unittest.TestCase):
    def test_doctor_json_is_machine_readable(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Settings().save(Path(tmp) / "lanbridge.toml")
            code, out, err = run(["-c", str(cfg), "doctor", "--json"])
            data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertIn(data["verdict"], ("ok", "warn"))
        self.assertTrue(data["checks"])
