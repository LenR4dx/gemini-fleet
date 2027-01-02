'use strict';

/**
 * Centralized Google Drive bridge helper backed by the external google-workspace plugin.
 *
 * Reads one JSON request object from stdin and writes exactly one JSON response to stdout.
 * All console.log output from imported modules is redirected to stderr so stdout stays valid JSON.
 */

const realStdoutWrite = process.stdout.write.bind(process.stdout);
console.log = (...args) => {
  console.error(...args);
};

const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');

const DRIVE_ID_RE = /^[A-Za-z0-9._-]{8,128}$/;
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const VALID_ROLES = new Set(['reader', 'commenter', 'writer']);
const DRIVE_WRITE_SCOPE = 'https://www.googleapis.com/auth/drive';
const DRIVE_READ_SCOPE = 'https://www.googleapis.com/auth/drive.readonly';

function emit(obj) {
  realStdoutWrite(`${JSON.stringify(obj)}\n`);
}

function maskEmail(email) {
  const s = String(email || '').trim();
  const at = s.indexOf('@');
  if (at <= 0 || at === s.length - 1) return '***';
  const local = s.slice(0, at);
  const domain = s.slice(at + 1);
  return `${local[0]}***@${domain}`;
}

function scrubMessage(msg) {
  return String(msg || '')
    .replace(/ya29\.[A-Za-z0-9._-]+/g, '[REDACTED_TOKEN]')
    .replace(/1\/\/[A-Za-z0-9._-]+/g, '[REDACTED_REFRESH]')
    .replace(/Bearer\s+[A-Za-z0-9._-]+/gi, 'Bearer [REDACTED]');
}

function sanitizeFilename(rawName, fileId) {
  const base = path.basename(String(rawName || ''));
  const cleaned = base.replace(/[\x00-\x1f\x7f/\\]/g, '_').trim();
  if (!cleaned || cleaned === '.' || cleaned === '..') {
    return `${fileId}.bin`;
  }
  return cleaned;
}

function inferMimeType(fileName) {
  const lower = String(fileName || '').toLowerCase();
  if (lower.endsWith('.json')) return 'application/json';
  if (lower.endsWith('.txt') || lower.endsWith('.md')) return 'text/plain';
  if (lower.endsWith('.csv')) return 'text/csv';
  if (lower.endsWith('.pdf')) return 'application/pdf';
  if (lower.endsWith('.zip')) return 'application/zip';
  if (lower.endsWith('.gz')) return 'application/gzip';
  if (lower.endsWith('.tar')) return 'application/x-tar';
  if (lower.endsWith('.patch') || lower.endsWith('.diff')) return 'text/x-patch';
  if (lower.endsWith('.bundle')) return 'application/x-git-bundle';
  if (lower.endsWith('.png')) return 'image/png';
  if (lower.endsWith('.jpg') || lower.endsWith('.jpeg')) return 'image/jpeg';
  return 'application/octet-stream';
}

