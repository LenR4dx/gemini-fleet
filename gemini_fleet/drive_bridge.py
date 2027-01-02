"""Optional centralized Google Drive bridge backed by an external google-workspace plugin."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from . import config
from .config import REPO_ROOT, node_bin

HELPER_SCRIPT = REPO_ROOT / "scripts" / "drive_bridge_helper.js"
VALID_SHARE_ROLES = ("reader", "commenter", "writer")
BLOCKED_CREDENTIAL_FILENAMES = frozenset({
    "gemini-cli-workspace-token.json",
    ".gemini-cli-workspace-master-key",
})

_DRIVE_ID_RE = re.compile(r"^[A-Za-z0-9._-]{8,128}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SECRET_SCRUB_RE = re.compile(r"(ya29\.[A-Za-z0-9._-]+|1//[A-Za-z0-9._-]+|Bearer\s+[A-Za-z0-9._-]+)", re.I)


def resolve_plugin_dir(plugin_dir: str | Path | None = None) -> Path:
    """Resolve the external google-workspace plugin directory without hardcoding user paths."""
    if plugin_dir is not None and str(plugin_dir).strip():
        return Path(str(plugin_dir).strip()).expanduser().resolve()
    env_dir = os.environ.get("GOOGLE_WORKSPACE_PLUGIN_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return config.GOOGLE_WORKSPACE_PLUGIN_DIR.expanduser().resolve()


def is_plugin_installed(plugin_dir: Path) -> bool:
    """Return ``True`` when the expected google-workspace plugin files and deps are present."""
    return (
        plugin_dir.is_dir()
        and (plugin_dir / "package.json").is_file()
        and (plugin_dir / "workspace-server" / "src" / "auth" / "AuthManager.ts").is_file()
        and (plugin_dir / "node_modules" / "googleapis").is_dir()
    )


def mask_email(email: str) -> str:
    """Mask an email address for safe status/confirmation output."""
    text = str(email or "").strip()
    if "@" not in text:
        return "***"
    local, domain = text.split("@", 1)
    if not local or not domain:
        return "***"
    return f"{local[0]}***@{domain}"


def _scrub_secrets(text: str) -> str:
    return _SECRET_SCRUB_RE.sub("[REDACTED]", str(text or ""))


def _validate_drive_id(raw: str, label: str = "file_id") -> str:
    val = str(raw or "").strip()
    if not _DRIVE_ID_RE.fullmatch(val):
        raise ValueError(f"invalid_{label}")
    return val


def _validate_email(raw: str) -> str:
    val = str(raw or "").strip()
    if not _EMAIL_RE.fullmatch(val):
        raise ValueError("invalid_email")
    return val


def _validate_abs_path(
    raw: str,
    *,
    must_exist_file: bool = False,
    check_blocked_secret: bool = False,
) -> Path:
    text = str(raw or "").strip()
    if not text:
        raise ValueError("path_required")
    path = Path(text)
    if not path.is_absolute():
        raise ValueError("path_must_be_absolute")
    if check_blocked_secret and path.name in BLOCKED_CREDENTIAL_FILENAMES:
        raise ValueError("blocked_credential_file")
    if must_exist_file and not path.is_file():
        raise ValueError("file_not_found")
    return path


def _invoke_helper(
    payload: dict[str, Any],
    *,
    plugin_dir: Path,
    timeout_s: int = 180,
) -> dict[str, Any]:
    if not is_plugin_installed(plugin_dir):
        return {
            "ok": False,
            "installed": False,
            "pluginDir": str(plugin_dir),
            "error": "google_workspace_plugin_not_installed",
        }
    if not HELPER_SCRIPT.is_file():
        return {"ok": False, "error": "drive_helper_missing"}

    env = {
        **os.environ,
        "GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE": "true",
        "GOOGLE_WORKSPACE_PLUGIN_DIR": str(plugin_dir),
    }
    try:
        proc = subprocess.run(
            [node_bin(), str(HELPER_SCRIPT)],
            cwd=str(plugin_dir),
            env=env,
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except FileNotFoundError:
        return {"ok": False, "error": "node_binary_not_found"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "drive_helper_timeout"}

    stdout = (proc.stdout or "").strip()
    if not stdout:
        return {
            "ok": False,
            "error": "drive_helper_empty_output",
            "rc": proc.returncode,
            "stderrTail": _scrub_secrets((proc.stderr or "")[-600:]),
        }
    try:
        parsed = json.loads(stdout.splitlines()[-1])
    except json.JSONDecodeError:
        return {
            "ok": False,
            "error": "drive_helper_invalid_json",
            "rc": proc.returncode,
            "stderrTail": _scrub_secrets((proc.stderr or "")[-600:]),
        }
    if not isinstance(parsed, dict):
        return {"ok": False, "error": "drive_helper_invalid_payload"}
    if not parsed.get("ok") and proc.stderr:
        parsed.setdefault("stderrTail", _scrub_secrets(proc.stderr[-600:]))
    return parsed


def drive_status(*, plugin_dir: str | Path | None = None) -> dict[str, Any]:
    """Check plugin availability and local OAuth credential status without network mutations."""
    pdir = resolve_plugin_dir(plugin_dir)
    if not is_plugin_installed(pdir):
        return {
            "ok": False,
            "installed": False,
            "pluginDir": str(pdir),
            "error": "google_workspace_plugin_not_installed",
        }
    return _invoke_helper({"action": "status"}, plugin_dir=pdir, timeout_s=60)


def drive_info(file_id: str, *, plugin_dir: str | Path | None = None) -> dict[str, Any]:
    """Fetch metadata for one Drive file or folder ID."""
    fid = _validate_drive_id(file_id, "file_id")
    return _invoke_helper({"action": "info", "fileId": fid}, plugin_dir=resolve_plugin_dir(plugin_dir))


def drive_download(
    file_id: str,
    dest_dir: str | Path,
    *,
    plugin_dir: str | Path | None = None,
    timeout_s: int = 300,
) -> dict[str, Any]:
    """Download a binary Drive file to an absolute destination directory with hash verification."""
    fid = _validate_drive_id(file_id, "file_id")
    dest = _validate_abs_path(str(dest_dir))
    return _invoke_helper(
        {"action": "download", "fileId": fid, "destDir": str(dest)},
        plugin_dir=resolve_plugin_dir(plugin_dir),
        timeout_s=timeout_s,
    )


def drive_upload(
    folder_id: str,
    files: list[str | Path],
    *,
    confirm: bool = False,
    custom_name: str | None = None,
    plugin_dir: str | Path | None = None,
    timeout_s: int = 600,
) -> dict[str, Any]:
    """Upload one or more absolute local files to a Drive folder with SHA-256 readback verification."""
    fid = _validate_drive_id(folder_id, "folder_id")
    if not files:
        raise ValueError("no_files_provided")
    if custom_name and len(files) != 1:
        raise ValueError("custom_name_single_file_only")
    validated_paths = [
        str(_validate_abs_path(str(fp), must_exist_file=True, check_blocked_secret=True))
        for fp in files
    ]
    if not confirm:
        return {
            "ok": False,
            "error": "confirmation_required",
            "action": "upload",
            "folderId": fid,
            "files": validated_paths,
            "customName": custom_name,
            "hint": "Re-run with --confirm after user approval.",
        }
    return _invoke_helper(
        {
            "action": "upload",
            "folderId": fid,
            "files": validated_paths,
            "customName": custom_name,
        },
        plugin_dir=resolve_plugin_dir(plugin_dir),
        timeout_s=timeout_s,
    )


def drive_permissions(
    file_id: str,
    *,
    show_emails: bool = False,
    plugin_dir: str | Path | None = None,
) -> dict[str, Any]:
    """List permissions on a Drive file or folder (emails masked by default)."""
    fid = _validate_drive_id(file_id, "file_id")
    return _invoke_helper(
        {"action": "permissions", "fileId": fid, "includeEmails": bool(show_emails)},
        plugin_dir=resolve_plugin_dir(plugin_dir),
    )


def drive_share(
    file_id: str,
    email: str,
    role: str,
    *,
    confirm: bool = False,
    notify: bool = False,
    plugin_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Grant or update a user permission (reader/commenter/writer) on a Drive file or folder."""
    fid = _validate_drive_id(file_id, "file_id")
    addr = _validate_email(email)
    role_clean = str(role or "").strip().lower()
    if role_clean not in VALID_SHARE_ROLES:
        raise ValueError("invalid_role")
    if not confirm:
        return {
            "ok": False,
            "error": "confirmation_required",
            "action": "share",
            "fileId": fid,
            "emailMasked": mask_email(addr),
            "role": role_clean,
            "notify": bool(notify),
            "hint": "Re-run with --confirm after user approval.",
        }
    return _invoke_helper(
        {
            "action": "share",
            "fileId": fid,
            "email": addr,
            "role": role_clean,
            "notify": bool(notify),
        },
        plugin_dir=resolve_plugin_dir(plugin_dir),
    )


