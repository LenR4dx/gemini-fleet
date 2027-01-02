# Centralized Google Drive Bridge

`fleet_resources.py drive` is an **optional** adapter backed by an external installation of the `google-workspace` extension (`https://github.com/gemini-cli-extensions/workspace`). It lets a coordinator use one centralized Google Drive account as a file exchange hub without embedding credentials, tokens, or personal emails in the repository.

If the plugin is not installed locally, `drive status` reports `"installed": false` cleanly and all other Fleet lanes continue operating normally.

## Division of responsibilities

- **Google Workspace MCP tools** (read/organize): `drive.search`, `drive.findFolder`, `drive.createFolder`, `drive.downloadFile`, `drive.moveFile`, `drive.renameFile`, `drive.trashFile`, `drive.getComments`, plus `{docs,sheets,slides}.getText` for Google-native documents.
- **`fleet_resources.py drive`** (binary transfers, integrity verification, and sharing permissions):
  - `status` — local-only plugin and OAuth scope check (no network call, never prints tokens).
  - `info <fileId>` — fetch metadata for a file or folder.
  - `download <fileId> <absDestDir>` — stream binary file to an absolute directory with size and MD5/SHA-256 verification (Google-native Docs/Sheets/Slides return `google_workspace_native_mime_not_binary`).
  - `upload <folderId> <absFile...> [--name <filename>] --confirm` — upload or update files inside a verified active folder with MD5 + stream-readback SHA-256 verification (skips re-upload when MD5 and size match).
  - `permissions <fileId> [--show-emails]` — list permissions (emails masked by default).
  - `share <fileId> --email <addr> --role <reader|commenter|writer> [--notify] --confirm` — grant or update a user permission (`owner` cannot be modified; notification email defaults to `false`).
  - `unshare <fileId> (--email <addr> | --permission-id <id>) --confirm` — remove a non-owner user permission.

## Configuration & auth

- Plugin directory resolution order: `--plugin-dir`, `GOOGLE_WORKSPACE_PLUGIN_DIR`, then `~/.gemini/config/plugins/google-workspace`.
- The bridge automatically runs Node with `GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE=true` to avoid `keytar` / `libsecret` errors in headless/WSL environments.
- To check or refresh authentication directly inside your plugin directory:

```bash
GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE=true npm run auth-utils -- status
GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE=true npm run auth-utils -- login
```

## Safety rules

- **Confirm before mutations**: `upload`, `share`, and `unshare` return `confirmation_required` (exit code `2`) without invoking Node unless `--confirm` is passed after explicit user approval.
- **Absolute paths only**: `download` and `upload` reject relative paths fail-closed.
- **Credential protection**: never read, copy, upload, or commit `gemini-cli-workspace-token.json` or `.gemini-cli-workspace-master-key`. The bridge explicitly blocks those filenames on upload and scrubs token patterns from error output.
- **Scope preflight**: before calling `AuthManager`, the helper validates cached scopes and token presence locally so missing scopes fail cleanly instead of clearing credentials or launching a browser.
- **Shared folder pattern**: instead of sharing every file individually, consider sharing one dedicated Drive folder once (`--role reader` for read-only Fleet accounts, or `writer` only when editing is required). Files uploaded into that folder inherit the folder's permissions automatically. Note that reading Drive files directly inside Gemini Web chats via native connectors remains separate and should be validated per account surface.

## Examples

```bash
python3 fleet_resources.py drive status
python3 fleet_resources.py drive info <fileId>
python3 fleet_resources.py drive download <fileId> /abs/path/to/staging
python3 fleet_resources.py drive upload <folderId> /abs/path/to/artifact.txt --confirm
python3 fleet_resources.py drive permissions <fileId>
python3 fleet_resources.py drive share <folderId> --email user@example.com --role reader --confirm
python3 fleet_resources.py drive unshare <folderId> --email user@example.com --confirm
```