function escapeDriveQueryValue(val) {
  return String(val || '').replace(/\\/g, '\\\\').replace(/'/g, "\\'");
}

function hashFile(filePath, algo) {
  return new Promise((resolve, reject) => {
    const hash = crypto.createHash(algo);
    const stream = fs.createReadStream(filePath);
    stream.on('data', (chunk) => hash.update(chunk));
    stream.on('end', () => resolve(hash.digest('hex')));
    stream.on('error', reject);
  });
}

function readStdinJson() {
  return new Promise((resolve, reject) => {
    const chunks = [];
    process.stdin.on('data', (chunk) => chunks.push(chunk));
    process.stdin.on('end', () => {
      try {
        const raw = Buffer.concat(chunks).toString('utf8').trim();
        resolve(raw ? JSON.parse(raw) : {});
      } catch (err) {
        reject(new Error(`invalid_stdin_json: ${err.message}`));
      }
    });
    process.stdin.on('error', reject);
  });
}

function loadPlugin(pluginDir) {
  const resolved = path.resolve(pluginDir || '');
  const pkgPath = path.join(resolved, 'package.json');
  if (!resolved || !fs.existsSync(pkgPath)) {
    return { ok: false, error: 'google_workspace_plugin_not_installed', pluginDir: resolved };
  }
  const pluginRequire = createRequire(pkgPath);
  let tsMajor = 0;
  try {
    const tsPkg = pluginRequire('typescript/package.json');
    tsMajor = parseInt(String(tsPkg.version || '0').split('.')[0], 10) || 0;
  } catch {
    tsMajor = 0;
  }
  const compilerOptions = {
    module: 'commonjs',
    target: 'es2020',
    esModuleInterop: true,
    resolveJsonModule: true,
  };
  if (tsMajor >= 6) {
    compilerOptions.ignoreDeprecations = '6.0';
  }
  pluginRequire('ts-node').register({
    transpileOnly: true,
    skipProject: true,
    compilerOptions,
  });

  const { SCOPES } = pluginRequire(path.join(resolved, 'workspace-server/src/auth/scopes'));
  const { AuthManager } = pluginRequire(path.join(resolved, 'workspace-server/src/auth/AuthManager'));
  const { OAuthCredentialStorage } = pluginRequire(
    path.join(resolved, 'workspace-server/src/auth/token-storage/oauth-credential-storage'),
  );
  const { google } = pluginRequire('googleapis');
  return {
    ok: true,
    pluginDir: resolved,
    SCOPES,
    AuthManager,
    OAuthCredentialStorage,
    google,
  };
}

async function preflightCredentials(plugin, requireWriteScope) {
  const creds = await plugin.OAuthCredentialStorage.loadCredentials();
  const scopeCount = Array.isArray(plugin.SCOPES) ? plugin.SCOPES.length : 0;
  if (!creds) {
    return {
      ok: false,
      error: 'not_authenticated',
      hint: 'Run GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE=true npm run auth-utils -- login inside your google-workspace plugin directory.',
      status: {
        installed: true,
        pluginDir: plugin.pluginDir,
        authenticated: false,
        hasAccessToken: false,
        hasRefreshToken: false,
        accessTokenExpired: true,
        canAutoRefresh: false,
        expiryIso: null,
        minutesLeft: null,
        scopeCount,
        savedScopeCount: 0,
        missingScopesCount: scopeCount,
        hasDriveReadScope: false,
        hasDriveWriteScope: false,
      },
    };
  }

  const now = Date.now();
  const hasAccessToken = Boolean(creds.access_token);
  const hasRefreshToken = Boolean(creds.refresh_token);
  const expiryMs = typeof creds.expiry_date === 'number' ? creds.expiry_date : null;
  const accessTokenExpired = expiryMs !== null ? expiryMs < now : false;
  const minutesLeft = expiryMs !== null && !accessTokenExpired ? Math.floor((expiryMs - now) / 60000) : null;
  const savedScopes = new Set(String(creds.scope || '').split(/\s+/).filter(Boolean));
  const missingScopes = (plugin.SCOPES || []).filter((s) => !savedScopes.has(s));
  const hasDriveWriteScope = savedScopes.has(DRIVE_WRITE_SCOPE);
  const hasDriveReadScope = hasDriveWriteScope || savedScopes.has(DRIVE_READ_SCOPE);
  const canAutoRefresh = hasRefreshToken;
  const hasValidToken = hasRefreshToken || (hasAccessToken && !accessTokenExpired);
  const authenticated = missingScopes.length === 0 && hasValidToken;

  const status = {
    installed: true,
    pluginDir: plugin.pluginDir,
    authenticated,
    hasAccessToken,
    hasRefreshToken,
    accessTokenExpired,
    canAutoRefresh,
    expiryIso: expiryMs !== null ? new Date(expiryMs).toISOString() : null,
    minutesLeft,
    scopeCount,
    savedScopeCount: savedScopes.size,
    missingScopesCount: missingScopes.length,
    hasDriveReadScope,
    hasDriveWriteScope,
  };

  if (!hasValidToken) {
    return {
      ok: false,
      error: 'not_authenticated',
      hint: 'Run GEMINI_CLI_WORKSPACE_FORCE_FILE_STORAGE=true npm run auth-utils -- login inside your google-workspace plugin directory.',
      status,
    };
  }
  if (missingScopes.length > 0) {
    return {
      ok: false,
      error: 'missing_oauth_scopes',
      missingScopesCount: missingScopes.length,
      hint: 'Re-authenticate inside the google-workspace plugin directory to grant all required scopes.',
      status,
    };
  }
  if (requireWriteScope && !hasDriveWriteScope) {
    return {
      ok: false,
      error: 'missing_drive_write_scope',
      status,
    };
  }
  return { ok: true, status };
}

async function getDriveClient(plugin, requireWriteScope) {
  const pre = await preflightCredentials(plugin, requireWriteScope);
  if (!pre.ok) {
    return pre;
  }
  const authManager = new plugin.AuthManager(plugin.SCOPES);
  const auth = await authManager.getAuthenticatedClient();
  const drive = plugin.google.drive({ version: 'v3', auth });
  return { ok: true, drive, status: pre.status };
}

function validateDriveId(raw, label) {
  const id = String(raw || '').trim();
  if (!DRIVE_ID_RE.test(id)) {
    throw new Error(`invalid_${label}`);
  }
  return id;
}

async function handleStatus(plugin) {
  const pre = await preflightCredentials(plugin, false);
  return { ok: true, ...pre.status };
}

async function handleInfo(plugin, req) {
  const fileId = validateDriveId(req.fileId, 'file_id');
  const clientRes = await getDriveClient(plugin, false);
  if (!clientRes.ok) return clientRes;
  const meta = await clientRes.drive.files.get({
    fileId,
    fields: 'id, name, mimeType, size, md5Checksum, webViewLink, parents, trashed, modifiedTime',
    supportsAllDrives: true,
  });
  return { ok: true, file: meta.data };
}

async function handleDownload(plugin, req) {
  const fileId = validateDriveId(req.fileId, 'file_id');
  const destDir = String(req.destDir || '');
  if (!destDir || !path.isAbsolute(destDir)) {
    return { ok: false, error: 'dest_dir_must_be_absolute' };
  }
  const clientRes = await getDriveClient(plugin, false);
  if (!clientRes.ok) return clientRes;
  const { drive } = clientRes;

  const meta = await drive.files.get({
    fileId,
    fields: 'id, name, mimeType, size, md5Checksum, trashed',
    supportsAllDrives: true,
  });
  const mimeType = String(meta.data.mimeType || '');
  if (mimeType.startsWith('application/vnd.google-apps.')) {
    return {
      ok: false,
      error: 'google_workspace_native_mime_not_binary',
      mimeType,
      hint: 'Use Google Workspace MCP {docs,sheets,slides}.getText for Google-native documents.',
    };
  }

  const resolvedDestDir = path.resolve(destDir);
  fs.mkdirSync(resolvedDestDir, { recursive: true });
  const safeName = sanitizeFilename(meta.data.name, fileId);
  const finalPath = path.resolve(resolvedDestDir, safeName);
  if (!finalPath.startsWith(resolvedDestDir + path.sep)) {
    return { ok: false, error: 'invalid_destination_path' };
  }

  const tmpPath = path.join(
    resolvedDestDir,
    `.${safeName}.${process.pid}.${Date.now()}.part`,
  );
  const sha256Hash = crypto.createHash('sha256');
  const md5Hash = crypto.createHash('md5');
  let bytes = 0;

  try {
    const streamRes = await drive.files.get(
      { fileId, alt: 'media', supportsAllDrives: true },
      { responseType: 'stream' },
    );
    await new Promise((resolve, reject) => {
      const out = fs.createWriteStream(tmpPath, { mode: 0o600 });
      streamRes.data.on('data', (chunk) => {
        bytes += chunk.length;
        sha256Hash.update(chunk);
        md5Hash.update(chunk);
      });
      streamRes.data.on('error', reject);
      out.on('error', reject);
      out.on('finish', resolve);
      streamRes.data.pipe(out);
    });

    const sha256 = sha256Hash.digest('hex');
    const md5 = md5Hash.digest('hex');
    const expectedSize = meta.data.size != null ? parseInt(String(meta.data.size), 10) : null;
    const expectedMd5 = meta.data.md5Checksum ? String(meta.data.md5Checksum).toLowerCase() : null;
    const sizeMatch = expectedSize === null || Number.isNaN(expectedSize) ? true : bytes === expectedSize;
    const md5Match = expectedMd5 === null ? true : md5.toLowerCase() === expectedMd5;

    if (!sizeMatch || !md5Match) {
      fs.rmSync(tmpPath, { force: true });
      return {
        ok: false,
        error: 'download_verification_mismatch',
        fileId,
        bytes,
        expectedSize,
        sizeMatch,
        md5Match,
      };
    }

    fs.renameSync(tmpPath, finalPath);
    return {
      ok: true,
      fileId,
      name: safeName,
      destPath: finalPath,
      bytes,
      sha256,
      md5,
      md5Match,
      sizeMatch,
      mimeType,
    };
  } catch (err) {
    fs.rmSync(tmpPath, { force: true });
    throw err;
  }
}

async function handleUpload(plugin, req) {
  const folderId = validateDriveId(req.folderId, 'folder_id');
  const files = Array.isArray(req.files) ? req.files : [];
  if (files.length === 0) {
    return { ok: false, error: 'no_files_provided' };
  }
  const customName = req.customName ? String(req.customName).trim() : null;
  if (customName && files.length !== 1) {
    return { ok: false, error: 'custom_name_single_file_only' };
  }

  for (const fp of files) {
    if (typeof fp !== 'string' || !path.isAbsolute(fp)) {
      return { ok: false, error: 'file_path_must_be_absolute' };
    }
    let st;
    try {
      st = fs.statSync(fp);
    } catch {
      return { ok: false, error: 'file_not_found' };
    }
    if (!st.isFile()) {
      return { ok: false, error: 'not_a_regular_file' };
    }
  }

  const clientRes = await getDriveClient(plugin, true);
  if (!clientRes.ok) return clientRes;
  const { drive } = clientRes;

  const folderMeta = await drive.files.get({
    fileId: folderId,
    fields: 'id, mimeType, trashed',
    supportsAllDrives: true,
  });
  if (folderMeta.data.trashed || folderMeta.data.mimeType !== 'application/vnd.google-apps.folder') {
    return { ok: false, error: 'destination_not_an_active_folder', folderId };
  }

  const results = [];
  let allOk = true;

  for (const localPath of files) {
    const fileName = customName ? sanitizeFilename(customName, 'upload') : path.basename(localPath);
    const stat = fs.statSync(localPath);
    const localSha256 = await hashFile(localPath, 'sha256');
    const localMd5 = await hashFile(localPath, 'md5');
    const mimeType = inferMimeType(fileName);

    const escaped = escapeDriveQueryValue(fileName);
    const existing = await drive.files.list({
      q: `'${folderId}' in parents and name = '${escaped}' and trashed = false`,
      fields: 'files(id, name, size, md5Checksum)',
      supportsAllDrives: true,
      includeItemsFromAllDrives: true,
    });

    let fileId;
    let action;
    if (existing.data.files && existing.data.files.length > 0) {
      const existingFile = existing.data.files[0];
      fileId = existingFile.id;
      const existingMd5 = existingFile.md5Checksum ? String(existingFile.md5Checksum).toLowerCase() : null;
      const existingSize = existingFile.size != null ? parseInt(String(existingFile.size), 10) : -1;
      if (existingMd5 && existingMd5 === localMd5.toLowerCase() && existingSize === stat.size) {
        action = 'skipped_identical';
      } else {
        await drive.files.update({
          fileId,
          media: { mimeType, body: fs.createReadStream(localPath) },
          supportsAllDrives: true,
        });
        action = 'updated';
      }
    } else {
      const created = await drive.files.create({
        requestBody: { name: fileName, parents: [folderId], mimeType },
        media: { mimeType, body: fs.createReadStream(localPath) },
        fields: 'id, name, size, webViewLink, md5Checksum',
        supportsAllDrives: true,
      });
      fileId = created.data.id;
      action = 'created';
    }

    const meta = await drive.files.get({
      fileId,
      fields: 'id, name, size, md5Checksum, webViewLink',
      supportsAllDrives: true,
    });
    const driveMd5 = meta.data.md5Checksum ? String(meta.data.md5Checksum).toLowerCase() : null;
    const driveSize = meta.data.size != null ? parseInt(String(meta.data.size), 10) : -1;
    const md5Match = !driveMd5 || driveMd5 === localMd5.toLowerCase();
    const sizeMatch = driveSize === stat.size;

    const readbackRes = await drive.files.get(
      { fileId, alt: 'media', supportsAllDrives: true },
      { responseType: 'stream' },
    );
    const readbackSha256 = await new Promise((resolve, reject) => {
      const hash = crypto.createHash('sha256');
      readbackRes.data.on('data', (chunk) => hash.update(chunk));
      readbackRes.data.on('end', () => resolve(hash.digest('hex')));
      readbackRes.data.on('error', reject);
    });
    const sha256Match = readbackSha256.toLowerCase() === localSha256.toLowerCase();
    const verified = sha256Match && md5Match && sizeMatch;
    if (!verified) allOk = false;

    results.push({
      fileId,
      name: fileName,
      action,
      bytes: stat.size,
      localSha256,
      readbackSha256,
      sha256Match,
      md5Match,
      sizeMatch,
      verified,
      webViewLink: meta.data.webViewLink || null,
    });
  }

  return allOk
    ? { ok: true, folderId, results }
    : { ok: false, error: 'upload_verification_mismatch', folderId, results };
}

async function handlePermissions(plugin, req) {
  const fileId = validateDriveId(req.fileId, 'file_id');
  const includeEmails = Boolean(req.includeEmails);
  const clientRes = await getDriveClient(plugin, false);
  if (!clientRes.ok) return clientRes;
  const res = await clientRes.drive.permissions.list({
    fileId,
    fields: 'permissions(id, type, role, emailAddress, domain, displayName, deleted)',
    supportsAllDrives: true,
  });
  const permissions = (res.data.permissions || []).map((p) => {
    const item = {
      id: p.id || null,
      type: p.type || null,
      role: p.role || null,
      domain: p.domain || null,
      displayName: p.displayName || null,
      deleted: Boolean(p.deleted),
      emailMasked: p.emailAddress ? maskEmail(p.emailAddress) : null,
    };
    if (includeEmails && p.emailAddress) {
      item.emailAddress = p.emailAddress;
    }
    return item;
  });
  return { ok: true, fileId, count: permissions.length, permissions };
}

async function handleShare(plugin, req) {
  const fileId = validateDriveId(req.fileId, 'file_id');
  const email = String(req.email || '').trim();
  const role = String(req.role || '').trim();
  const notify = Boolean(req.notify);
  if (!EMAIL_RE.test(email)) return { ok: false, error: 'invalid_email' };
  if (!VALID_ROLES.has(role)) return { ok: false, error: 'invalid_role' };

  const clientRes = await getDriveClient(plugin, true);
  if (!clientRes.ok) return clientRes;
  const { drive } = clientRes;

  const listRes = await drive.permissions.list({
    fileId,
    fields: 'permissions(id, type, role, emailAddress)',
    supportsAllDrives: true,
  });
  const existing = (listRes.data.permissions || []).find(
    (p) => p.type === 'user' && String(p.emailAddress || '').toLowerCase() === email.toLowerCase(),
  );

  if (existing) {
    if (existing.role === 'owner') {
      return { ok: false, error: 'cannot_modify_owner_permission', fileId, emailMasked: maskEmail(email) };
    }
    if (existing.role === role) {
      return {
        ok: true,
        action: 'already_shared',
        fileId,
        permissionId: existing.id,
        role,
        emailMasked: maskEmail(email),
      };
    }
    const upd = await drive.permissions.update({
      fileId,
      permissionId: existing.id,
      requestBody: { role },
      supportsAllDrives: true,
      fields: 'id, type, role',
    });
    return {
      ok: true,
      action: 'updated',
      fileId,
      permissionId: upd.data.id || existing.id,
      previousRole: existing.role,
      role: upd.data.role || role,
      emailMasked: maskEmail(email),
    };
  }

  const created = await drive.permissions.create({
    fileId,
    sendNotificationEmail: notify,
    requestBody: { type: 'user', role, emailAddress: email },
    supportsAllDrives: true,
    fields: 'id, type, role',
  });
  return {
    ok: true,
    action: 'created',
    fileId,
    permissionId: created.data.id || null,
    role: created.data.role || role,
    notified: notify,
    emailMasked: maskEmail(email),
  };
}

async function handleUnshare(plugin, req) {
  const fileId = validateDriveId(req.fileId, 'file_id');
  const permissionId = req.permissionId ? String(req.permissionId).trim() : null;
  const email = req.email ? String(req.email).trim() : null;
  if (Boolean(permissionId) === Boolean(email)) {
    return { ok: false, error: 'specify_email_or_permission_id' };
  }
  if (email && !EMAIL_RE.test(email)) {
    return { ok: false, error: 'invalid_email' };
  }

  const clientRes = await getDriveClient(plugin, true);
  if (!clientRes.ok) return clientRes;
  const { drive } = clientRes;

  const listRes = await drive.permissions.list({
    fileId,
    fields: 'permissions(id, type, role, emailAddress)',
    supportsAllDrives: true,
  });
  const target = (listRes.data.permissions || []).find((p) =>
    permissionId
      ? p.id === permissionId
      : p.type === 'user' && String(p.emailAddress || '').toLowerCase() === email.toLowerCase(),
  );
  if (!target) {
    return { ok: false, error: 'permission_not_found', fileId };
  }
  if (target.role === 'owner') {
    return { ok: false, error: 'cannot_remove_owner_permission', fileId, permissionId: target.id };
  }

  await drive.permissions.delete({
    fileId,
    permissionId: target.id,
    supportsAllDrives: true,
  });
  return {
    ok: true,
    action: 'removed',
    fileId,
    permissionId: target.id,
    previousRole: target.role,
  };
}

async function main() {
  const req = await readStdinJson();
  const pluginDir = process.env.GOOGLE_WORKSPACE_PLUGIN_DIR || req.pluginDir || '';
  const plugin = loadPlugin(pluginDir);
  if (!plugin.ok) {
    emit(plugin);
    return;
  }

  let out;
  switch (req.action) {
    case 'status':
      out = await handleStatus(plugin);
      break;
    case 'info':
      out = await handleInfo(plugin, req);
      break;
    case 'download':
      out = await handleDownload(plugin, req);
      break;
    case 'upload':
      out = await handleUpload(plugin, req);
      break;
    case 'permissions':
      out = await handlePermissions(plugin, req);
      break;
    case 'share':
      out = await handleShare(plugin, req);
      break;
    case 'unshare':
      out = await handleUnshare(plugin, req);
      break;
    default:
      out = { ok: false, error: 'unknown_action' };
  }
  emit(out);
}

main().catch((err) => {
  emit({
    ok: false,
    error: 'drive_helper_failed',
    message: scrubMessage(err && err.message ? err.message : String(err)),
  });
  process.exitCode = 1;
});