def drive_unshare(
    file_id: str,
    *,
    email: str | None = None,
    permission_id: str | None = None,
    confirm: bool = False,
    plugin_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Remove a non-owner user permission from a Drive file or folder."""
    fid = _validate_drive_id(file_id, "file_id")
    has_email = bool(email and str(email).strip())
    has_pid = bool(permission_id and str(permission_id).strip())
    if has_email == has_pid:
        raise ValueError("specify_email_or_permission_id")
    addr = _validate_email(str(email)) if has_email else None
    pid = str(permission_id).strip() if has_pid else None
    if not confirm:
        preview: dict[str, Any] = {
            "ok": False,
            "error": "confirmation_required",
            "action": "unshare",
            "fileId": fid,
            "hint": "Re-run with --confirm after user approval.",
        }
        if addr:
            preview["emailMasked"] = mask_email(addr)
        if pid:
            preview["permissionId"] = pid
        return preview
    return _invoke_helper(
        {
            "action": "unshare",
            "fileId": fid,
            "email": addr,
            "permissionId": pid,
        },
        plugin_dir=resolve_plugin_dir(plugin_dir),
    )


def cmd_drive(args: argparse.Namespace) -> int:
    """CLI handler for ``fleet_resources.py drive <action>``."""
    action = args.drive_action
    pdir = getattr(args, "plugin_dir", None)
    try:
        if action == "status":
            res = drive_status(plugin_dir=pdir)
        elif action == "info":
            res = drive_info(args.file_id, plugin_dir=pdir)
        elif action == "download":
            res = drive_download(args.file_id, args.dest_dir, plugin_dir=pdir)
        elif action == "upload":
            res = drive_upload(
                args.folder_id,
                list(args.files),
                confirm=bool(args.confirm),
                custom_name=args.name,
                plugin_dir=pdir,
            )
        elif action == "permissions":
            res = drive_permissions(
                args.file_id,
                show_emails=bool(args.show_emails),
                plugin_dir=pdir,
            )
        elif action == "share":
            res = drive_share(
                args.file_id,
                args.email,
                args.role,
                confirm=bool(args.confirm),
                notify=bool(args.notify),
                plugin_dir=pdir,
            )
        elif action == "unshare":
            res = drive_unshare(
                args.file_id,
                email=args.email,
                permission_id=args.permission_id,
                confirm=bool(args.confirm),
                plugin_dir=pdir,
            )
        else:
            res = {"ok": False, "error": "unknown_action"}
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 2

    print(json.dumps(res, indent=2))
    if res.get("ok"):
        return 0
    if res.get("error") == "confirmation_required":
        return 2
    return 1
