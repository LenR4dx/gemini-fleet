# Centralized Google Drive Bridge

`fleet_resources.py drive` is an **optional** adapter backed by an external installation of the `google-workspace` extension (`https://github.com/gemini-cli-extensions/workspace`). It lets a coordinator use one centralized Google Drive account as a file exchange hub without embedding credentials, tokens, or personal emails in the repository.

If the plugin is not installed locally, `drive status` reports `"installed": false` cleanly and all other Fleet lanes continue operating normally.

## Setup & activation

### 1. Install and authenticate the external `google-workspace` plugin

Plugin directory resolution order: `--plugin-dir`, `GOOGLE_WORKSPACE_PLUGIN_DIR`, then `~/.gemini/config/plugins/google-workspace`.

Inside the plugin directory, install dependencies, build, and authenticate using file-based storage (avoids `keytar` / `libsecret` errors in headless/WSL environments):

```bash
npm install
npm run build
GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE=true npm run auth-utils -- login
GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE=true npm run auth-utils -- status
```

Then confirm the bridge detects the plugin and required OAuth scopes (local-only check, never prints tokens):

```bash
python3 fleet_resources.py drive status
```

Expect `"installed": true`, `"authenticated": true`, `"missingScopesCount": 0`, and `"hasDriveWriteScope": true`. If `"accessTokenExpired": true` while `"canAutoRefresh": true`, the first Drive API call refreshes and persists a new access token automatically.

The bridge always injects `GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE=true` automatically when running Node.

### 2. Enable Google Workspace on Consumer Web accounts

On each Consumer Web account (`https://gemini.google.com`) that should read shared Drive files directly, open **Gemini Settings -> Apps / Extensions** and enable **Google Workspace** (which covers Google Drive).

Confirm the feature gates are exposed via Fleet discovery:

```bash
python3 gemini_backend.py capabilities
```

Look for `"drive": true` and `"workspaceExtensions": true` on the Consumer slot.

### 3. Share one dedicated hub folder (least privilege)

Rather than sharing every file individually, create one dedicated folder on the centralized Drive account and share it **once** with each Consumer account using the minimum required role (`reader` for read-only workers; `writer` only when edits are required). Notification emails default to `false`:

```bash
python3 fleet_resources.py drive share <folderId> --email user@example.com --role reader --confirm
```

Files uploaded into that folder inherit the folder's permissions automatically.

### 4. Read directly from Consumer Web via `@Google Drive`

Upload input files into the shared folder, then launch a Consumer Web worker mentioning `@Google Drive` with the exact file name, file ID, and link, explicitly restricting it to that file:

```bash
python3 fleet_resources.py drive upload <folderId> /abs/path/to/input.txt --confirm
python3 gemini_backend.py new-worker <consumerSlot> '@Google Drive Read ONLY this exact shared test file and do NOT search or read any other Drive files.
File name: input.txt
File ID: <fileId>
Link: https://drive.google.com/file/d/<fileId>/view' --name drive-worker --project example
```

Live validation confirmed a non-owner Consumer Web account with shared `reader` access reads the file directly via `@Google Drive` without `--attach` and without triggering an approval card (see `docs/validation.md`).

### Caveats

- **Extension not enabled:** if Google Workspace is not enabled in Gemini Settings on a Consumer account, Gemini may display a connect/confirmation prompt. Legacy panel auto-actions (`panel/src/30_actions.js`) intentionally deny Drive/Workspace connect dialogs rather than silently authorizing them — enable the extension deliberately in Gemini Settings instead.
- **Google-native MIME types:** `fleet_resources.py drive download` rejects Google Docs/Sheets/Slides (`google_workspace_native_mime_not_binary`). Use Google Workspace MCP `{docs,sheets,slides}.getText` or export to a binary format first.
- **Enterprise Web:** keep Enterprise opt-in (`enterpriseAutoDispatch: false`). It shares the Workspace quota pool with Antigravity CLI profiles signed into the same Workspace account, and organization policies may restrict external `@gmail.com` shares.

## Division of responsibilities

- **Google Workspace MCP tools** (read/organize): `drive.search`, `drive.findFolder`, `drive.createFolder`, `drive.downloadFile`, `drive.moveFile`, `drive.renameFile`, `drive.trashFile`, `drive.getComments`, plus `{docs,sheets,slides}.getText` for Google-native documents.
- **`fleet_resources.py drive`** (binary transfers, integrity verification, and sharing permissions):
  - `status` — local-only plugin and OAuth scope check (no network call, never prints tokens).
  - `info <fileId>` — fetch metadata for a file or folder.
  - `download <fileId> <absDestDir>` — stream binary file to an absolute directory with size and MD5/SHA-256 verification.
  - `upload <folderId> <absFile...> [--name <filename>] --confirm` — upload or update files inside a verified active folder with MD5 + stream-readback SHA-256 verification (skips re-upload when MD5 and size match).
  - `permissions <fileId> [--show-emails]` — list permissions (emails masked by default).
  - `share <fileId> --email <addr> --role <reader|commenter|writer> [--notify] --confirm` — grant or update a user permission (`owner` cannot be modified; notification email defaults to `false`).
  - `unshare <fileId> (--email <addr> | --permission-id <id>) --confirm` — remove a non-owner user permission.

## Safety rules

- **Confirm before mutations:** `upload`, `share`, and `unshare` return `confirmation_required` (exit code `2`) without invoking Node unless `--confirm` is passed after explicit user approval.
- **Absolute paths only:** `download` and `upload` reject relative paths fail-closed.
- **Credential protection:** never read, copy, upload, or commit `gemini-cli-workspace-token.json` or `.gemini-cli-workspace-master-key`. The bridge explicitly blocks those filenames on upload and scrubs token patterns from error output.
- **Scope preflight:** before calling `AuthManager`, the helper validates cached scopes and token presence locally so missing scopes fail cleanly instead of clearing credentials or launching a browser.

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
