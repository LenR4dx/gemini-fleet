"""Unit tests for the optional centralized Google Drive bridge."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gemini_fleet import config, drive_bridge
from gemini_fleet.resources import cli as resources_cli

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_fake_plugin(root: Path) -> Path:
    (root / "workspace-server" / "src" / "auth").mkdir(parents=True, exist_ok=True)
    (root / "node_modules" / "googleapis").mkdir(parents=True, exist_ok=True)
    (root / "package.json").write_text("{}", encoding="utf-8")
    (root / "workspace-server" / "src" / "auth" / "AuthManager.ts").write_text("", encoding="utf-8")
    return root


class DriveBridgeTests(unittest.TestCase):
    def test_helper_js_syntax(self) -> None:
        r = subprocess.run(
            ["node", "--check", str(REPO_ROOT / "scripts" / "drive_bridge_helper.js")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, msg=r.stderr)

    def test_resolve_plugin_dir_precedence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            arg_dir = Path(tmp) / "arg"
            env_dir = Path(tmp) / "env"
            def_dir = Path(tmp) / "default"
            with mock.patch.object(config, "GOOGLE_WORKSPACE_PLUGIN_DIR", def_dir), \
                 mock.patch.dict(os.environ, {"GOOGLE_WORKSPACE_PLUGIN_DIR": str(env_dir)}, clear=False):
                self.assertEqual(drive_bridge.resolve_plugin_dir(arg_dir), arg_dir.resolve())
                self.assertEqual(drive_bridge.resolve_plugin_dir(None), env_dir.resolve())
            with mock.patch.object(config, "GOOGLE_WORKSPACE_PLUGIN_DIR", def_dir), \
                 mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("GOOGLE_WORKSPACE_PLUGIN_DIR", None)
                self.assertEqual(drive_bridge.resolve_plugin_dir(None), def_dir.resolve())

    def test_status_missing_plugin_returns_uninstalled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            res = drive_bridge.drive_status(plugin_dir=missing)
            self.assertFalse(res["ok"])
            self.assertFalse(res["installed"])
            self.assertEqual(res["error"], "google_workspace_plugin_not_installed")

    def test_download_validation_and_env_propagation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plugin = _make_fake_plugin(Path(tmp) / "plugin")
            dest = Path(tmp) / "out"
            with self.assertRaisesRegex(ValueError, "invalid_file_id"):
                drive_bridge.drive_download("bad", str(dest), plugin_dir=plugin)
            with self.assertRaisesRegex(ValueError, "path_must_be_absolute"):
                drive_bridge.drive_download("abc12345_file", "relative/dir", plugin_dir=plugin)

            fake_proc = subprocess.CompletedProcess(
                args=[],
                returncode=0,
                stdout=json.dumps({"ok": True, "fileId": "abc12345_file", "destPath": str(dest / "a.txt")}),
                stderr="",
            )
            with mock.patch.object(subprocess, "run", return_value=fake_proc) as run_mock:
                res = drive_bridge.drive_download("abc12345_file", str(dest), plugin_dir=plugin)
            self.assertTrue(res["ok"])
            kwargs = run_mock.call_args.kwargs
            self.assertEqual(kwargs["cwd"], str(plugin.resolve()))
            self.assertEqual(kwargs["env"]["GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE"], "true")
            self.assertEqual(kwargs["env"]["GOOGLE_WORKSPACE_PLUGIN_DIR"], str(plugin.resolve()))
            sent = json.loads(kwargs["input"])
            self.assertEqual(sent, {"action": "download", "fileId": "abc12345_file", "destDir": str(dest)})

    def test_upload_validation_confirm_gate_and_blocked_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plugin = _make_fake_plugin(Path(tmp) / "plugin")
            good = Path(tmp) / "artifact.txt"
            good.write_text("hello", encoding="utf-8")
            other = Path(tmp) / "other.txt"
            other.write_text("world", encoding="utf-8")
            tok = Path(tmp) / "gemini-cli-workspace-token.json"
            tok.write_text("{}", encoding="utf-8")
            key = Path(tmp) / ".gemini-cli-workspace-master-key"
            key.write_text("x", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "invalid_folder_id"):
                drive_bridge.drive_upload("short", [good], confirm=True, plugin_dir=plugin)
            with self.assertRaisesRegex(ValueError, "no_files_provided"):
                drive_bridge.drive_upload("folder_12345", [], confirm=True, plugin_dir=plugin)
            with self.assertRaisesRegex(ValueError, "custom_name_single_file_only"):
                drive_bridge.drive_upload("folder_12345", [good, other], custom_name="x.txt", plugin_dir=plugin)
            with self.assertRaisesRegex(ValueError, "path_must_be_absolute"):
                drive_bridge.drive_upload("folder_12345", ["relative.txt"], plugin_dir=plugin)
            with self.assertRaisesRegex(ValueError, "file_not_found"):
                drive_bridge.drive_upload("folder_12345", [Path(tmp) / "missing.txt"], plugin_dir=plugin)
            with self.assertRaisesRegex(ValueError, "blocked_credential_file"):
                drive_bridge.drive_upload("folder_12345", [tok], confirm=True, plugin_dir=plugin)
            with self.assertRaisesRegex(ValueError, "blocked_credential_file"):
                drive_bridge.drive_upload("folder_12345", [key], confirm=True, plugin_dir=plugin)

            with mock.patch.object(subprocess, "run") as run_mock:
                preview = drive_bridge.drive_upload("folder_12345", [good], confirm=False, plugin_dir=plugin)
            run_mock.assert_not_called()
            self.assertFalse(preview["ok"])
            self.assertEqual(preview["error"], "confirmation_required")
            self.assertEqual(preview["action"], "upload")

            fake_proc = subprocess.CompletedProcess(
                args=[], returncode=0, stdout=json.dumps({"ok": True, "folderId": "folder_12345", "results": []}), stderr=""
            )
            with mock.patch.object(subprocess, "run", return_value=fake_proc) as run_mock:
                res = drive_bridge.drive_upload(
                    "folder_12345", [good], confirm=True, custom_name="renamed.txt", plugin_dir=plugin
                )
            self.assertTrue(res["ok"])
            sent = json.loads(run_mock.call_args.kwargs["input"])
            self.assertEqual(
                sent,
                {
                    "action": "upload",
                    "folderId": "folder_12345",
                    "files": [str(good)],
                    "customName": "renamed.txt",
                },
            )

    def test_share_validation_and_confirm_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plugin = _make_fake_plugin(Path(tmp) / "plugin")
            with self.assertRaisesRegex(ValueError, "invalid_role"):
                drive_bridge.drive_share("file_123456", "alice@example.com", "owner", plugin_dir=plugin)
            with self.assertRaisesRegex(ValueError, "invalid_email"):
                drive_bridge.drive_share("file_123456", "not-an-email", "reader", plugin_dir=plugin)

            with mock.patch.object(subprocess, "run") as run_mock:
                preview = drive_bridge.drive_share("file_123456", "alice@example.com", "reader", plugin_dir=plugin)
            run_mock.assert_not_called()
            self.assertEqual(preview["error"], "confirmation_required")
            self.assertEqual(preview["emailMasked"], "a***@example.com")
            self.assertNotIn("alice@example.com", json.dumps(preview))
            self.assertFalse(preview["notify"])

            fake_proc = subprocess.CompletedProcess(
                args=[], returncode=0, stdout=json.dumps({"ok": True, "action": "created"}), stderr=""
            )
            with mock.patch.object(subprocess, "run", return_value=fake_proc) as run_mock:
                res = drive_bridge.drive_share(
                    "file_123456", "alice@example.com", "writer", confirm=True, notify=True, plugin_dir=plugin
                )
            self.assertTrue(res["ok"])
            sent = json.loads(run_mock.call_args.kwargs["input"])
            self.assertEqual(
                sent,
                {
                    "action": "share",
                    "fileId": "file_123456",
                    "email": "alice@example.com",
                    "role": "writer",
                    "notify": True,
                },
            )

    def test_unshare_xor_and_confirm_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plugin = _make_fake_plugin(Path(tmp) / "plugin")
            with self.assertRaisesRegex(ValueError, "specify_email_or_permission_id"):
                drive_bridge.drive_unshare("file_123456", plugin_dir=plugin)
            with self.assertRaisesRegex(ValueError, "specify_email_or_permission_id"):
                drive_bridge.drive_unshare(
                    "file_123456", email="alice@example.com", permission_id="perm123", plugin_dir=plugin
                )

            with mock.patch.object(subprocess, "run") as run_mock:
                preview = drive_bridge.drive_unshare("file_123456", email="alice@example.com", plugin_dir=plugin)
            run_mock.assert_not_called()
            self.assertEqual(preview["error"], "confirmation_required")
            self.assertEqual(preview["emailMasked"], "a***@example.com")

            fake_proc = subprocess.CompletedProcess(
                args=[], returncode=0, stdout=json.dumps({"ok": True, "action": "removed"}), stderr=""
            )
            with mock.patch.object(subprocess, "run", return_value=fake_proc) as run_mock:
                res = drive_bridge.drive_unshare("file_123456", permission_id="perm123", confirm=True, plugin_dir=plugin)
            self.assertTrue(res["ok"])
            sent = json.loads(run_mock.call_args.kwargs["input"])
            self.assertEqual(
                sent,
                {"action": "unshare", "fileId": "file_123456", "email": None, "permissionId": "perm123"},
            )

    def test_stderr_secret_scrubbing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plugin = _make_fake_plugin(Path(tmp) / "plugin")
            fake_proc = subprocess.CompletedProcess(
                args=[],
                returncode=1,
                stdout="",
                stderr="error ya29.secret_access_token_value 1//refresh_tok_val Bearer abcDEF.123",
            )
            with mock.patch.object(subprocess, "run", return_value=fake_proc):
                res = drive_bridge.drive_info("file_123456", plugin_dir=plugin)
            self.assertFalse(res["ok"])
            tail = res.get("stderrTail", "")
            self.assertNotIn("ya29.secret_access_token_value", tail)
            self.assertNotIn("1//refresh_tok_val", tail)
            self.assertNotIn("abcDEF.123", tail)

    def test_cli_subcommands_parse_and_route(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plugin = _make_fake_plugin(Path(tmp) / "plugin")
            good = Path(tmp) / "a.txt"
            good.write_text("data", encoding="utf-8")

            cases = [
                (["drive", "status", "--plugin-dir", str(plugin)], {"ok": True, "installed": True}, 0),
                (["drive", "info", "file_123456", "--plugin-dir", str(plugin)], {"ok": True}, 0),
                (["drive", "download", "file_123456", tmp, "--plugin-dir", str(plugin)], {"ok": True}, 0),
                (["drive", "permissions", "file_123456", "--show-emails", "--plugin-dir", str(plugin)], {"ok": True}, 0),
            ]
            for argv, payload, expected_rc in cases:
                fake_proc = subprocess.CompletedProcess(
                    args=[], returncode=0, stdout=json.dumps(payload), stderr=""
                )
                buf = io.StringIO()
                with mock.patch.object(subprocess, "run", return_value=fake_proc), \
                     contextlib.redirect_stdout(buf):
                    rc = resources_cli.main(argv)
                self.assertEqual(rc, expected_rc, msg=argv)
                self.assertTrue(json.loads(buf.getvalue())["ok"])

            # Unconfirmed mutations return exit code 2 without invoking Node.
            for argv in (
                ["drive", "upload", "folder_12345", str(good), "--plugin-dir", str(plugin)],
                ["drive", "share", "file_123456", "--email", "bob@example.com", "--role", "reader", "--plugin-dir", str(plugin)],
                ["drive", "unshare", "file_123456", "--email", "bob@example.com", "--plugin-dir", str(plugin)],
            ):
                buf = io.StringIO()
                with mock.patch.object(subprocess, "run") as run_mock, \
                     contextlib.redirect_stdout(buf):
                    rc = resources_cli.main(argv)
                run_mock.assert_not_called()
                self.assertEqual(rc, 2, msg=argv)
                self.assertEqual(json.loads(buf.getvalue())["error"], "confirmation_required")


if __name__ == "__main__":
    unittest.main()
