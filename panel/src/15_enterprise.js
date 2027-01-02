// In-page Gemini Enterprise widget client. Cookies, the WIZ server token, and the
// frontend API key are read only to sign requests and are never returned.
const ZF_ENTERPRISE = (() => {
  const FALLBACK_MODELS = [
    { name: 'Auto', model: '', virtual: true },
    { name: 'Gemini Helium', model: 'gemini-helium', virtual: false },
    { name: 'Gemini Neon', model: 'gemini-4-neon', virtual: false },
    { name: 'Gemini Hydrogen', model: 'gemini-4-hydrogen-fast', virtual: false },
    { name: 'Gemini Carbon', model: 'gemini-4-carbon', virtual: false },
  ];

  function scrub(msg, maxLen) {
    const out = String(msg || '')
      .replace(/AIza[0-9A-Za-z_\-]{10,}/g, '[redacted]')
      .replace(/SAPISID(?:1P|3P)?HASH\s+\S+/g, 'SAPISIDHASH [redacted]')
      .replace(/projects\/\d+\//g, 'projects/[redacted]/');
    return maxLen === 0 ? out : out.slice(0, maxLen || 240);
  }

  function cookieValue(name) {
    const raw = String((typeof document !== 'undefined' && document.cookie) || '');
    const prefix = name + '=';
    const parts = raw.split(';');
    for (let i = 0; i < parts.length; i++) {
      const t = parts[i].trim();
      if (t.indexOf(prefix) === 0) return t.slice(prefix.length);
    }
    return '';
  }

  function authuserFromPath(path) {
    const m = String(path || '').match(/\/u\/(\d+)(?:\/|$)/);
    return m ? parseInt(m[1], 10) : 0;
  }

  function configIdFromPath(path) {
    const m = String(path || '').match(
      /\/cid\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/i
    );
    return m ? m[1] : '';
  }

  function wiz() {
    return (typeof window !== 'undefined' && window.WIZ_global_data) || {};
  }

  function isAllowedAiplatformHost(raw) {
    if (typeof raw !== 'string' || !raw) return false;
    try {
      const u = new URL(raw);
      if (u.protocol !== 'https:' || u.username || u.password || u.port || u.pathname !== '/' || u.search || u.hash) {
        return false;
      }
      return (
        u.hostname === 'aiplatform.clients6.google.com' ||
        /^content-aiplatform\.[a-z0-9-]+\.rep\.googleapis\.com$/.test(u.hostname)
      );
    } catch (_) {
      return false;
    }
  }

  function readHosts() {
    const w = wiz();
    const keys = ['GuDyCc', 'h0jTjf'];
    for (let i = 0; i < keys.length; i++) {
      const raw = w[keys[i]];
      if (typeof raw !== 'string' || !raw) continue;
      try {
        const parsed = JSON.parse(raw);
        if (parsed && parsed.fpaHost === 'https://discoveryengine.clients6.google.com') {
          return {
            fpaHost: 'https://discoveryengine.clients6.google.com',
            aiplatformHost: isAllowedAiplatformHost(parsed.aiplatformHost)
              ? parsed.aiplatformHost.replace(/\/+$/, '')
              : 'https://aiplatform.clients6.google.com',
          };
        }
      } catch (_) {}
    }
    return {
      fpaHost: 'https://discoveryengine.clients6.google.com',
      aiplatformHost: 'https://aiplatform.clients6.google.com',
    };
  }

  async function sha1Hex(text) {
    const buf = await crypto.subtle.digest('SHA-1', new TextEncoder().encode(String(text)));
    const bytes = new Uint8Array(buf);
    let hex = '';
    for (let i = 0; i < bytes.length; i++) hex += bytes[i].toString(16).padStart(2, '0');
    return hex;
  }

  async function hashPart(label, cookie, origin, ts) {
    if (!cookie) return '';
    const hex = await sha1Hex(ts + ' ' + cookie + ' ' + origin);
    return label + ' ' + ts + '_' + hex;
  }

  async function authorizationHeader(origin, ts) {
    const sap = cookieValue('SAPISID') || cookieValue('__Secure-3PAPISID');
    const p1 = cookieValue('__Secure-1PAPISID');
    const p3 = cookieValue('__Secure-3PAPISID');
    const parts = [];
    if (sap) parts.push(await hashPart('SAPISIDHASH', sap, origin, ts));
    if (p1) parts.push(await hashPart('SAPISID1PHASH', p1, origin, ts));
    if (p3) parts.push(await hashPart('SAPISID3PHASH', p3, origin, ts));
    return parts.join(' ');
  }

  async function discoverApiKey() {
    const fromWiz = wiz().mUhl2b;
    if (typeof fromWiz === 'string' && fromWiz.indexOf('AIza') === 0) return fromWiz;
    const urls = [];
    try {
      const entries = performance.getEntriesByType('resource') || [];
      for (let i = 0; i < entries.length; i++) {
        const name = String(entries[i].name || '');
        if (name.indexOf('/m=_b') >= 0) urls.push(name);
      }
    } catch (_) {}
    try {
      const scripts = document.querySelectorAll('script[src]');
      for (let i = 0; i < scripts.length; i++) {
        const src = String(scripts[i].src || '');
        if (src.indexOf('/m=_b') >= 0) urls.push(src);
      }
    } catch (_) {}
    const seen = {};
    for (let i = 0; i < urls.length && i < 8; i++) {
      const u = urls[i];
      if (seen[u]) continue;
      seen[u] = true;
      try {
        const resp = await fetch(u, { credentials: 'omit' });
        if (!resp.ok) continue;
        const body = await resp.text();
        const at = body.indexOf('!=="AIza');
        if (at < 0) continue;
        const m = body.slice(at, at + 90).match(/AIza[0-9A-Za-z_\-]{20,}/);
        if (m) return m[0];
      } catch (_) {}
    }
    return '';
  }

  function pageOrigin() {
    return (typeof location !== 'undefined' && location.origin) || '';
  }

  function pagePath() {
    return (typeof location !== 'undefined' && location.pathname) || '';
  }

  let _cachedAppConfig = null;

  async function widgetAuthContext() {
    if (!['https://enterprise.gemini.google.com', 'https://enterprise.gemini.cloud.google'].includes(pageOrigin())) {
      return { ok: false, error: 'enterprise_surface_required' };
    }
    const cid = configIdFromPath(pagePath());
    if (!cid) return { ok: false, error: 'missing_config' };
    const hosts = readHosts();
    const key = await discoverApiKey();
    if (!key) return { ok: false, error: 'api_key_unavailable' };
    const origin = pageOrigin();
    const ts = Math.floor(Date.now() / 1000);
    const auth = await authorizationHeader(origin, ts);
    if (!auth) return { ok: false, error: 'credentials_missing' };
    const token = typeof wiz().iklPnb === 'string' ? wiz().iklPnb : '';
    const authuser = authuserFromPath(pagePath());
    const headers = {
      'Content-Type': 'application/json',
      'X-Goog-Api-Client': 'gemini-enterprise-next/1.0.0',
      'X-Goog-Authuser': String(authuser),
      Authorization: auth,
    };
    if (token) headers['X-Server-Token'] = token;
    return { ok: true, cid, hosts, key, headers, authuser };
  }

  async function widgetRpc(rpcName, payload) {
    const ctx = await widgetAuthContext();
    if (!ctx.ok) return ctx;
    const root = String(ctx.hosts.fpaHost || '').replace(/\/+$/, '');
    const url = root + '/v1alpha/locations/global/' + rpcName + '?key=' + encodeURIComponent(ctx.key);
    const body = JSON.stringify(Object.assign({ additionalParams: { token: '-' }, configId: ctx.cid }, payload || {}));
    let resp;
    try {
      resp = await fetch(url, { method: 'POST', credentials: 'include', headers: ctx.headers, body });
    } catch (err) {
      return { ok: false, error: scrub(err && err.message ? err.message : err) };
    }
    const text = await resp.text();
    let parsed = {};
    try { parsed = text ? JSON.parse(text) : {}; } catch (_) { parsed = {}; }
    if (!resp.ok) {
      const statusName = parsed.error && parsed.error.status;
      const message = parsed.error && parsed.error.message;
      const reason = statusName && message ? statusName + ': ' + message : (statusName || message || ('http_' + resp.status));
      return { ok: false, status: resp.status, error: scrub(reason) };
    }
    return { ok: true, status: resp.status, body: parsed };
  }

  function validateArtifactPath(rawPath) {
    if (typeof rawPath !== 'string' || !rawPath.trim() || rawPath.length > 1024) return null;
    if (/[\x00-\x1f\x7f\\]/.test(rawPath)) return null;
    const parts = rawPath.split('/');
    for (let i = 0; i < parts.length; i++) {
      if (parts[i] === '..') return null;
    }
    return rawPath.trim();
  }

  function extractStreamObjects(buffer) {
    const objects = [];
    let i = 0;
    let ended = false;
    const len = buffer.length;
    while (i < len) {
      while (i < len && /[\s,[\]]/.test(buffer[i])) {
        if (buffer[i] === ']') ended = true;
        i++;
      }
      if (i >= len || buffer[i] !== '{') break;
      const start = i;
      let depth = 0;
      let inStr = false;
      let esc = false;
      let closed = false;
      while (i < len) {
        const ch = buffer[i];
        if (inStr) {
          if (esc) esc = false;
          else if (ch === '\\') esc = true;
          else if (ch === '"') inStr = false;
        } else {
          if (ch === '"') inStr = true;
          else if (ch === '{') depth++;
          else if (ch === '}') {
            depth--;
            if (depth === 0) {
              i++;
              closed = true;
              break;
            }
          }
        }
        i++;
      }
      if (!closed) {
        return { objects, rest: buffer.slice(start), ended: false };
      }
      const rawObj = buffer.slice(start, i);
      try {
        objects.push(JSON.parse(rawObj));
      } catch (_) {}
    }
    return { objects, rest: '', ended };
  }

  async function resolveTaskResourceName(agentId, taskId, ctxOverride) {
    const aId = String(agentId || '').trim();
    const tId = String(taskId || '').trim();
    if (!aId || !tId || !/^[A-Za-z0-9._-]+$/.test(aId) || !/^[A-Za-z0-9._-]+$/.test(tId)) {
      return { ok: false, error: 'invalid_task_or_agent' };
    }
    const ctx = ctxOverride || await widgetAuthContext();
    if (!ctx.ok) return ctx;
    if (_cachedAppConfig && _cachedAppConfig.cid === ctx.cid) {
      return {
        ok: true,
        ctx,
        taskName: 'projects/' + _cachedAppConfig.projectNumber + '/locations/' + _cachedAppConfig.location + '/agents/' + aId + '/tasks/' + tId,
      };
    }
    const root = String(ctx.hosts.fpaHost || '').replace(/\/+$/, '');
    let resp;
    try {
      resp = await fetch(root + '/v1alpha/locations/global:lookupAppConfig?key=' + encodeURIComponent(ctx.key), {
        method: 'POST',
        credentials: 'include',
        redirect: 'manual',
        headers: ctx.headers,
        body: JSON.stringify({ configId: ctx.cid }),
        signal: AbortSignal.timeout(10000),
      });
    } catch (err) {
      return { ok: false, error: scrub(err && err.message ? err.message : err) };
    }
    if (!resp || resp.type === 'opaqueredirect' || !resp.ok) {
      return { ok: false, status: resp ? resp.status : 0, error: 'lookup_app_config_failed' };
    }
    let body = {};
    try { body = await resp.json(); } catch (_) { body = {}; }
    const details = body.engineResourceDetails || body.engine_resource_details || {};
    let projectNumber = String(details.projectNumber || details.project_number || '');
    let location = String(details.location || '') || '';
    if ((!projectNumber || !location) && typeof body.engine === 'string') {
      const m = body.engine.match(/^projects\/(\d+)\/locations\/([a-z0-9-]+)(?:\/|$)/i);
      if (m) {
        if (!projectNumber) projectNumber = m[1];
        if (!location) location = m[2];
      }
    }
    if (!location) location = 'global';
    if (!/^\d+$/.test(projectNumber) || !/^[a-z0-9-]+$/i.test(location)) {
      return { ok: false, error: 'app_config_incomplete' };
    }
    _cachedAppConfig = { cid: ctx.cid, projectNumber, location };
    return {
      ok: true,
      ctx,
      taskName: 'projects/' + projectNumber + '/locations/' + location + '/agents/' + aId + '/tasks/' + tId,
    };
  }

  async function streamTask(opts) {
    const o = opts || {};
    const taskId = String(o.taskId || '');
    if (!taskId) return { ok: false, error: 'missing_task' };
    let agentId = String(o.agentId || '');
    if (!agentId) agentId = await discoverAgentId();
    if (!agentId) return { ok: false, error: 'agent_unavailable' };
    const ctx = await widgetAuthContext();
    if (!ctx.ok) return ctx;
    const root = String(ctx.hosts.fpaHost || '').replace(/\/+$/, '');
    const url = root + '/v1alpha/locations/global/widgetStreamTask?key=' + encodeURIComponent(ctx.key);
    const idleMs = Math.max(200, Math.min(10000, Number(o.idleMs) || 1500));
    const maxWaitMs = Math.max(1000, Math.min(60000, Number(o.maxWaitMs) || 15000));
    const maxBytes = Math.max(65536, Math.min(16777216, Number(o.maxBytes) || 4194304));
    const startSeq = String(o.nextStepSeqNum != null ? o.nextStepSeqNum : '0');
    const TERMINAL = { IDLE: 1, COMPLETED: 1, FAILED: 1, CANCELLED: 1, REQUIRES_ACTION: 1, SUSPENDED: 1 };
    const ctrl = new AbortController();
    const hardTimer = setTimeout(() => ctrl.abort(), maxWaitMs);
    let resp = null;
    let buf = '';
    let totalBytes = 0;
    let truncated = false;
    let streamEnded = false;
    let timedOutBeforeTerminal = false;
    const states = [];
    const steps = [];
    const toolCalls = [];
    const seenSeq = new Set();
    const tokenUsage = {
      promptTokenCount: 0,
      cachedTokenCount: 0,
      candidatesTokenCount: 0,
      thoughtsTokenCount: 0,
      totalTokenCount: 0,
    };
    let lastState = '';
    let lastSeqNum = 0;
    let seenTerminalState = false;
    let modelBlocks = [];
    let allModelBlocksCount = 0;

    function processObj(obj) {
      const events = obj && Array.isArray(obj.events) ? obj.events : [];
      for (let i = 0; i < events.length; i++) {
        const ev = events[i];
        if (!ev || typeof ev !== 'object') continue;
        const seqNum = Number(ev.seqNum);
        if (Number.isFinite(seqNum) && seqNum > 0) {
          seenSeq.add(seqNum);
          if (seqNum > lastSeqNum) lastSeqNum = seqNum;
        }
        if (ev.stepUsage && typeof ev.stepUsage === 'object') {
          for (const k of Object.keys(tokenUsage)) {
            const v = Number(ev.stepUsage[k] || 0);
            if (Number.isFinite(v)) tokenUsage[k] += v;
          }
        }
        if (ev.stateChanged && ev.stateChanged.state) {
          const st = String(ev.stateChanged.state).toUpperCase();
          lastState = st;
          states.push({ seqNum: Number.isFinite(seqNum) ? seqNum : null, state: st });
          if (TERMINAL[st]) seenTerminalState = true;
          else if (st === 'WORKING' || st === 'QUEUED') seenTerminalState = false;
        }
        const step = ev.step;
        if (!step || typeof step !== 'object') continue;
        if (step.toolCall && step.toolCall.functionCall && step.toolCall.functionCall.name) {
          toolCalls.push({
            seqNum: Number.isFinite(seqNum) ? seqNum : null,
            name: scrub(step.toolCall.functionCall.name, 120),
          });
        }
        const content = step.content;
        if (!content || typeof content !== 'object') continue;
        const role = String(content.role || '').toLowerCase();
        const contentStatus = String(content.contentStatus || '');
        const parts = Array.isArray(content.content) ? content.content : [];
        const textParts = [];
        for (let p = 0; p < parts.length; p++) {
          if (parts[p] && typeof parts[p].text === 'string') textParts.push(parts[p].text);
        }
        const joined = textParts.join('');
        if (joined || step.toolCall) {
          steps.push({
            seqNum: Number.isFinite(seqNum) ? seqNum : null,
            role,
            contentStatus: contentStatus || null,
            preview: scrub(joined.replace(/\s+/g, ' ').trim(), 160),
          });
        }
        if (role === 'user' || role === 'agent') {
          modelBlocks = [];
        } else if (role === 'model' && contentStatus !== 'ESCALATION_FILLER' && joined) {
          allModelBlocksCount++;
          modelBlocks.push(joined);
        }
      }
    }

    try {
      resp = await fetch(url, {
        method: 'POST',
        credentials: 'include',
        redirect: 'manual',
        headers: ctx.headers,
        body: JSON.stringify({
          additionalParams: { token: '-' },
          configId: ctx.cid,
          taskId,
          agentId,
          nextStepSeqNum: startSeq,
        }),
        signal: ctrl.signal,
      });
      if (resp.type === 'opaqueredirect') return { ok: false, error: 'redirect' };
      if (!resp.ok) {
        const errTxt = await resp.text().catch(() => '');
        return { ok: false, status: resp.status, error: scrub(errTxt || ('http_' + resp.status)) };
      }
      if (!resp.body || typeof resp.body.getReader !== 'function') {
        const raw = await resp.text();
        totalBytes = raw.length;
        const extracted = extractStreamObjects(raw);
        for (let i = 0; i < extracted.objects.length; i++) processObj(extracted.objects[i]);
        streamEnded = extracted.ended;
      } else {
        const reader = resp.body.getReader();
        const dec = new TextDecoder();
        try {
          while (true) {
            const waitMs = seenTerminalState ? idleMs : maxWaitMs;
            let tmr = null;
            const raced = await Promise.race([
              reader.read(),
              new Promise((resolve) => { tmr = setTimeout(() => resolve({ __idleTimeout: true }), waitMs); }),
            ]);
            if (tmr) clearTimeout(tmr);
            if (raced && raced.__idleTimeout) {
              if (!seenTerminalState) timedOutBeforeTerminal = true;
              try { await reader.cancel(); } catch (_) {}
              break;
            }
            if (raced.done) {
              streamEnded = true;
              break;
            }
            const chunk = raced.value;
            if (chunk) {
              totalBytes += chunk.byteLength || chunk.length || 0;
              if (totalBytes > maxBytes) {
                truncated = true;
                try { await reader.cancel(); } catch (_) {}
                break;
              }
              buf += dec.decode(chunk, { stream: true });
              const extracted = extractStreamObjects(buf);
              buf = extracted.rest;
              for (let i = 0; i < extracted.objects.length; i++) processObj(extracted.objects[i]);
              if (extracted.ended) {
                streamEnded = true;
                try { await reader.cancel(); } catch (_) {}
                break;
              }
            }
          }
          buf += dec.decode();
          if (buf.trim()) {
            const tail = extractStreamObjects(buf);
            for (let i = 0; i < tail.objects.length; i++) processObj(tail.objects[i]);
          }
        } catch (err) {
          if (!seenTerminalState) timedOutBeforeTerminal = true;
        }
      }
    } catch (err) {
      if (!seenTerminalState) {
        return { ok: false, error: scrub(err && err.message ? err.message : err) };
      }
    } finally {
      clearTimeout(hardTimer);
    }

    let contiguousFromStart = startSeq === '0' && seenSeq.size > 0;
    if (contiguousFromStart) {
      for (let s = 1; s <= lastSeqNum; s++) {
        if (!seenSeq.has(s)) {
          contiguousFromStart = false;
          break;
        }
      }
    }
    let completeness = 'UNKNOWN';
    if (truncated || timedOutBeforeTerminal) completeness = 'PARTIAL';
    else if (lastState === 'WORKING' || lastState === 'QUEUED') completeness = 'WORKING';
    else if (seenTerminalState && (contiguousFromStart || streamEnded)) completeness = 'COMPLETE';

    const text = scrub(modelBlocks.join('\n'), 0);
    return {
      ok: true,
      taskId,
      agentId,
      text,
      textLen: text.length,
      steps,
      stepCount: steps.length,
      toolCalls,
      tokenUsage,
      states,
      lastState,
      lastSeqNum,
      allModelBlocksCount,
      completeness,
      truncated,
      source: 'widgetStreamTask',
    };
  }

  async function listArtifacts(opts) {
    const o = opts || {};
    const taskId = String(o.taskId || '');
    if (!taskId) return { ok: false, error: 'missing_task', artifacts: [] };
    let agentId = String(o.agentId || '');
    if (!agentId) agentId = await discoverAgentId();
    if (!agentId) return { ok: false, error: 'agent_unavailable', artifacts: [] };
    const folder = o.folder !== undefined ? validateArtifactPath(o.folder) : undefined;
    if (o.folder !== undefined && folder === null) {
      return { ok: false, error: 'invalid_artifact_path', artifacts: [] };
    }
    const resolved = await resolveTaskResourceName(agentId, taskId);
    if (!resolved.ok) return Object.assign({}, resolved, { artifacts: [] });
    const ctx = resolved.ctx;
    if (!isAllowedAiplatformHost(ctx.hosts.aiplatformHost)) {
      return { ok: false, error: 'untrusted_aiplatform_host', artifacts: [] };
    }
    const pageSize = Math.max(1, Math.min(500, Number(o.pageSize) || 200));
    const recursive = o.recursive !== false;
    const artifacts = [];
    let pageToken = '';
    let truncated = false;
    const seenTokens = new Set();
    for (let page = 0; page < 5; page++) {
      const u = new URL(ctx.hosts.aiplatformHost + '/v1beta1/' + resolved.taskName + '/artifacts');
      u.searchParams.set('recursive', String(recursive));
      u.searchParams.set('pageSize', String(pageSize));
      u.searchParams.set('key', ctx.key);
      if (folder) u.searchParams.set('path', folder);
      if (pageToken) u.searchParams.set('pageToken', pageToken);
      let resp;
      try {
        resp = await fetch(u.href, {
          method: 'GET',
          credentials: 'include',
          redirect: 'manual',
          headers: ctx.headers,
          signal: AbortSignal.timeout(15000),
        });
      } catch (err) {
        return { ok: false, error: scrub(err && err.message ? err.message : err), artifacts };
      }
      if (!resp || resp.type === 'opaqueredirect' || !resp.ok) {
        return { ok: false, status: resp ? resp.status : 0, error: 'list_artifacts_failed', artifacts };
      }
      let body = {};
      try { body = await resp.json(); } catch (_) { body = {}; }
      const raw = Array.isArray(body.workspaceArtifacts)
        ? body.workspaceArtifacts
        : (Array.isArray(body.artifacts) ? body.artifacts : []);
      for (let i = 0; i < raw.length; i++) {
        const entry = raw[i] || {};
        const item = (entry.taskArtifactFile && typeof entry.taskArtifactFile === 'object') ? entry.taskArtifactFile : entry;
        if (String(item.type || '').toUpperCase() === 'DIRECTORY') continue;
        const p = validateArtifactPath(String(item.path || ''));
        if (!p) continue;
        const sizeVal = item.sizeBytes != null ? Number(item.sizeBytes) : (item.size != null ? Number(item.size) : null);
        artifacts.push({
          path: p,
          name: String(item.name || p.split('/').pop() || ''),
          mimeType: String(item.mimeType || item.contentType || ''),
          sizeBytes: Number.isFinite(sizeVal) ? sizeVal : null,
          updateTime: item.updateTime || '',
        });
      }
      if (body.truncated) truncated = true;
      const next = body.nextPageToken ? String(body.nextPageToken) : '';
      if (!next || seenTokens.has(next)) break;
      seenTokens.add(next);
      pageToken = next;
      if (page === 4) truncated = true;
    }
    return { ok: true, artifacts, count: artifacts.length, truncated };
  }

  async function downloadArtifact(opts) {
    const o = opts || {};
    const taskId = String(o.taskId || '');
    const cleanPath = validateArtifactPath(o.path);
    if (!taskId) return { ok: false, error: 'missing_task' };
    if (!cleanPath) return { ok: false, error: 'invalid_artifact_path' };
    let agentId = String(o.agentId || '');
    if (!agentId) agentId = await discoverAgentId();
    if (!agentId) return { ok: false, error: 'agent_unavailable' };
    const resolved = await resolveTaskResourceName(agentId, taskId);
    if (!resolved.ok) return resolved;
    const ctx = resolved.ctx;
    if (!isAllowedAiplatformHost(ctx.hosts.aiplatformHost)) {
      return { ok: false, error: 'untrusted_aiplatform_host' };
    }
    const maxBytes = Math.max(1024, Math.min(26214400, Number(o.maxBytes) || 26214400));
    const u = new URL(ctx.hosts.aiplatformHost + '/v1beta1/' + resolved.taskName + ':download');
    u.searchParams.set('path', cleanPath);
    u.searchParams.set('alt', 'media');
    u.searchParams.set('key', ctx.key);
    let resp;
    try {
      resp = await fetch(u.href, {
        method: 'GET',
        credentials: 'include',
        redirect: 'manual',
        headers: Object.assign({}, ctx.headers, { 'X-Goog-Encode-Response-If-Executable': 'base64' }),
        signal: AbortSignal.timeout(90000),
      });
    } catch (err) {
      return { ok: false, error: scrub(err && err.message ? err.message : err) };
    }
    if (!resp || resp.type === 'opaqueredirect' || !resp.ok) {
      return { ok: false, status: resp ? resp.status : 0, error: 'artifact_download_failed' };
    }
    const cl = Number(resp.headers.get('content-length') || 0);
    if (cl > maxBytes) return { ok: false, error: 'artifact_too_large' };
    const safetyEnc = String(resp.headers.get('x-goog-safety-encoding') || resp.headers.get('x-goog-encode-response-if-executable') || '').toLowerCase();
    let dataB64 = '';
    let byteLen = 0;
    if (safetyEnc === 'base64') {
      const b64Text = (await resp.text()).replace(/\s+/g, '');
      let decoded;
      try { decoded = atob(b64Text); } catch (_) { return { ok: false, error: 'artifact_decode_failed' }; }
      byteLen = decoded.length;
      if (byteLen > maxBytes) return { ok: false, error: 'artifact_too_large' };
      dataB64 = b64Text;
    } else {
      const bytes = new Uint8Array(await resp.arrayBuffer());
      if (bytes.length > maxBytes) return { ok: false, error: 'artifact_too_large' };
      let bin = '';
      for (let i = 0; i < bytes.length; i += 0x8000) {
        bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
      }
      byteLen = bytes.length;
      dataB64 = btoa(bin);
    }
    const parts = cleanPath.split('/');
    const filename = parts[parts.length - 1] || 'artifact';
    return {
      ok: true,
      path: cleanPath,
      filename,
      mimeType: resp.headers.get('content-type') || 'application/octet-stream',
      bytes: byteLen,
      data: dataB64,
    };
  }

  async function listConnectors() {
    const res = await widgetRpc('widgetFetchConnectorWidgets', { fetchConnectorWidgetsRequest: {} });
    if (!res.ok) return { ok: false, error: res.error || 'list_connectors_failed', count: 0, connectors: [] };
    const raw = (res.body && res.body.fetchConnectorWidgetsResponse && res.body.fetchConnectorWidgetsResponse.connectorWidgets) || [];
    const connectors = [];
    if (Array.isArray(raw)) {
      for (let i = 0; i < raw.length; i++) {
        const c = raw[i] || {};
        connectors.push({
          displayName: scrub(c.displayName || '', 120),
          connectorConfigId: scrub(c.connectorConfigId || '', 80),
          authorizationState: scrub(c.authorizationState || '', 64),
          notRequiredReason: c.notRequiredReason ? scrub(c.notRequiredReason, 80) : null,
        });
      }
    }
    return { ok: true, count: connectors.length, connectors };
  }

  function resolveModel(label) {
    const raw = String(label || '').trim();
    const key = raw.toLowerCase();
    const aliases = {
      '4 neon': 'gemini-4-neon',
      neon: 'gemini-4-neon',
      'gemini neon': 'gemini-4-neon',
      '4 hydrogen': 'gemini-4-hydrogen-fast',
      hydrogen: 'gemini-4-hydrogen-fast',
      fast: 'gemini-4-hydrogen-fast',
      '4 carbon': 'gemini-4-carbon',
      carbon: 'gemini-4-carbon',
      ultra: 'gemini-4-carbon',
      helium: 'gemini-helium',
      'gemini helium': 'gemini-helium',
      auto: '',
      lite: '',
    };
    if (Object.prototype.hasOwnProperty.call(aliases, key)) {
      const id = aliases[key];
      return id ? { mode: 'USER_SELECTED', id } : { mode: 'AUTO', id: '' };
    }
    if (!raw || key === 'auto') return { mode: 'AUTO', id: '' };
    if (raw.indexOf('publishers/') === 0) return { mode: 'USER_SELECTED', id: raw.split('/').pop() };
    return { mode: 'USER_SELECTED', id: raw };
  }

  function resolveApproval(mode) {
    const m = String(mode || 'ASK').trim().toUpperCase().replace(/^APPROVAL_MODE_/, '');
    if (m === 'ASK' || m === 'AUTO' || m === 'ALWAYS_APPROVE') return m;
    return 'ASK';
  }

  function buildTaskPayload(opts) {
    const o = opts || {};
    const prompt = String(o.prompt || '');
    const title = String(o.title || prompt.slice(0, 80) || 'Fleet task');
    const model = resolveModel(o.model);
    const modelConfig = { modelSelectionMode: model.mode };
    if (model.id) modelConfig.model = 'publishers/google/models/' + model.id;
    // The widget AgentTask schema rejects effortLevel. Fleet keeps effort in local state only.
    const task = {
      title,
      labels: { 'goog-task-origin': 'gemini-fleet' },
      spec: {
        inputs: [{ content: { role: 'user', content: [{ text: prompt }] } }],
        modelConfig,
        hitlConfig: { approvalMode: resolveApproval(o.approvalMode) },
      },
    };
    if (o.parentTaskId) task.parentTaskId = String(o.parentTaskId);
    return task;
  }

  function sanitizeTask(task) {
    if (!task || typeof task !== 'object') return null;
    const spec = task.spec || {};
    const mc = spec.modelConfig || {};
    const hc = spec.hitlConfig || {};
    const detail = task.stateDetail || task.state_detail || {};
    return {
      id: String(task.id || ''),
      agentId: String(task.agentId || ''),
      parentTaskId: String(task.parentTaskId || ''),
      title: String(task.title || '').slice(0, 180),
      state: String(task.state || ''),
      reason: String(detail.reason || detail.stateReason || ''),
      updateTime: task.updateTime || task.updateStateTime || '',
      createTime: task.createTime || '',
      modelSelectionMode: String(mc.modelSelectionMode || ''),
      model: String(mc.model || ''),
      effortLevel: String(mc.effortLevel || ''),
      approvalMode: String(hc.approvalMode || ''),
    };
  }

  function mapTask(task) {
    const t = sanitizeTask(task) || {};
    const state = String(t.state || 'STATE_UNSPECIFIED').toUpperCase();
    const working = state === 'WORKING' || state === 'QUEUED' || state === 'SUSPENDING' || state === 'STATE_UNSPECIFIED';
    const approval = state === 'REQUIRES_ACTION';
    let panelKind = 'IDLE';
    if (working) panelKind = 'WORKING';
    else if (approval) panelKind = 'APPROVAL';
    else if (state === 'FAILED') panelKind = 'ERROR';
    const reason = t.reason || '';
    return {
      panelKind,
      candState: working ? [1] : [2],
      hasApprovalCard: approval,
      isFailedTurn: false,
      lastStep: reason ? (state + ' · ' + reason) : state,
      respTail: reason ? ('state=' + state + ' reason=' + reason) : ('state=' + state),
      respId: String(t.updateTime || t.id || state),
      stepCount: working ? 1 : 0,
      promptHead: t.title || '',
      state,
      reason,
      agentId: t.agentId || '',
      taskId: t.id || '',
    };
  }

  function collectModelNodes(node, out, depth) {
    if (!node || depth > 7) return;
    if (Array.isArray(node)) {
      let tagged = false;
      for (let i = 0; i < node.length; i++) {
        const item = node[i];
        if (!item || typeof item !== 'object' || Array.isArray(item)) continue;
        const id = String(item.model || item.modelId || '');
        const name = String(item.displayName || item.name || item.label || '');
        if (!name && !id) continue;
        tagged = true;
        out.push({ name: name || id || 'Model', model: id, virtual: !id || !!(item.isVirtual || item.virtual) });
      }
      if (tagged) return;
      for (let i = 0; i < node.length; i++) collectModelNodes(node[i], out, depth + 1);
      return;
    }
    if (typeof node !== 'object') return;
    if (node.resolvedModels) collectModelNodes(node.resolvedModels, out, depth + 1);
    if (node.modelConfigInfo) collectModelNodes(node.modelConfigInfo, out, depth + 1);
    if (node.uiSettings) collectModelNodes(node.uiSettings, out, depth + 1);
    if (node.anonymousWidgetConfig) collectModelNodes(node.anonymousWidgetConfig, out, depth + 1);
  }

  function listModelsSync() {
    let cfg = wiz().RNdr4d;
    if (typeof cfg === 'string') {
      try { cfg = JSON.parse(cfg); } catch (_) { cfg = null; }
    }
    const found = [];
    collectModelNodes(cfg, found, 0);
    const seen = {};
    const models = [];
    for (let i = 0; i < found.length; i++) {
      const key = found[i].model + '|' + found[i].name;
      if (seen[key]) continue;
      seen[key] = true;
      models.push(found[i]);
    }
    return { ok: true, models: models.length ? models : FALLBACK_MODELS.slice(), fallback: models.length === 0 };
  }

  async function discoverAgentId() {
    try {
      for (let i = 0; i < sessionStorage.length; i++) {
        const key = String(sessionStorage.key(i) || '');
        const m = key.match(/:([a-z0-9]{6,}-[0-9]{4,})$/i);
        if (m) return m[1];
      }
    } catch (_) {}
    try {
      const entries = performance.getEntriesByType('resource') || [];
      for (let i = 0; i < entries.length; i++) {
        const m = String(entries[i].name || '').match(/\/agents\/([a-z0-9]{6,}-[0-9]{4,})(?:\/|$|\?)/i);
        if (m) return m[1];
      }
    } catch (_) {}
    const listed = await widgetRpc('widgetListTasks', { pageSize: 1 });
    const tasks = listed.ok && listed.body && Array.isArray(listed.body.tasks) ? listed.body.tasks : [];
    if (tasks[0] && tasks[0].agentId) return String(tasks[0].agentId);
    return '';
  }

  async function listTasks(opts) {
    const o = opts || {};
    const pageSize = Math.max(1, Math.min(50, Number(o.pageSize) || 20));
    const tasks = [];
    let pageToken = o.pageToken || '';
    let agentId = '';
    for (let page = 0; page < 4; page++) {
      const payload = { pageSize };
      if (pageToken) payload.pageToken = pageToken;
      if (o.agentId) payload.agentId = o.agentId;
      const res = await widgetRpc('widgetListTasks', payload);
      if (!res.ok) return { ok: false, error: res.error || 'list_failed', status: res.status || 0, tasks };
      const body = res.body || {};
      const batch = Array.isArray(body.tasks) ? body.tasks : [];
      for (let i = 0; i < batch.length; i++) {
        const clean = sanitizeTask(batch[i]);
        if (!clean) continue;
        if (!agentId && clean.agentId) agentId = clean.agentId;
        tasks.push(clean);
        if (tasks.length >= pageSize && o.singlePage) break;
      }
      pageToken = body.nextPageToken || '';
      if (!pageToken || o.singlePage || tasks.length >= (Number(o.limit) || pageSize)) break;
    }
    return { ok: true, tasks, agentId, count: tasks.length };
  }

  async function getTask(opts) {
    const o = opts || {};
    const taskId = String(o.taskId || '');
    if (!taskId) return { ok: false, error: 'missing_task' };
    let agentId = String(o.agentId || '');
    if (!agentId) agentId = await discoverAgentId();
    if (!agentId) return { ok: false, error: 'agent_unavailable' };
    const res = await widgetRpc('widgetGetTask', { taskId, agentId });
    if (!res.ok) return { ok: false, error: res.error || 'get_failed', status: res.status || 0 };
    const task = sanitizeTask((res.body && (res.body.task || res.body)) || {});
    return { ok: true, task, mapped: mapTask(task) };
  }

  async function mutate(rpcName, opts) {
    const o = opts || {};
    const taskId = String(o.taskId || '');
    if (!taskId) return { ok: false, error: 'missing_task' };
    let agentId = String(o.agentId || '');
    if (!agentId) agentId = await discoverAgentId();
    if (!agentId) return { ok: false, error: 'agent_unavailable' };
    const res = await widgetRpc(rpcName, { taskId, agentId });
    if (!res.ok) return { ok: false, error: res.error || rpcName + '_failed', status: res.status || 0, taskId, agentId };
    return { ok: true, taskId, agentId, status: res.status };
  }

  async function createTask(opts) {
    const o = opts || {};
    let agentId = String(o.agentId || '');
    if (!agentId) agentId = await discoverAgentId();
    if (!agentId) return { ok: false, error: 'agent_unavailable' };
    const task = buildTaskPayload(o);
    const res = await widgetRpc('widgetCreateTask', { agentId, task });
    let created = null;
    if (res.ok && res.body) {
      if (res.body.task && res.body.task.id) created = res.body.task;
      else if (res.body.id) created = res.body;
    }
    if (!res.ok || !created || !created.id) {
      return { ok: false, error: (res && res.error) || 'create_failed', status: res && res.status };
    }
    return {
      ok: true,
      taskId: String(created.id),
      agentId: String(created.agentId || agentId),
      state: String(created.state || 'QUEUED'),
      title: String(created.title || task.title || '').slice(0, 180),
    };
  }

  async function lookupProjects() {
    const cid = configIdFromPath(pagePath());
    const hosts = readHosts();
    const key = await discoverApiKey();
    if (!cid || !key) return { ok: false, count: 0, projects: [] };
    const origin = pageOrigin();
    const ts = Math.floor(Date.now() / 1000);
    const auth = await authorizationHeader(origin, ts);
    const token = typeof wiz().iklPnb === 'string' ? wiz().iklPnb : '';
    const headers = {
      'Content-Type': 'application/json',
      'X-Goog-Api-Client': 'gemini-enterprise-next/1.0.0',
      'X-Goog-Authuser': String(authuserFromPath(pagePath())),
    };
    if (auth) headers.Authorization = auth;
    if (token) headers['X-Server-Token'] = token;
    const root = String(hosts.fpaHost || '').replace(/\/+$/, '');
    let projectNumber = '';
    let location = 'global';
    try {
      const resp = await fetch(root + '/v1alpha/locations/global:lookupAppConfig?key=' + encodeURIComponent(key), {
        method: 'POST',
        credentials: 'include',
        headers,
        body: JSON.stringify({ configId: cid }),
      });
      if (resp.ok) {
        const body = await resp.json();
        const details = body.engineResourceDetails || body.engine_resource_details || {};
        projectNumber = String(details.projectNumber || details.project_number || '');
        location = String(details.location || 'global') || 'global';
      }
    } catch (_) {
      return { ok: false, count: 0, projects: [] };
    }
    if (!projectNumber) return { ok: true, count: 0, projects: [] };
    const ai = String(hosts.aiplatformHost || 'https://aiplatform.clients6.google.com').replace(/\/+$/, '');
    try {
      const resp = await fetch(
        ai + '/v1beta1/projects/' + encodeURIComponent(projectNumber) + '/locations/' + encodeURIComponent(location) + '/collaborativeProjects?key=' + encodeURIComponent(key),
        { method: 'GET', credentials: 'include', headers }
      );
      if (!resp.ok) return { ok: false, count: 0, projects: [], error: 'http_' + resp.status };
      const body = await resp.json();
      const raw = body.collaborativeProjects || body.projects || [];
      const projects = [];
      if (Array.isArray(raw)) {
        for (let i = 0; i < raw.length; i++) {
          const p = raw[i] || {};
          projects.push({
            id: String(p.id || p.name || ''),
            title: String(p.displayName || p.title || p.name || '').slice(0, 120),
          });
        }
      }
      return { ok: true, count: projects.length, projects };
    } catch (err) {
      return { ok: false, count: 0, projects: [], error: scrub(err && err.message ? err.message : err) };
    }
  }

  function detect() {
    const origin = pageOrigin();
    const enterprise = origin === 'https://enterprise.gemini.google.com' || origin === 'https://enterprise.gemini.cloud.google';
    const consumer = origin === 'https://gemini.google.com';
    const models = enterprise ? listModelsSync() : { models: [], fallback: false };
    return {
      ok: enterprise || consumer,
      surface: enterprise ? 'enterprise' : (consumer ? 'consumer' : 'unknown'),
      authuser: authuserFromPath(pagePath()),
      configPresent: !!configIdFromPath(pagePath()),
      location: 'global',
      origin: pageOrigin(),
      modelNames: models.models.map((m) => m.name),
      modelsVerified: enterprise && !models.fallback,
      email: (typeof wiz().oPEP7c === 'string' && wiz().oPEP7c.indexOf('@') > 0) ? wiz().oPEP7c : '',
    };
  }

  async function quotaReport() {
    const info = detect();
    const listed = await listTasks({ pageSize: 50, limit: 50 });
    const counts = {};
    const reasons = [];
    const tasks = listed.tasks || [];
    for (let i = 0; i < tasks.length; i++) {
      const state = tasks[i].state || 'STATE_UNSPECIFIED';
      counts[state] = (counts[state] || 0) + 1;
      if (tasks[i].reason && reasons.indexOf(tasks[i].reason) < 0) reasons.push(tasks[i].reason);
    }
    const projects = await lookupProjects();
    return {
      ok: !!(info.ok && listed.ok),
      surface: 'enterprise',
      authuser: info.authuser,
      planLabel: 'Enterprise',
      hasPools: false,
      isDasher: false,
      quotaMode: 'server-enforced',
      reasons,
      taskCounts: counts,
      taskCount: tasks.length,
      models: info.modelNames,
      modelsVerified: info.modelsVerified,
      projectCount: projects.count || 0,
      email: info.email || '',
      error: listed.ok ? null : (listed.error || 'list_failed'),
    };
  }

  const api = {
    detect,
    quotaReport,
    listModels: async () => listModelsSync(),
    listTasks,
    getTask,
    streamTask,
    listArtifacts,
    downloadArtifact,
    listConnectors,
    createTask,
    cancelTask: (opts) => mutate('widgetCancelTask', opts),
    resumeTask: (opts) => mutate('widgetResumeTask', opts),
    deleteTask: (opts) => mutate('widgetDeleteTask', opts),
    suspendTask: (opts) => mutate('widgetSuspendTask', opts),
    listProjects: lookupProjects,
    mapTask,
    buildTaskPayload,
    sanitizeTask,
  };
  if (typeof globalThis !== 'undefined' && globalThis.__ZF_DEBUG_AUTH) {
    api.debugAuthorization = async (ts) => authorizationHeader(pageOrigin(), Number(ts) || 0);
    api.extractStreamObjects = extractStreamObjects;
  }
  return api;
})();
