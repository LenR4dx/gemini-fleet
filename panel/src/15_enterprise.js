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

  function scrub(msg) {
    return String(msg || '')
      .replace(/AIza[0-9A-Za-z_\-]{10,}/g, '[redacted]')
      .replace(/SAPISID(?:1P|3P)?HASH\s+\S+/g, 'SAPISIDHASH [redacted]')
      .slice(0, 240);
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

  function readHosts() {
    const w = wiz();
    const keys = ['GuDyCc', 'h0jTjf'];
    for (let i = 0; i < keys.length; i++) {
      const raw = w[keys[i]];
      if (typeof raw !== 'string' || !raw) continue;
      try {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed.fpaHost === 'string' && parsed.fpaHost.indexOf('https://') === 0) {
          return parsed;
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

  async function widgetRpc(rpcName, payload) {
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
    const root = String(hosts.fpaHost || '').replace(/\/+$/, '');
    const url = root + '/v1alpha/locations/global/' + rpcName + '?key=' + encodeURIComponent(key);
    const headers = {
      'Content-Type': 'application/json',
      'X-Goog-Api-Client': 'gemini-enterprise-next/1.0.0',
      'X-Goog-Authuser': String(authuser),
      Authorization: auth,
    };
    if (token) headers['X-Server-Token'] = token;
    const body = JSON.stringify(Object.assign({ additionalParams: { token: '-' }, configId: cid }, payload || {}));
    let resp;
    try {
      resp = await fetch(url, { method: 'POST', credentials: 'include', headers, body });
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
    const m = String(mode || 'AUTO').trim().toUpperCase().replace(/^APPROVAL_MODE_/, '');
    if (m === 'ASK' || m === 'AUTO' || m === 'ALWAYS_APPROVE') return m;
    return 'AUTO';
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
    let task = buildTaskPayload(o);
    let res = await widgetRpc('widgetCreateTask', { agentId, task });
    if (!res.ok && /model/i.test(String(res.error || '')) && task.spec.modelConfig.model && task.spec.modelConfig.model.indexOf('publishers/') === 0) {
      task.spec.modelConfig.model = task.spec.modelConfig.model.split('/').pop();
      res = await widgetRpc('widgetCreateTask', { agentId, task });
    }
    if (!res.ok && /parent/i.test(String(res.error || '')) && task.parentTaskId) {
      delete task.parentTaskId;
      res = await widgetRpc('widgetCreateTask', { agentId, task });
    }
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
    const host = (typeof location !== 'undefined' && location.hostname) || '';
    const enterprise = host === 'enterprise.gemini.google.com' || host === 'enterprise.gemini.cloud.google';
    const models = listModelsSync();
    return {
      ok: enterprise,
      surface: enterprise ? 'enterprise' : 'consumer',
      authuser: authuserFromPath(pagePath()),
      configPresent: !!configIdFromPath(pagePath()),
      location: 'global',
      origin: pageOrigin(),
      modelNames: models.models.map((m) => m.name),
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
  }
  return api;
})();
