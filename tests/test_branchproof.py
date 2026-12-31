import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LocalRepositories(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.work = self.folder / "work"
        self.remote = self.folder / "receiver.git"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0")
        self.git(self.folder, "init", "--bare", "--template=", "-b", "main", str(self.remote))
        self.git(self.folder, "init", "--template=", "-b", "main", str(self.work))
        self.config("user.name", "Test Fixture")
        self.config("user.email", "fixture@example.invalid")
        self.git(self.work, "commit", "--allow-empty", "-m", "base")
        self.git(self.work, "remote", "add", "origin", str(self.remote))
        self.git(self.work, "push", "origin", "HEAD:refs/heads/main", "HEAD:refs/heads/review-42")
        self.git(self.work, "switch", "-c", "my-fix", "--track", "origin/review-42")
        self.config("push.default", "upstream")
        self.git(self.work, "commit", "--allow-empty", "-m", "change")

    def command(self, cwd, *args, check=True):
        return subprocess.run(args, cwd=cwd, env=self.env, capture_output=True, text=True, check=check)

    def git(self, cwd, *args):
        return self.command(cwd, "git", *args).stdout.strip()

    def config(self, key, value):
        self.git(self.work, "config", key, value)

    def cli(self, *args):
        return self.command(self.folder, sys.executable, str(ROOT / "branchproof_push.py"),
                            "--repo", str(self.work), *args, check=False)

    def test_upstream_agrees_with_native_git_without_push(self):
        for mode in ("upstream", "tracking"):
            with self.subTest(mode=mode):
                self.config("push.default", mode)
                target = self.cli("--expect", "origin", "review-42")
                self.assertEqual(target.returncode, 0, target.stderr)
                self.assertEqual(target.stdout.strip(), "origin refs/heads/review-42")
                self.assertIn("refs/heads/my-fix:refs/heads/review-42", self.git(self.work, "push", "--porcelain", "--dry-run"))
                self.assertEqual(self.cli("--expect", "origin", "my-fix").returncode, 1)
        self.assertEqual(self.git(self.remote, "rev-parse", "review-42"), self.git(self.work, "rev-parse", "HEAD~"))
        self.assertEqual(self.git(self.work, "rev-parse", "--abbrev-ref", "@{upstream}"), "origin/review-42")

    def test_current_and_simple(self):
        self.config("push.default", "current")
        self.assertEqual(self.cli("--expect", "origin", "my-fix").returncode, 0)
        self.config("push.default", "simple")
        self.assertEqual(self.cli().returncode, 2)
        self.git(self.work, "branch", "-m", "review-42")
        self.assertEqual(self.cli("--expect", "origin", "review-42").returncode, 0)

    def test_unsupported_config_is_explicit(self):
        for key, value in (("branch.my-fix.pushRemote", "other"), ("remote.origin.mirror", "true"),
                           ("remote.origin.push", "HEAD:refs/heads/elsewhere"), ("push.default", "matching")):
            with self.subTest(key=key):
                self.config(key, value)
                self.assertEqual(self.cli().returncode, 2)
                self.git(self.work, "config", "--unset", key)
        self.git(self.work, "switch", "--detach")
        self.assertEqual(self.cli().returncode, 2)

    @unittest.skipUnless(os.environ.get("ORCA_SOURCE"), "set ORCA_SOURCE to a reviewed Orca checkout")
    def test_orca_target_and_push(self):
        source = Path(os.environ["ORCA_SOURCE"]).resolve()

        def resolve():
            result = self.command(self.work, "node", str(ROOT / "tests/orca_resolver.mjs"),
                                  str(source), str(self.work))
            return json.loads(result.stdout)

        for mode in ("upstream", "tracking"):
            self.config("push.default", mode)
            self.assertEqual(resolve(), {"kind": "target", "remote": "origin", "refspec": "HEAD:refs/heads/review-42"})
        self.config("branch.my-fix.base", "origin/review-42")
        self.assertNotEqual(resolve()["kind"], "target")
        self.git(self.work, "config", "--unset", "branch.my-fix.base")
        self.config("branch.my-fix.merge", "refs/heads/main")
        self.assertNotEqual(resolve()["kind"], "target")
        self.config("branch.my-fix.merge", "refs/heads/review-42")
        self.git(self.work, "push", "origin", "HEAD~:refs/heads/my-fix")
        target = resolve()
        self.assertEqual(target["kind"], "target")
        self.git(self.work, "push", "--set-upstream", "--end-of-options", target["remote"], target["refspec"])
        self.assertEqual(self.git(self.remote, "rev-parse", "review-42"), self.git(self.work, "rev-parse", "HEAD"))
        self.assertEqual(self.git(self.remote, "rev-parse", "my-fix"), self.git(self.work, "rev-parse", "HEAD~"))
        self.assertEqual(self.git(self.work, "rev-parse", "--abbrev-ref", "@{upstream}"), "origin/review-42")


if __name__ == "__main__":
    unittest.main()
