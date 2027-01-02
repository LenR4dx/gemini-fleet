// GENERATED FILE — edit panel/panel.css and panel/src/*.js, then run `python3 panel/build.py`.

(() => {
  'use strict';

  // Cleanly replace any prior mount
  if (window.__ZED_FLEET_PANEL__ && typeof window.__ZED_FLEET_PANEL__.destroy === 'function') {
    try { window.__ZED_FLEET_PANEL__.destroy(); } catch (_) {}
  }

  // =========================================================================
  // 1. Snapshot WIZ_global_data BEFORE unwiring Gemini's Angular UI
  // =========================================================================
  const INITIAL_WIZ = (() => {
    const w = window.WIZ_global_data || {};
    const m = location.pathname.match(/^\/u\/(\d+)\//);
    return {
      acct: m ? parseInt(m[1], 10) : 0,
      at: w.SNlM0e || null,
      bl: w.cfb2h || null,
      fsid: w.FdrFJe || null,
      email: w.oPEP7c || null,
      gaiaId: w.W3Yyqf || null,
    };
  })();

  // =========================================================================
  // 2. Unwire Gemini's Angular/WebChannel UI & lingering timers
  // =========================================================================
  function unwireGeminiUi() {
    try {
      const sentinel = window.setTimeout(() => {}, 0);
      for (let id = 1; id <= sentinel; id++) {
        window.clearTimeout(id);
        window.clearInterval(id);
      }
    } catch (_) {}

    const removeSelectors = [
      'chat-app-orchestrator',
      'chat-app',
      '.cdk-overlay-container',
      'mat-dialog-container',
      'bard-sidenav-container',
      '#zed-fleet-root',
      '#zed-fleet-style',
    ];
    for (const sel of removeSelectors) {
      for (const node of document.querySelectorAll(sel)) {
        try { node.remove(); } catch (_) {}
      }
    }
    for (const child of Array.from(document.body.children)) {
      if (child.tagName !== 'SCRIPT' && child.tagName !== 'LINK' && child.tagName !== 'STYLE') {
        child.style.display = 'none';
      }
    }
    document.title = 'Zed · Gemini Fleet Control Panel';
  }

  // =========================================================================
  // 3. Constants, Regexes & Trusted-Types-Safe DOM Helper (zero innerHTML)
  // =========================================================================
  let USAGE_QUERY_SIG = (() => {
    try { return localStorage.getItem('__zedUsageQsig_v1') || '2/yV6ogJH305BmDAuEcd/qMMe5cm2NO9iZW2ahPv/ynt0='; }
    catch (_) { return '2/yV6ogJH305BmDAuEcd/qMMe5cm2NO9iZW2ahPv/ynt0='; }
  })();
  let usageQsigDiscoveryPromise = null;
  async function discoverLiveUsageQuerySig() {
    if (usageQsigDiscoveryPromise) return usageQsigDiscoveryPromise;
    usageQsigDiscoveryPromise = (async () => {
      try {
        const urls = [];
        for (const s of document.querySelectorAll('script[src]')) {
          if (/gstatic\.com|boq-bard-web|gemini\.google\.com/.test(s.src)) urls.push(s.src);
        }
        const htmlResp = await fetch('/u/0/app', {
          credentials: 'include',
          redirect: 'manual',
          signal: AbortSignal.timeout(12000),
        });
        if (htmlResp.ok) {
          const h = await htmlResp.text();
          for (const m of h.matchAll(/https:\/\/www\.gstatic\.com\/[^"'\s<>]+\.js/g)) urls.push(m[0]);
        }
        for (const src of [...new Set(urls)].slice(0, 24)) {
          try {
            const r = await fetch(src, { signal: AbortSignal.timeout(10000) });
            if (!r.ok) continue;
            const body = await r.text();
            const idx = body.indexOf('includeUsageLimits');
            if (idx < 0) continue;
            const win = body.slice(Math.max(0, idx - 600), Math.min(body.length, idx + 600));
            const m = win.match(/["']([A-Za-z0-9+/]{32,64}={0,2})["']/);
            if (m && m[1]) {
              USAGE_QUERY_SIG = m[1];
              try { localStorage.setItem('__zedUsageQsig_v1', m[1]); } catch (_) {}
              return m[1];
            }
          } catch (_) {}
        }
      } catch (_) {}
      return null;
    })();
    const found = await usageQsigDiscoveryPromise;
    usageQsigDiscoveryPromise = null;
    return found;
  }
  const USAGE_QUERY_VARS = JSON.stringify({
    includeUsageLimits: true,
    g1Request: {},
    workspaceRequest: {},
  });
  const STORAGE_KEY = 'zed_fleet_panel_v2';
  const XSRF_CACHE_KEY = '__zedAcctCtxCache_v1';
  const XSRF_TTL_MS = 4 * 60 * 60 * 1000;

  const APPROVAL_TAIL_RE =
    /are\s+you\s+sure\s+you\s+want\s+to\s+proceed\s+with\s+this\s+action\?|googleusercontent\.com\/action_card_content\//i;
  const RESUME_TAIL_RE =
    /(?:(?:reply|send|say)\s+(?:(?:with\s+)?a\s+(?:\w+\s+){0,2})?[\*"']*(?:to\s+)?(?:continue|resume)[\*"']*|(?:from|on)\s+(?:the|this|your)\s+persisted\s+workspace|send\s+a\s+(?:short|quick|brief)?\s*follow-?up|reply\s+with\s+a\s+(?:short|quick|brief)?\s*(?:prompt|message)|wake\s+the\s+sandbox|once\s+the\s+(?:sandbox|environment)\s+(?:is\s+back|resets)|rebooting\s+your\s+workspace|waking\s+your\s+environment|recreating\s+your\s+session\s+environment|sandbox\s+infrastructure\s+failure|spotting\s+system\s+storage\s+limits|valid\s+sandbox\s+alternatives|sandbox\s+vm\s+entered\s+a\s+stopped\s+state|resume\s+directly\s+from|pick\s+up\s+(?:right|immediately|directly)\s+from|fresh\s+sandbox\s+session|recreated\)\s+and\s+I\s+will|(?:package|deliver|surface|present|output)\s+(?:the\s+downloadable\s+)?`?[A-Za-z0-9._-]*\.zip`?\s*(?:\(|\.$|$|archive|containing)|into\s+the\s+downloadable\s+`?[A-Za-z0-9._-]*\.zip`?|`?[A-Za-z0-9._-]+\.zip`?\s+packaging|restarting\s+your\s+session\s+to\s+resume|final\s+`?\.zip`?\s+packaging|gemini\s+can['’]?t\s+respond\s+right\s+now|try\s+again\s+later\.?)/i;
  const ALLOW_BTN_RE = /^(?:confirm|allow|allow once|proceed|yes,?\s*proceed|approve|continue|run)$/i;
  const DENY_CTX_RE =
    /connect these google apps|google workspace|google drive|gmail|calendar|keep|tasks|youtube|hand\s+off\s+tasks\s+to\s+gemini/i;
  const HANDOFF_CTX_RE = /hand\s+off\s+tasks\s+to\s+gemini/i;

  const PROJECT_HEADER_RE = /^\s*#\s*Project:\s*([A-Za-z0-9][A-Za-z0-9._-]{0,31})\b/i;

  function extractProjectFromText(text) {
    if (!text) return null;
    const lines = String(text).split(/\r?\n/).slice(0, 5);
    for (const line of lines) {
      const s = line.trim();
      if (!s) continue;
      const m = s.match(PROJECT_HEADER_RE);
      return m ? m[1] : null;
    }
    return null;
  }

  function isEnterpriseSurface() {
    const host = (typeof location !== 'undefined' && location.hostname) || '';
    return host === 'enterprise.gemini.google.com' || host === 'enterprise.gemini.cloud.google';
  }

  function slotKeyFor(acct, convId, name, surface) {
    const cid = convId ? String(convId).replace(/^c_/, '') : '';
    if (!cid) return `${Number(acct)}:free:${String(name || 'slot')}`;
    if (surface === 'enterprise') return `ent:${Number(acct)}:${cid}`;
    return `${Number(acct)}:${cid}`;
  }

  function projectBadgeStyle(proj) {
    let h = 0;
    const s = String(proj || '');
    for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) % 360;
    return {
      background: `hsl(${h}, 48%, 17%)`,
      color: `hsl(${h}, 85%, 78%)`,
      borderColor: `hsl(${h}, 55%, 36%)`,
    };
  }

  function el(tag, props, ...children) {
    const node = document.createElement(tag);
    if (props) {
      for (const [k, v] of Object.entries(props)) {
        if (v === undefined || v === null || v === false) continue;
        if (k === 'className') node.className = v;
        else if (k === 'text') node.textContent = String(v);
        else if (k === 'style' && typeof v === 'object') Object.assign(node.style, v);
        else if (k.startsWith('on') && typeof v === 'function') {
          node.addEventListener(k.slice(2).toLowerCase(), v);
        } else if (
          k === 'checked' ||
          k === 'disabled' ||
          k === 'value' ||
          k === 'placeholder' ||
          k === 'title' ||
          k === 'type'
        ) {
          node[k] = v;
        } else {
          node.setAttribute(k, String(v));
        }
      }
    }
    for (const ch of children.flat()) {
      if (ch === undefined || ch === null || ch === false) continue;
      node.appendChild(
        typeof ch === 'string' || typeof ch === 'number' ? document.createTextNode(String(ch)) : ch
      );
    }
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function fmtDur(secs) {
    if (secs === null || secs === undefined || !Number.isFinite(secs) || secs < 0) return '—';
    const s = Math.floor(secs);
    if (s < 60) return `${s}s`;
    const m = Math.floor(s / 60);
    if (m < 60) return `${m}m`;
    const h = Math.floor(m / 60);
    if (h < 48) return `${h}h ${m % 60}m`;
    const d = Math.floor(h / 24);
    return `${d}d ${h % 24}h`;
  }

  function fmtReset(iso) {
    if (!iso) return '';
    const ms = Date.parse(iso);
    if (!Number.isFinite(ms)) return '';
    const diffSec = (ms - Date.now()) / 1000;
    if (diffSec <= 0) return 'now';
    return fmtDur(diffSec);
  }

  function fmtPctShort(v) {
    if (v === null || v === undefined || !Number.isFinite(Number(v))) return '—';
    const p = Number(v) * 100;
    if (p === 0) return '0%';
    if (p < 1) return `${p.toFixed(1)}%`;
    return `${Math.round(p)}%`;
  }

  function sleep(ms) {
    return new Promise((r) => window.setTimeout(r, ms));
  }

  // =========================================================================
  // 4. Persistent State, Account Targets & Graceful Worker Pool Reconciliation
  // =========================================================================
  function loadPersisted() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY) || localStorage.getItem('zed_fleet_panel_v1');
      if (raw) return JSON.parse(raw);
    } catch (_) {}
    return {};
  }

  const saved = loadPersisted();
  const state = {
    identityMode: window.__ZED_FLEET_IDENTITY_MODE__ === true,
    accounts: window.__ZED_FLEET_IDENTITY_MODE__ === true ? {} : (saved.accounts || {}),
    sessions: window.__ZED_FLEET_IDENTITY_MODE__ === true ? {} : (saved.sessions || {}),
    retiredSessions: saved.retiredSessions || {}, // acct -> [ { acct, convId, name, title } ]
    resources: saved.resources || null,      // multi-resource snapshot from fleet_resources.py survey (LLM Lanes B1/B2 + Colab compute)
    logs: [],
    settings: {
      quotaIntervalSec: saved.settings?.quotaIntervalSec ?? 300,
      pollIntervalSec: Math.min(saved.settings?.pollIntervalSec ?? 45, 60),
      spacingMs: saved.settings?.spacingMs ?? 800,
      zombieMins: saved.settings?.zombieMins ?? 15,
      zeroStepZombieMins: saved.settings?.zeroStepZombieMins ?? 8,
      paused: false,
      filterKind: 'ALL',
      filterAcct: 'ALL',
      filterProj: 'ALL',
      search: '',
      showFreeSlots: false,
      logCollapsed: false,
    },
    busy: {
      quotaScan: false,
      sessionPoll: false,
      actionRunning: false,
      currentOp: '',
    },
    captchaGate: {
      active: false,
      acct: 0,
      url: '',
      reason: '',
      sinceTs: 0,
      popupRef: null,
    },
    actionQueue: [],                         // { id, type: 'PROVISION_WORKER'|'APPROVE', acct, convId?, name?, createdTs }
    lastAcctActionTs: {},
    lastQuotaPollTs: window.__ZED_FLEET_IDENTITY_MODE__ === true ? 0 : (saved.lastQuotaPollTs || 0),
    lastSessionPollTs: saved.lastSessionPollTs || 0,
    drawerKey: null,
    inspectResourceWorker: null,
    showGapsModal: false,
    newWorkerModalAcct: null,
    showPendingModal: false,
    pendingCreations: [],
    cooldowns: {},
    approvalCards: {},
    confirmReleaseKey: null,
    uiActionOutbox: [],
    uiActionResults: {},
    uiBridgeLastSeenTs: 0,
    runnerWin: null,
    destroyed: false,
    timers: [],
  };

  function queueIdentityAction(spec) {
    if (!state.identityMode || !spec || typeof spec !== 'object' || !spec.type) return null;
    const dedupKey = spec.convId ? `${spec.type}|${spec.accountKey || ''}|${spec.convId}` : null;
    if (dedupKey) {
      const dup = state.uiActionOutbox.find((a) => `${a.type}|${a.accountKey || ''}|${a.convId || ''}` === dedupKey);
      if (dup) {
        addLog('warn', `Action ${spec.type} already queued for ${spec.name || spec.convId}.`);
        return dup.actionId;
      }
    }
    const rawId = (typeof crypto !== 'undefined' && crypto.randomUUID)
      ? crypto.randomUUID().replace(/-/g, '')
      : `${Date.now().toString(16)}_${Math.random().toString(36).slice(2, 12)}`;
    const actionId = rawId.replace(/[^A-Za-z0-9_-]/g, '').slice(0, 48);
    const item = { actionId, createdTs: Date.now(), ...spec };
    state.uiActionOutbox.push(item);
    state.uiActionResults[actionId] = { status: 'pending', type: spec.type, ts: Date.now() };
    const bridgeAlive = state.uiBridgeLastSeenTs > 0 && (Date.now() - state.uiBridgeLastSeenTs) < 15000;
    addLog(bridgeAlive ? 'info' : 'warn',
      bridgeAlive
        ? `Queued ${spec.type}${spec.name ? ' for ' + spec.name : ''} via local bridge.`
        : `Queued ${spec.type} — start "python3 gemini_panel.py watch-dashboard" to execute.`);
    renderAll();
    return actionId;
  }

  // Purge any persisted phantom duplicate accounts (e.g., u/9..u/15 fallback clones of u/0)
  (() => {
    const seen = new Set();
    for (const k of Object.keys(state.accounts).sort((a, b) => Number(a) - Number(b))) {
      const a = state.accounts[k];
      const fp = a?.hasPools
        ? [
            a.tier || '',
            a.isDasher ? 'D' : 'C',
            a.pools?.GXU_WEEKLY?.windowRefreshesAt || '',
            a.pools?.GXU_FIVE_HOURLY?.windowRefreshesAt || '',
          ].join('|')
        : '';
      if (Number(k) > 0 && fp && seen.has(fp)) {
        delete state.accounts[k];
      } else if (fp) {
        seen.add(fp);
      }
    }
  })();

  const MAX_HISTORY_ITEMS = 120;
  const MAX_HISTORY_RESP_CHARS = 3500;

  function normHistorySteps(rawSteps) {
    if (!Array.isArray(rawSteps)) return [];
    const out = [];
    for (let i = 0; i < rawSteps.length; i++) {
      const st = rawSteps[i];
      if (st && typeof st === 'object') {
        const title = String(st.title || '').trim();
        if (title) out.push({ idx: Number(st.idx || (i + 1)), title });
      } else if (typeof st === 'string' && st.trim()) {
        out.push({ idx: i + 1, title: st.trim() });
      }
    }
    return out;
  }

  function makeTurnHistoryEntry(s) {
    if (!s || typeof s !== 'object') return null;
    const respId = s.respId ? String(s.respId) : null;
    const steps = normHistorySteps(s.steps);
    const stepCount = Math.max(Number(s.stepCount || 0), steps.length);
    const lastStep = String(s.lastStep || (steps.length ? steps[steps.length - 1].title : '')).slice(0, 160);
    const respFull = String(s.respFull || '');
    const respTail = String(s.respTail || (respFull ? respFull.slice(-300).replace(/\s+/g, ' ').trim() : '')).slice(0, 500);
    if (!respId && !steps.length && !respTail && !lastStep) return null;
    const ts = Number(s.firstSeenTs || s.tsSec || s.ts || s.lastChangeTs || Math.floor(Date.now() / 1000));
    return {
      id: respId ? `turn:${respId}` : `turn:ts:${ts}`,
      type: 'turn',
      ts,
      updatedTs: Number(s.lastChangeTs || s.lastPollTs || ts),
      respId,
      kind: String(s.kind || 'UNKNOWN'),
      promptHead: String(s.promptHead || '').slice(0, 200),
      stepCount,
      lastStep,
      steps,
      respTail,
      respFull: respFull.slice(-MAX_HISTORY_RESP_CHARS),
      zipNames: Array.isArray(s.zipNames) ? s.zipNames.slice(0, 6).map(String) : [],
    };
  }

  function mergeWorkerHistory(existing, incoming, opts = null) {
    const authoritative = Boolean(opts && opts.authoritative);
    const byTurn = new Map();
    const byActId = new Map();
    const actFp = new Map();

    const ingest = (arr, isAuth = false) => {
      if (!Array.isArray(arr)) return;
      for (const item of arr) {
        if (!item || typeof item !== 'object') continue;
        if (item.type === 'turn') {
          const rid = item.respId ? String(item.respId) : null;
          const key = rid ? `turn:${rid}` : String(item.id || `turn:ts:${Number(item.ts || 0)}`);
          const steps = normHistorySteps(item.steps);
          const cur = byTurn.get(key);
          if (!cur) {
            byTurn.set(key, {
              id: key,
              type: 'turn',
              ts: Number(item.ts || 0),
              updatedTs: Number(item.updatedTs || item.ts || 0),
              respId: rid,
              kind: String(item.kind || 'UNKNOWN'),
              promptHead: String(item.promptHead || '').slice(0, 200),
              stepCount: Math.max(Number(item.stepCount || 0), steps.length),
              lastStep: String(item.lastStep || (steps.length ? steps[steps.length - 1].title : '')).slice(0, 160),
              steps,
              respTail: String(item.respTail || '').slice(0, 500),
              respFull: String(item.respFull || '').slice(-MAX_HISTORY_RESP_CHARS),
              zipNames: Array.isArray(item.zipNames) ? item.zipNames.slice(0, 6).map(String) : [],
            });
          } else if (isAuth) {
            // Authoritative snapshot (direct hNvQHb RPC or backend state): replace stale/polluted per-turn fields cleanly.
            const incTs = Number(item.ts || 0);
            if (incTs > 0 && (cur.ts <= 0 || incTs < cur.ts)) cur.ts = incTs;
            const incUpd = Number(item.updatedTs || incTs);
            if (incUpd >= cur.updatedTs) cur.updatedTs = incUpd;
            if (item.kind && item.kind !== 'UNKNOWN') cur.kind = String(item.kind);
            if (item.promptHead !== undefined && item.promptHead !== null) {
              const ph = String(item.promptHead).slice(0, 200);
              if (ph || !cur.promptHead) cur.promptHead = ph;
            }
            cur.steps = steps;
            cur.stepCount = Math.max(Number(item.stepCount || 0), steps.length);
            cur.lastStep = String(item.lastStep || (steps.length ? steps[steps.length - 1].title : '')).slice(0, 160);
            cur.respFull = String(item.respFull || '').slice(-MAX_HISTORY_RESP_CHARS);
            cur.respTail = String(item.respTail || '').slice(0, 500);
            if (Array.isArray(item.zipNames)) {
              cur.zipNames = item.zipNames.slice(0, 6).map(String);
            }
          } else {
            const incTs = Number(item.ts || 0);
            if (incTs > 0 && (cur.ts <= 0 || incTs < cur.ts)) cur.ts = incTs;
            const incUpd = Number(item.updatedTs || incTs);
            if (incUpd >= cur.updatedTs) {
              cur.updatedTs = incUpd;
              if (item.kind && item.kind !== 'UNKNOWN') cur.kind = String(item.kind);
            }
            if (item.promptHead && !cur.promptHead) cur.promptHead = String(item.promptHead).slice(0, 200);
            if (steps.length >= cur.steps.length && steps.length > 0) cur.steps = steps;
            cur.stepCount = Math.max(Number(cur.stepCount || 0), Number(item.stepCount || 0), cur.steps.length);
            if (item.lastStep && (incUpd >= cur.updatedTs || !cur.lastStep)) cur.lastStep = String(item.lastStep).slice(0, 160);
            const incFull = String(item.respFull || '');
            if (incFull.length >= (cur.respFull || '').length && incFull) cur.respFull = incFull.slice(-MAX_HISTORY_RESP_CHARS);
            const incTail = String(item.respTail || '');
            if (incTail && (incTail.length >= (cur.respTail || '').length || incUpd >= cur.updatedTs)) cur.respTail = incTail.slice(0, 500);
            if (Array.isArray(item.zipNames) && item.zipNames.length) {
              cur.zipNames = [...new Set([...(cur.zipNames || []), ...item.zipNames.map(String)])].slice(0, 6);
            }
          }
        } else if (item.type === 'action') {
          const tsI = Number(item.ts || Math.floor(Date.now() / 1000));
          const act = String(item.action || 'action');
          const actor = String(item.actor || 'system');
          const summ = String(item.summary || act).slice(0, 240);
          const eid = String(item.id || `act:${tsI}:${act}:${summ.slice(0, 24)}`);
          const fp = `${Math.floor(tsI / 5)}|${act}|${actor}|${summ}`;
          if (byActId.has(eid)) continue;
          if (actFp.has(fp)) {
            const prevEv = byActId.get(actFp.get(fp));
            if (prevEv && item.detail && !prevEv.detail) prevEv.detail = String(item.detail).slice(0, 1200);
            continue;
          }
          const ev = { id: eid, type: 'action', ts: tsI, action: act, actor, summary: summ };
          if (item.detail) ev.detail = String(item.detail).slice(0, 1200);
          if (item.meta && typeof item.meta === 'object') ev.meta = item.meta;
          byActId.set(eid, ev);
          actFp.set(fp, eid);
        }
      }
    };

    ingest(existing, false);
    ingest(incoming, authoritative);

    const combined = [...byTurn.values(), ...byActId.values()];
    combined.sort((a, b) => {
      const dt = Number(a.ts || 0) - Number(b.ts || 0);
      if (dt !== 0) return dt;
      const ra = a.type === 'turn' ? 0 : 1;
      const rb = b.type === 'turn' ? 0 : 1;
      if (ra !== rb) return ra - rb;
      return String(a.id || '').localeCompare(String(b.id || ''));
    });
    return combined.length > MAX_HISTORY_ITEMS ? combined.slice(-MAX_HISTORY_ITEMS) : combined;
  }

  function archiveCurrentTurn(sess) {
    if (!sess) return [];
    const snap = makeTurnHistoryEntry(sess);
    sess.history = mergeWorkerHistory(sess.history, snap ? [snap] : []);
    return sess.history;
  }

  function recordSessionAction(sess, { action, actor = 'panel', summary, detail = '', ts = null, id = null, meta = null }) {
    if (!sess) return null;
    archiveCurrentTurn(sess);
    const tsI = ts ? Number(ts) : Math.floor(Date.now() / 1000);
    const act = String(action || 'action');
    const summ = String(summary || act).slice(0, 240);
    const ev = {
      id: id ? String(id) : `act:${tsI}:${act}:${Math.random().toString(36).slice(2, 8)}`,
      type: 'action',
      ts: tsI,
      action: act,
      actor: String(actor || 'panel'),
      summary: summ,
    };
    if (detail) ev.detail = String(detail).slice(0, 1200);
    if (meta && typeof meta === 'object') ev.meta = meta;
    sess.history = mergeWorkerHistory(sess.history, [ev]);
    return ev;
  }

  function persistState() {
    try {
      const slimSessions = {};
      for (const [k, s] of Object.entries(state.sessions)) {
        const slimHistory = Array.isArray(s.history)
          ? s.history.slice(-MAX_HISTORY_ITEMS).map((h) =>
              h && h.type === 'turn'
                ? {
                    ...h,
                    respFull: String(h.respFull || '').slice(-2000),
                    steps: Array.isArray(h.steps) ? h.steps : [],
                  }
                : h
            )
          : [];
        slimSessions[k] = {
          acct: s.acct,
          convId: s.convId || null,
          name: s.name,
          project: s.convId ? (s.project || null) : null,
          title: s.title,
          kind: s.kind,
          candState: s.candState,
          respId: s.respId,
          promptHead: String(s.promptHead || '').slice(0, 200),
          stepCount: s.stepCount,
          lastStep: s.lastStep,
          steps: Array.isArray(s.steps) ? s.steps : [],
          respTail: s.respTail,
          dlUrls: s.dlUrls,
          zipNames: s.zipNames,
          tsSec: s.tsSec,
          lastChangeTs: s.lastChangeTs,
          firstSeenTs: s.firstSeenTs,
          lastPollTs: s.lastPollTs,
          ackedRespId: s.ackedRespId,
          draining: !!s.draining,
          history: slimHistory,
        };
      }
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          accounts: state.accounts,
          sessions: slimSessions,
          retiredSessions: state.retiredSessions,
          resources: state.resources,
          settings: {
            quotaIntervalSec: state.settings.quotaIntervalSec,
            pollIntervalSec: state.settings.pollIntervalSec,
            spacingMs: state.settings.spacingMs,
            zombieMins: state.settings.zombieMins,
            zeroStepZombieMins: state.settings.zeroStepZombieMins,
          },
          lastQuotaPollTs: state.lastQuotaPollTs,
          lastSessionPollTs: state.lastSessionPollTs,
        })
      );
    } catch (_) {}
  }

  function addLog(level, msg) {
    const ts = new Date().toLocaleTimeString('en-US', { hour12: false });
    state.logs.unshift({ ts, level, msg });
    if (state.logs.length > 150) state.logs.length = 150;
    renderLogs();
  }

  function acctSessions(acct) {
    return Object.values(state.sessions).filter((s) => Number(s.acct) === Number(acct));
  }

  function ensureTargetWorkers(acct) {
    const a = state.accounts[acct];
    if (!a) return 0;
    if (a.isDasher) {
      a.targetWorkers = 0;
      return 0;
    }
    if (typeof a.targetWorkers !== 'number' || !Number.isFinite(a.targetWorkers)) {
      a.targetWorkers = acctSessions(acct).length;
    }
    return a.targetWorkers;
  }

  function isReadyToRetire(s) {
    // Only retire once worker reached FREE / Done+DL / already-downloaded IDLE
    return s.kind === 'FREE' || s.kind === 'DONE+DL' || s.kind === 'IDLE';
  }

  // Reconciles tracked sessions for `acct` against `targetWorkers`:
  // - Never drops a WORKING/APPROVAL/RESUME/ZOMBIE worker immediately.
  // - Marks excess active workers `draining = true` and retires them automatically
  //   the moment they transition to DONE+DL (or downloaded IDLE).
  function reconcileAccountPool(acct) {
    const a = state.accounts[acct];
    if (!a || a.isDasher) return;
    const target = ensureTargetWorkers(acct);
    let list = acctSessions(acct);

    // 1. If we have excess workers, retire finished (IDLE / DONE+DL) ones first
    if (list.length > target) {
      const retireCandidates = list
        .filter(isReadyToRetire)
        .sort((x, y) => {
          // Prefer already-draining, then IDLE (downloaded), then DONE+DL
          const dx = (x.draining ? 0 : 1) * 10 + (x.kind === 'IDLE' ? 0 : 1);
          const dy = (y.draining ? 0 : 1) * 10 + (y.kind === 'IDLE' ? 0 : 1);
          return dx - dy;
        });
      for (const s of retireCandidates) {
        if (list.length <= target) break;
        const key = `${s.acct}:${s.convId}`;
        delete state.sessions[key];
        (state.retiredSessions[acct] ||= []).unshift({
          acct: s.acct,
          convId: s.convId,
          name: s.name,
          title: s.title || '',
          ackedRespId: s.ackedRespId || s.respId || null,
        });
        if (state.retiredSessions[acct].length > 20) state.retiredSessions[acct].length = 20;
        addLog('info', `Retired worker ${s.name} (u/${acct}) after reaching ${s.kind} (pool ${list.length - 1}/${target}).`);
        list = acctSessions(acct);
      }
    }

    // 2. Mark remaining excess active workers as `draining` (or clear `draining` if target grew back!)
    const excess = Math.max(0, list.length - target);
    const active = list
      .filter((s) => !isReadyToRetire(s))
      .sort((x, y) => (y.draining ? 1 : 0) - (x.draining ? 1 : 0) || (x.stepCount || 0) - (y.stepCount || 0));
    let marked = 0;
    for (const s of list) {
      if (isReadyToRetire(s)) s.draining = false;
    }
    for (const s of active) {
      if (marked < excess) {
        s.draining = true;
        marked++;
      } else {
        s.draining = false;
      }
    }
    persistState();
  }

  const MAX_WORKERS_PER_ACCOUNT = 15; // Google hard server limit: 15 concurrent running tasks per account

  function addWorkerForAccount(acct) {
    if (state.identityMode) { addLog('warn', 'Use the local Fleet CLI to create identity-bound workers.'); return; }
    const a = state.accounts[acct];
    if (!a || a.isDasher) return;
    const prevTarget = ensureTargetWorkers(acct);
    if (prevTarget >= MAX_WORKERS_PER_ACCOUNT) {
      addLog('warn', `u/${acct} is already at the hard limit of ${MAX_WORKERS_PER_ACCOUNT} workers per account.`);
      renderAll();
      return;
    }
    a.targetWorkers = prevTarget + 1;

    // Case 1: If a worker is currently draining on this account, simply un-drain it!
    const drainingList = acctSessions(acct).filter((s) => s.draining);
    if (drainingList.length > 0) {
      drainingList[0].draining = false;
      reconcileAccountPool(acct);
      addLog('ok', `Canceled drain on ${drainingList[0].name} (u/${acct}) -> target ${a.targetWorkers} workers.`);
      renderAll();
      return;
    }

    // Case 2: Re-activate a previously retired idle worker slot on this account if available
    const retired = state.retiredSessions[acct];
    if (Array.isArray(retired) && retired.length > 0) {
      const rec = retired.shift();
      const key = `${rec.acct}:${rec.convId}`;
      if (!state.sessions[key]) {
        state.sessions[key] = {
          acct: rec.acct,
          convId: rec.convId,
          name: rec.name,
          title: rec.title || '',
          kind: 'IDLE',
          candState: [2],
          respId: rec.ackedRespId || null,
          stepCount: 0,
          lastStep: '',
          steps: [],
          respTail: '',
          respFull: '',
          dlUrls: [],
          zipNames: [],
          tsSec: null,
          lastChangeTs: Math.floor(Date.now() / 1000),
          firstSeenTs: Math.floor(Date.now() / 1000),
          lastPollTs: 0,
          ackedRespId: rec.ackedRespId || null,
          draining: false,
        };
        persistState();
        addLog('ok', `Restored provisioned worker ${rec.name} on u/${acct} (target ${a.targetWorkers}).`);
        renderAll();
        pollAllSessions(key);
        return;
      }
    }

    // Case 3: Add a clean unnamed FREE worker slot immediately (ready for any agy instance to claim & launch a # Project session)
    const existingNames = new Set(acctSessions(acct).map((s) => s.name));
    let idx = 2;
    let label = `u${acct}`;
    while (existingNames.has(label)) {
      label = `u${acct}_${idx}`;
      idx++;
    }
    const freeKey = slotKeyFor(acct, null, label);
    const nowSec = Math.floor(Date.now() / 1000);
    state.sessions[freeKey] = {
      acct,
      convId: null,
      name: label,
      project: null,
      title: '',
      kind: 'FREE',
      candState: null,
      respId: null,
      stepCount: 0,
      lastStep: '',
      steps: [],
      respTail: '',
      respFull: '',
      dlUrls: [],
      zipNames: [],
      tsSec: nowSec,
      lastChangeTs: nowSec,
      firstSeenTs: nowSec,
      lastPollTs: nowSec,
      ackedRespId: null,
      draining: false,
    };
    persistState();
    addLog('ok', `Added unnamed free worker slot ${label} on u/${acct} (target ${a.targetWorkers}).`);
    try { syncCh?.postMessage({ type: 'WORKER_RELEASED', acct, name: label, oldConvId: null }); } catch (_) {}
    renderAll();
  }

  function removeWorkerForAccount(acct) {
    if (state.identityMode) { addLog('warn', 'Use the local Fleet CLI to release identity-bound workers.'); return; }
    const a = state.accounts[acct];
    if (!a || a.isDasher) return;
    const prevTarget = ensureTargetWorkers(acct);
    if (prevTarget <= 0) return;
    a.targetWorkers = prevTarget - 1;
    reconcileAccountPool(acct);
    const cur = acctSessions(acct);
    const drainingCnt = cur.filter((s) => s.draining).length;
    if (drainingCnt > 0) {
      addLog(
        'warn',
        `u/${acct} target lowered to ${a.targetWorkers} (${drainingCnt} active worker${drainingCnt > 1 ? 's' : ''} draining until Done+DL).`
      );
    }
    renderAll();
  }

  // Account XSRF context cache (4h TTL in sessionStorage)
  const acctCtxCache = (() => {
    try {
      const raw = sessionStorage.getItem(XSRF_CACHE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object') return parsed;
      }
    } catch (_) {}
    return {};
  })();

  if (INITIAL_WIZ.at) {
    acctCtxCache[INITIAL_WIZ.acct] = {
      acct: INITIAL_WIZ.acct,
      at: INITIAL_WIZ.at,
      bl: INITIAL_WIZ.bl,
      fsid: INITIAL_WIZ.fsid,
      email: INITIAL_WIZ.email,
      gaiaId: INITIAL_WIZ.gaiaId,
      ts: Date.now(),
    };
    try { sessionStorage.setItem(XSRF_CACHE_KEY, JSON.stringify(acctCtxCache)); } catch (_) {}
  }

  function saveAcctCtxCache() {
    try { sessionStorage.setItem(XSRF_CACHE_KEY, JSON.stringify(acctCtxCache)); } catch (_) {}
  }

  // =========================================================================
  // 5. Fail-Closed Human-in-the-Loop CAPTCHA Gate
  // =========================================================================
  let captchaMonitorTimer = null;

  function triggerCaptchaGate(acct, reason, existingPopup = null) {
    const url = `https://gemini.google.com/u/${acct}/app`;
    state.captchaGate = {
      active: true,
      acct,
      url,
      reason: String(reason || 'CAPTCHA_REQUIRED'),
      sinceTs: Date.now(),
      popupRef: existingPopup || state.captchaGate.popupRef || null,
    };
    state.settings.paused = true;
    addLog('err', `CAPTCHA required on u/${acct} (${reason}) — all polling paused.`);
    renderAll();
    if (state.captchaGate.popupRef && !state.captchaGate.popupRef.closed) {
      startCaptchaPopupWatcher();
    }
  }

  function openCaptchaPopup() {
    const acct = state.captchaGate.acct || 0;
    const url = state.captchaGate.url || `https://gemini.google.com/u/${acct}/app`;
    const w = window.open(url, 'zed_fleet_captcha', 'popup,width=980,height=780');
    if (w) {
      state.captchaGate.popupRef = w;
      try { w.focus(); } catch (_) {}
      startCaptchaPopupWatcher();
    } else {
      addLog('warn', 'Pop-up blocked — open the CAPTCHA URL in a tab, solve it, then click Resume.');
    }
  }

  function startCaptchaPopupWatcher() {
    if (captchaMonitorTimer) window.clearInterval(captchaMonitorTimer);
    captchaMonitorTimer = window.setInterval(() => {
      const w = state.captchaGate.popupRef;
      if (!state.captchaGate.active) {
        window.clearInterval(captchaMonitorTimer);
        captchaMonitorTimer = null;
        return;
      }
      if (!w || w.closed) return;
      try {
        const host = w.location.hostname || '';
        const path = w.location.pathname || '';
        if (host === 'gemini.google.com' && !path.startsWith('/sorry') && w.document.readyState === 'complete') {
          const txt = (w.document.body?.innerText || '').slice(0, 1500);
          if (!/unusual traffic|i'm not a robot|recaptcha/i.test(txt) && w.WIZ_global_data?.SNlM0e) {
            const m = path.match(/^\/u\/(\d+)\//);
            const a = m ? parseInt(m[1], 10) : state.captchaGate.acct;
            acctCtxCache[a] = {
              acct: a,
              at: w.WIZ_global_data.SNlM0e,
              bl: w.WIZ_global_data.cfb2h,
              fsid: w.WIZ_global_data.FdrFJe,
              email: w.WIZ_global_data.oPEP7c || acctCtxCache[a]?.email || null,
              gaiaId: w.WIZ_global_data.W3Yyqf || acctCtxCache[a]?.gaiaId || null,
              ts: Date.now(),
            };
            saveAcctCtxCache();
            addLog('ok', `CAPTCHA cleared on u/${a} — returning to Fleet Panel.`);
            try { w.close(); } catch (_) {}
            clearCaptchaGate();
          }
        }
      } catch (_) {}
    }, 1500);
  }

  function clearCaptchaGate() {
    if (captchaMonitorTimer) {
      window.clearInterval(captchaMonitorTimer);
      captchaMonitorTimer = null;
    }
    state.captchaGate.active = false;
    state.captchaGate.popupRef = null;
    state.settings.paused = false;
    addLog('ok', 'CAPTCHA cleared — polling resumed.');
    renderAll();
  }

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

  // =========================================================================
  // 6. Same-Origin Gemini Backend RPC Layer
  // =========================================================================
  async function ensureAcctCtx(acct, forceRefresh = false) {
    if (state.captchaGate.active) throw new Error('CAPTCHA_GATE_ACTIVE');
    const cached = acctCtxCache[acct];
    if (!forceRefresh && cached?.at && (!cached.ts || Date.now() - cached.ts < XSRF_TTL_MS)) {
      if (state.accounts[acct] && cached.email && !state.accounts[acct].email) {
        state.accounts[acct].email = cached.email;
      }
      return cached;
    }
    const resp = await fetch(`/u/${acct}/app`, {
      credentials: 'include',
      redirect: 'manual',
      signal: AbortSignal.timeout(12000),
    });
    if (resp.type === 'opaqueredirect') {
      triggerCaptchaGate(acct, 'SORRY_REDIRECT_BOOTSTRAP');
      throw new Error('SORRY_REDIRECT');
    }
    if (resp.status === 429) {
      triggerCaptchaGate(acct, 'HTTP_429_BOOTSTRAP');
      throw new Error('HTTP_429');
    }
    const html = await resp.text();
    const mAt = html.match(/"SNlM0e":"([^"]+)"/) || html.match(/"([A-Za-z0-9_-]{20,}:\d{13})"/);
    const mBl = html.match(/"cfb2h":"([^"]+)"/) || html.match(/"(boq_(?:assistant-bard-web-server|gemini-web-uiserver)_[^"]+)"/);
    const mSid = html.match(/"FdrFJe":"([^"]+)"/) || html.match(/"(-?\d{16,20})"/);
    const mEmail = html.match(/"oPEP7c":"([^"]+)"/) || html.match(/"([^"\s@<>]+@[^"\s@<>]+\.[^"\s@<>]+)"/);
    const mGaia = html.match(/"W3Yyqf":"([^"]+)"/) || html.match(/"(\d{18,22})"/);
    const ctx = {
      acct,
      at: mAt ? mAt[1] : null,
      bl: mBl ? mBl[1] : INITIAL_WIZ.bl || null,
      fsid: mSid ? mSid[1] : null,
      email: mEmail ? mEmail[1] : null,
      gaiaId: mGaia ? mGaia[1] : null,
      ts: Date.now(),
    };
    if (ctx.at) {
      acctCtxCache[acct] = ctx;
      saveAcctCtxCache();
      if (state.accounts[acct]) {
        if (ctx.email) state.accounts[acct].email = ctx.email;
        if (ctx.gaiaId) state.accounts[acct].gaiaId = ctx.gaiaId;
      }
    }
    return ctx;
  }

  async function batchRpc(acct, rpcid, innerArr, sourcePath) {
    if (state.captchaGate.active) throw new Error('CAPTCHA_GATE_ACTIVE');
    let ctx = await ensureAcctCtx(acct, false);
    if (!ctx?.at) return { status: 0, err: 'no_xsrf_token', parsed: null };
    const runOnce = async (c) => {
      const sp = sourcePath || `/u/${acct}/app`;
      const url =
        `/u/${acct}/_/BardChatUi/data/batchexecute` +
        `?rpcids=${encodeURIComponent(rpcid)}` +
        `&source-path=${encodeURIComponent(sp)}` +
        `&bl=${encodeURIComponent(c.bl || '')}` +
        `&f.sid=${encodeURIComponent(c.fsid || '')}` +
        `&hl=en&_reqid=${Math.floor(100000 + Math.random() * 800000)}&rt=c`;
      const freq = JSON.stringify([[[rpcid, JSON.stringify(innerArr), null, 'generic']]]);
      const body = `f.req=${encodeURIComponent(freq)}&at=${encodeURIComponent(c.at)}&`;
      const resp = await fetch(url, {
        method: 'POST',
        credentials: 'include',
        redirect: 'manual',
        headers: { 'content-type': 'application/x-www-form-urlencoded;charset=UTF-8' },
        body,
        signal: AbortSignal.timeout(12000),
      });
      if (resp.type === 'opaqueredirect') {
        triggerCaptchaGate(acct, `SORRY_REDIRECT_${rpcid}`);
        throw new Error('SORRY_REDIRECT');
      }
      if (resp.status === 429) {
        triggerCaptchaGate(acct, `HTTP_429_${rpcid}`);
        throw new Error('HTTP_429');
      }
      return { status: resp.status, text: await resp.text() };
    };
    let res = await runOnce(ctx);
    if (res.status === 400 || res.status === 401 || res.status === 403) {
      ctx = await ensureAcctCtx(acct, true);
      if (ctx?.at) res = await runOnce(ctx);
    }
    let parsed = null;
    for (const line of res.text.split('\n')) {
      if (line.startsWith('[[')) {
        try {
          for (const entry of JSON.parse(line)) {
            if (Array.isArray(entry) && entry[0] === 'wrb.fr' && entry[1] === rpcid && typeof entry[2] === 'string') {
              parsed = JSON.parse(entry[2]);
            }
          }
        } catch (_) {}
      }
    }
    return { status: res.status, parsed, err: res.status >= 400 ? `http_${res.status}` : null };
  }

  async function fetchAccountUsage(acct) {
    if (state.captchaGate.active) throw new Error('CAPTCHA_GATE_ACTIVE');
    const doFetch = async (sig) => {
      const qs = new URLSearchParams({
        query_signature: sig,
        variables: USAGE_QUERY_VARS,
      });
      return await fetch(
        `/u/${acct}/_/BardChatUi/graphql/schemas/GEMINI_WEB_GRAPHQL/executeQuery?${qs}`,
        {
          method: 'GET',
          credentials: 'same-origin',
          redirect: 'manual',
          headers: { Accept: 'application/json' },
          signal: AbortSignal.timeout(12000),
        }
      );
    };
    const parseUsageObj = (raw) => {
      try {
        const parsed = JSON.parse(raw);
        return Array.isArray(parsed) ? parsed[0] : parsed;
      } catch (_) {
        const m = raw.match(/\{\s*"data"[\s\S]*?"path":\s*\[\]\s*\}/);
        if (m) {
          try { return JSON.parse(m[0]); } catch (__) {}
        }
        return null;
      }
    };
    let resp = await doFetch(USAGE_QUERY_SIG);
    if (resp.type === 'opaqueredirect') {
      triggerCaptchaGate(acct, 'SORRY_REDIRECT_USAGE_GQL');
      throw new Error('SORRY_REDIRECT');
    }
    if (resp.status === 429) {
      triggerCaptchaGate(acct, 'HTTP_429_USAGE_GQL');
      throw new Error('HTTP_429');
    }
    let text = await resp.text();
    let firstObj = parseUsageObj(text);
    if (!resp.ok || !firstObj?.data?.viewer) {
      const nextSig = await discoverLiveUsageQuerySig();
      if (nextSig) {
        resp = await doFetch(nextSig);
        text = await resp.text();
        firstObj = parseUsageObj(text);
      }
    }
    const viewer = firstObj?.data?.viewer || null;
    const usage = viewer?.if_can_see_usage_limits?.rpcs?.getUsageInfo || null;
    const attrs = viewer?.status?.accountAttributes || null;
    const tier = usage?.subscriptionTier || null;
    const pools = Array.isArray(usage?.pools) ? usage.pools : [];
    const byType = {};
    for (const p of pools) {
      if (p?.poolType) {
        byType[p.poolType] = {
          percentageUsed: p.percentageUsed,
          remainingCredits: p.remainingCredits,
          windowRefreshesAt: p.gxu?.windowRefreshesAt || null,
        };
      }
    }
    let planLabel = 'Standard';
    if (tier === 'TIER2' || attrs?.isTier2ConsumerAccount) planLabel = 'AI Ultra';
    else if (tier === 'TIER1' || attrs?.isTier1ConsumerAccount) planLabel = 'AI Pro';
    else if (attrs?.isTierNeonConsumerAccount) planLabel = 'AI Plus';
    else if (attrs?.isDasherAccount) planLabel = 'Workspace';
    else if (tier) planLabel = tier;

    // Immutable account fingerprint (never include mutable remainingCredits, which
    // shifts mid-scan as active workers burn quota and breaks /u/9+ fallback detection).
    const fp = [
      tier || '',
      attrs?.isDasherAccount ? 'D' : 'C',
      byType.GXU_WEEKLY?.windowRefreshesAt || '',
      byType.GXU_FIVE_HOURLY?.windowRefreshesAt || '',
    ].join('|');

    return {
      acct,
      http: resp.status,
      tier,
      planLabel,
      isDasher: !!attrs?.isDasherAccount,
      hasPools: pools.length > 0,
      pools: byType,
      fingerprint: fp,
      err: firstObj?.errors?.[0]?.message || (resp.status >= 400 ? `http_${resp.status}` : null),
    };
  }

  function applyEnterprisePoll(sess, mapped) {
    const panelKind = String((mapped && mapped.panelKind) || 'IDLE');
    const kind = panelKind === 'WORKING' ? 'WORKING' : panelKind === 'APPROVAL' ? 'APPROVAL' : panelKind === 'ERROR' ? 'ERROR' : 'IDLE';
    sess.surface = 'enterprise';
    sess.kind = kind;
    sess.candState = mapped.candState || (kind === 'WORKING' ? [1] : [2]);
    sess.respId = mapped.respId || sess.respId || null;
    sess.stepCount = Number(mapped.stepCount || 0);
    sess.lastStep = String(mapped.lastStep || '');
    sess.respTail = String(mapped.respTail || '');
    if (mapped.promptHead) sess.promptHead = String(mapped.promptHead).slice(0, 200);
    if (mapped.agentId) sess.agentId = String(mapped.agentId);
    sess.lastPollTs = Math.floor(Date.now() / 1000);
    sess.err = null;
  }

  async function scanEnterpriseQuota() {
    if (state.busy.quotaScan || state.destroyed) return;
    state.busy.quotaScan = true;
    state.busy.currentOp = 'Updating Enterprise quota…';
    renderTopBar();
    try {
      const report = await ZF_ENTERPRISE.quotaReport();
      const acct = Number(report.authuser || 0);
      const prev = state.accounts[acct] || {};
      for (const k of Object.keys(state.accounts)) {
        if (Number(k) !== acct) delete state.accounts[k];
      }
      state.accounts[acct] = {
        acct,
        email: null,
        gaiaId: null,
        surface: 'enterprise',
        tier: null,
        planLabel: 'Enterprise',
        isDasher: false,
        hasPools: false,
        pools: {},
        quotaNote: 'Enterprise · server-enforced quota',
        reasons: Array.isArray(report.reasons) ? report.reasons : [],
        targetWorkers: typeof prev.targetWorkers === 'number' ? prev.targetWorkers : acctSessions(acct).length,
        lastQuotaTs: Date.now(),
        err: report.error || null,
      };
      state.lastQuotaPollTs = Date.now();
      persistState();
      addLog('ok', 'Refreshed Enterprise quota (server-enforced).');
    } catch (e) {
      addLog('err', `Enterprise quota error: ${e}`);
    } finally {
      state.busy.quotaScan = false;
      state.busy.currentOp = '';
      renderAll();
    }
  }

  async function scanAllQuotas(maxProbe = 15) {
    if (state.identityMode) return;
    if (isEnterpriseSurface()) return scanEnterpriseQuota();
    if (state.busy.quotaScan || state.captchaGate.active) return;
    state.busy.quotaScan = true;
    state.busy.currentOp = 'Updating quotas…';
    renderTopBar();
    try {
      const seenPoolFps = new Set();
      const seenGaiaIds = new Set();
      const discovered = [];
      for (let acct = 0; acct <= maxProbe; acct++) {
        if (state.captchaGate.active || state.destroyed) break;
        const res = await fetchAccountUsage(acct);
        const cachedGaia = acctCtxCache[acct]?.gaiaId || state.accounts[acct]?.gaiaId || null;
        if (acct > 0 && res.hasPools && res.fingerprint && seenPoolFps.has(res.fingerprint)) break;
        if (acct > 0 && cachedGaia && seenGaiaIds.has(cachedGaia)) break;
        if (acct > 0 && res.http >= 400 && !res.tier && !res.isDasher) break;

        // First time encountering an unknown high account slot without cached gaiaId/sessions:
        // verify /u/<acct>/app does not 302-redirect back to /u/0/app (which Google does for
        // out-of-range /u/9..15 indices). Never trigger CAPTCHA gate on a non-existent slot.
        if (acct > 0 && !cachedGaia && !state.accounts[acct] && acctSessions(acct).length === 0) {
          try {
            const chk = await fetch(`/u/${acct}/app`, { credentials: 'include', redirect: 'manual' });
            if (chk.type === 'opaqueredirect' || chk.status >= 300) break;
          } catch (_) {}
        }

        if (res.hasPools && res.fingerprint) seenPoolFps.add(res.fingerprint);
        if (cachedGaia) seenGaiaIds.add(cachedGaia);

        const prev = state.accounts[acct] || {};
        state.accounts[acct] = {
          acct,
          email: acctCtxCache[acct]?.email || prev.email || null,
          gaiaId: acctCtxCache[acct]?.gaiaId || prev.gaiaId || null,
          tier: res.tier,
          planLabel: res.planLabel,
          isDasher: res.isDasher,
          hasPools: res.hasPools,
          pools: res.pools,
          targetWorkers:
            typeof prev.targetWorkers === 'number'
              ? prev.targetWorkers
              : res.isDasher
              ? 0
              : acctSessions(acct).length,
          lastQuotaTs: Date.now(),
          err: res.err,
        };
        discovered.push(acct);
        renderAccounts();
        await sleep(450);
      }
      const maxAcct = discovered.length ? Math.max(...discovered) : -1;
      for (const k of Object.keys(state.accounts)) {
        if (Number(k) > maxAcct) delete state.accounts[k];
      }
      state.lastQuotaPollTs = Date.now();
      persistState();
      addLog('ok', `Refreshed quotas for ${discovered.length} accounts.`);
    } catch (e) {
      if (!/CAPTCHA|SORRY|429/.test(String(e))) addLog('err', `Quota poll error: ${e}`);
    } finally {
      state.busy.quotaScan = false;
      state.busy.currentOp = '';
      renderAll();
    }
  }

  function updateSessionFromTurn(sess, rpcRes) {
    const now = Math.floor(Date.now() / 1000);
    const t = rpcRes.parsed?.[0]?.[0];
    if (!t) {
      // Newly provisioned chats get their URL /u/<k>/app/<convId> seconds before the first
      // turn is committed to hNvQHb read-back storage. Don't flash ERROR: no_turn during warmup.
      const isFreshNoTurn = !rpcRes.err && !sess.respId && now - (sess.firstSeenTs || 0) < 120;
      if (isFreshNoTurn) {
        sess.err = null;
        sess.kind = 'IDLE';
        sess.lastStep = 'Initializing new worker…';
        sess.lastPollTs = now;
        return;
      }
      sess._noTurnStreak = (sess._noTurnStreak || 0) + 1;
      if (!rpcRes.err && sess.respId && sess._noTurnStreak < 2) {
        sess.lastPollTs = now;
        return;
      }
      sess.err = rpcRes.err || 'no_turn';
      sess.kind = 'ERROR';
      sess.lastPollTs = now;
      return;
    }
    sess._noTurnStreak = 0;
    const cand = t?.[3]?.[0]?.[0];
    const respId = t?.[0]?.[1] || null;
    const candState = cand?.[8] || null;
    const promptHead = String(t?.[2]?.[0]?.[0] || '').slice(0, 160);
    const detectedProj = extractProjectFromText(promptHead);
    if (detectedProj && !sess.project) sess.project = detectedProj;
    const respText = String(cand?.[1]?.[0] || '');
    const rawSteps = Array.isArray(cand?.[37]?.[1]) ? cand[37][1] : [];
    const steps = rawSteps.map((st, idx) => ({
      idx: idx + 1,
      title: String(st?.[6] || st?.[0]?.[0] || '').trim(),
    }));
    const stepCount = steps.length;
    const lastStep = stepCount > 0 ? steps[stepCount - 1].title : '';
    const rawTurn = JSON.stringify(t);
    const dlUrls = [
      ...new Set(rawTurn.match(/https:\/\/contribution\.usercontent\.google\.com\/download[^"\\]+/g) || []),
    ].map((u) => u.replace(/\\u003d/g, '=').replace(/\\u0026/g, '&'));
    const zipNames = [
      ...new Set(rawTurn.match(/[A-Za-z0-9._-]+\.zip/g) || []),
    ].filter((z) => !z.startsWith('u003d'));
    const tsSec = Array.isArray(t?.[4]) ? t[4][0] : sess.tsSec || null;
    const respTail = respText.slice(-300).replace(/\s+/g, ' ').trim();

    const changed =
      sess.respId !== respId ||
      sess.stepCount !== stepCount ||
      sess.lastStep !== lastStep ||
      JSON.stringify(sess.candState) !== JSON.stringify(candState);

    // Archive the outgoing turn BEFORE switching respId so resume/re-prompt never wipes prior steps or output!
    if (sess.respId && respId && sess.respId !== respId) {
      archiveCurrentTurn(sess);
    }

    if (sess.respId !== respId) sess.firstSeenTs = now;
    if (changed || !sess.lastChangeTs) sess.lastChangeTs = now;

    const silentSecs = now - sess.lastChangeTs;
    const isAcked = Boolean(respId && sess.ackedRespId === respId);
    const sameResp = Boolean(respId && sess.respId && String(sess.respId) === String(respId));
    // Never drop pending un-acked download URLs on a partial/truncated poll for the same respId!
    const effDlUrls =
      dlUrls.length > 0
        ? dlUrls
        : (sameResp && !isAcked && Array.isArray(sess.dlUrls) && sess.dlUrls.length > 0 ? sess.dlUrls.slice() : []);
    const effZipNames =
      zipNames.length > 0
        ? zipNames.slice(0, 6)
        : (sameResp && Array.isArray(sess.zipNames) && sess.zipNames.length > 0 ? sess.zipNames.slice(0, 6) : []);
    const hasDl = effDlUrls.length > 0;
    const wantsApproval = !hasDl && APPROVAL_TAIL_RE.test(respTail);
    const wantsResume =
      !hasDl && !wantsApproval && (RESUME_TAIL_RE.test(respTail) || RESUME_TAIL_RE.test(lastStep));

    let kind = 'UNKNOWN';
    if (candState && candState[0] === 2) {
      sess._unknownStreak = 0;
      if (hasDl && !isAcked) kind = 'DONE+DL';
      else if (wantsApproval) kind = 'APPROVAL';
      else if (wantsResume) kind = 'RESUME';
      else kind = 'IDLE';
    } else if (candState && candState[0] === 1) {
      sess._unknownStreak = 0;
      const thresh = (stepCount === 0 ? state.settings.zeroStepZombieMins : state.settings.zombieMins) * 60;
      kind = silentSecs >= thresh ? 'ZOMBIE' : 'WORKING';
    } else {
      // Never wipe a known WORKING/IDLE state to UNKNOWN on a single transient response glitch
      sess._unknownStreak = (sess._unknownStreak || 0) + 1;
      kind = (sess.kind && sess.kind !== 'UNKNOWN' && sess._unknownStreak < 3) ? sess.kind : 'UNKNOWN';
    }

    sess.respId = respId;
    if (sameResp) {
      if (promptHead) sess.promptHead = promptHead;
    } else {
      sess.promptHead = promptHead;
    }
    sess.candState = candState;
    sess.stepCount = stepCount;
    sess.lastStep = lastStep;
    sess.steps = steps;
    sess.respTail = respTail;
    sess.respFull = respText.slice(-10000);
    sess.dlUrls = effDlUrls;
    sess.zipNames = effZipNames;
    sess.tsSec = tsSec;
    sess.lastPollTs = now;
    sess.err = null;
    sess.kind = kind;
    const curTurn = makeTurnHistoryEntry(sess);
    sess.history = mergeWorkerHistory(sess.history, curTurn ? [curTurn] : [], { authoritative: true });
  }

  async function fetchSessionFullHistory(key, maxTurns = 20) {
    if (state.identityMode) return;
    const s = state.sessions[key];
    if (!s || !s.convId || s.kind === 'FREE' || state.captchaGate.active || state.destroyed) return;
    if (s.surface === 'enterprise' || (isEnterpriseSurface() && s.surface !== 'consumer' && /^\d+$/.test(String(s.convId)))) {
      try {
        const got = await ZF_ENTERPRISE.getTask({ taskId: String(s.convId), agentId: s.agentId || '' });
        if (got && got.ok && got.mapped) applyEnterprisePoll(s, got.mapped);
      } catch (_) {}
      return;
    }
    try {
      const r = await batchRpc(
        s.acct,
        'hNvQHb',
        [`c_${s.convId}`, maxTurns, null, 1, [0], [4], null, 1],
        `/u/${s.acct}/app/${s.convId}`
      );
      const turns = Array.isArray(r.parsed?.[0]) ? r.parsed[0] : [];
      if (!turns.length) return;
      const incoming = [];
      for (let i = turns.length - 1; i >= 0; i--) {
        const t = turns[i];
        const cand = t?.[3]?.[0]?.[0];
        const rid = t?.[0]?.[1] || null;
        if (!rid) continue;
        const promptHead = String(t?.[2]?.[0]?.[0] || '').slice(0, 200);
        const respText = String(cand?.[1]?.[0] || '');
        const rawSteps = Array.isArray(cand?.[37]?.[1]) ? cand[37][1] : [];
        const steps = rawSteps.map((st, idx) => ({
          idx: idx + 1,
          title: String(st?.[6] || st?.[0]?.[0] || '').trim(),
        }));
        const rawTurn = JSON.stringify(t);
        const zipNames = [...new Set(rawTurn.match(/[A-Za-z0-9._-]+\.zip/g) || [])]
          .filter((z) => !z.startsWith('u003d'))
          .slice(0, 6);
        const tsSec = Array.isArray(t?.[4]) ? Number(t[4][0]) : 0;
        const cs = cand?.[8] || null;
        const respTail = respText.slice(-300).replace(/\s+/g, ' ').trim();
        let tKind = cs && cs[0] === 1 ? 'WORKING' : cs && cs[0] === 2 ? 'DONE' : 'UNKNOWN';
        if (cs && cs[0] === 2) {
          if (zipNames.length > 0 && /contribution\.usercontent\.google\.com\/download/.test(rawTurn)) tKind = 'DONE+DL';
          else if (APPROVAL_TAIL_RE.test(respTail)) tKind = 'APPROVAL';
          else if (RESUME_TAIL_RE.test(respTail)) tKind = 'RESUME';
        }
        incoming.push({
          id: `turn:${rid}`,
          type: 'turn',
          ts: tsSec || Math.floor(Date.now() / 1000) - i * 60,
          updatedTs: tsSec || Math.floor(Date.now() / 1000),
          respId: String(rid),
          kind: tKind,
          promptHead,
          stepCount: steps.length,
          lastStep: steps.length ? steps[steps.length - 1].title : '',
          steps,
          respTail,
          respFull: respText.slice(-MAX_HISTORY_RESP_CHARS),
          zipNames,
        });
      }
      if (incoming.length) {
        s.history = mergeWorkerHistory(s.history, incoming, { authoritative: true });
        persistState();
        if (state.drawerKey === key) renderModals();
      }
    } catch (_) {}
  }

  async function pollAllSessions(singleKey = null, opts = null) {
    if (state.identityMode) return;
    const force = Boolean(opts && opts.force);
    if (state.captchaGate.active || state.destroyed) return;
    if (!singleKey && state.busy.sessionPoll) return;
    if (!singleKey) state.busy.sessionPoll = true;
    state.busy.currentOp = singleKey ? `Polling ${singleKey}…` : 'Syncing worker statuses…';
    renderTopBar();
    try {
      let targets;
      if (singleKey) {
        const s = state.sessions[singleKey];
        targets = (s && s.convId && s.kind !== 'FREE') ? [s] : [];
      } else {
        const nowSec = Math.floor(Date.now() / 1000);
        const byAcct = {};
        for (const s of Object.values(state.sessions)) {
          if (!s.convId || s.kind === 'FREE') continue;
          // Skip sessions freshly pushed by the backend watcher (< 35s ago) unless force-refreshing
          if (!force && s.kind !== 'UNKNOWN' && s.lastPollTs && (nowSec - s.lastPollTs) < 35) continue;
          (byAcct[s.acct] ||= []).push(s);
        }
        targets = [];
        const accts = Object.keys(byAcct).map(Number).sort((a, b) => a - b);
        let idx = 0;
        while (true) {
          let any = false;
          for (const a of accts) {
            if (idx < byAcct[a].length) {
              targets.push(byAcct[a][idx]);
              any = true;
            }
          }
          if (!any) break;
          idx++;
        }
      }

      const newlyApprovals = [];
      const touchedAccts = new Set();
      for (let i = 0; i < targets.length; i++) {
        if (state.captchaGate.active || state.destroyed) break;
        const s = targets[i];
        const legacyKey = `${s.acct}:${s.convId}`;
        const key = s.storageKey || (s.surface === 'enterprise' ? `ent:${s.acct}:${s.convId}` : legacyKey);
        if (!state.sessions[key] && !state.sessions[legacyKey]) continue;
        try {
          const enterpriseSession = s.surface === 'enterprise' || (isEnterpriseSurface() && s.surface !== 'consumer' && /^\d+$/.test(String(s.convId || '')));
          if (enterpriseSession) {
            const got = await ZF_ENTERPRISE.getTask({ taskId: String(s.convId), agentId: s.agentId || '' });
            const prevKind = s.kind;
            if (!(got && got.ok && got.mapped)) throw new Error((got && got.error) || 'enterprise_poll_failed');
            applyEnterprisePoll(s, got.mapped);
            touchedAccts.add(s.acct);
            if (s.kind === 'APPROVAL') newlyApprovals.push(s);
            if (prevKind !== s.kind && prevKind !== 'UNKNOWN') {
              addLog(s.kind === 'ERROR' || s.kind === 'APPROVAL' ? 'warn' : 'info', `${s.name} (Enterprise u/${s.acct}): ${prevKind} -> ${s.kind}`);
            }
          } else {
          const r = await batchRpc(
            s.acct,
            'hNvQHb',
            [`c_${s.convId}`, 1, null, 1, [0], [4], null, 1],
            `/u/${s.acct}/app/${s.convId}`
          );
          const prevKind = s.kind;
          updateSessionFromTurn(s, r);
          touchedAccts.add(s.acct);
          if (s.kind === 'APPROVAL') {
            newlyApprovals.push(s);
          }
          if (prevKind !== s.kind && prevKind !== 'UNKNOWN') {
            addLog(
              s.kind === 'DONE+DL' ? 'ok' : s.kind === 'ZOMBIE' || s.kind === 'APPROVAL' ? 'warn' : 'info',
              `${s.name} (u/${s.acct}): ${prevKind} -> ${s.kind}${s.lastStep ? ' · ' + s.lastStep.slice(0, 65) : ''}`
            );
          }
          }
        } catch (e) {
          if (/CAPTCHA|SORRY|429/.test(String(e))) break;
          s.err = String(e);
          s.kind = 'ERROR';
        }
        if (i % 4 === 3 || i + 1 === targets.length) {
          for (const a of touchedAccts) reconcileAccountPool(a);
          renderSessions();
          renderTopBar();
          renderAccounts();
        }
        if (i + 1 < targets.length) await sleep(state.settings.spacingMs);
      }

      for (const a of touchedAccts) reconcileAccountPool(a);
      if (!singleKey) state.lastSessionPollTs = Date.now();
      persistState();

      for (const s of newlyApprovals) {
        enqueueAction({ type: 'APPROVE', acct: s.acct, convId: s.convId, name: s.name }, false);
      }
    } finally {
      if (!singleKey) state.busy.sessionPoll = false;
      state.busy.currentOp = '';
      renderAll();
    }
  }

  // =========================================================================
  // 7. Legitimate Single-Runner Action Engine
  //    (Provision New Worker + convId Capture, Auto-Approve Confirmation)
  // =========================================================================
  function queryAllDeep(doc, sel) {
    const out = [];
    const walk = (root) => {
      if (!root || !root.querySelectorAll) return;
      for (const node of root.querySelectorAll(sel)) out.push(node);
      for (const node of root.querySelectorAll('*')) {
        if (node.shadowRoot) walk(node.shadowRoot);
      }
    };
    walk(doc);
    return out;
  }

  function cleanBtnText(btn) {
    const clone = btn.cloneNode(true);
    for (const rm of clone.querySelectorAll('mat-icon, [aria-hidden="true"], svg')) rm.remove();
    return (clone.innerText || clone.textContent || '').replace(/\s+/g, ' ').trim();
  }

  function isBtnVisible(btn) {
    const r = btn.getBoundingClientRect();
    return (r.width > 0 || r.height > 0) && !btn.disabled && btn.getAttribute('aria-disabled') !== 'true';
  }

  function dismissBenignDialogsIn(doc) {
    for (const dlg of queryAllDeep(doc, 'mat-dialog-container, [role="dialog"], [role="alertdialog"]')) {
      const dt = (dlg.innerText || '').replace(/\s+/g, ' ');
      const btns = [...dlg.querySelectorAll('button, [role="button"]')];
      if (/hand\s+off\s+tasks\s+to\s+gemini/i.test(dt)) {
        const b = btns.find((x) => isBtnVisible(x) && /no\s+thank\s*you|no\s+thanks|not\s+now|dismiss/i.test(cleanBtnText(x)));
        if (b) b.click();
      } else if (/connect these google apps|google workspace|google drive/i.test(dt)) {
        const b = btns.find((x) => isBtnVisible(x) && /don.?t connect|not now|no\s+thank(?:s|\s+you)|cancel/i.test(cleanBtnText(x)));
        if (b) b.click();
      } else if (/time for a break|try a short break|get the most out of gemini/i.test(dt)) {
        const b = btns.find((x) => isBtnVisible(x) && /got it|dismiss|close|ok/i.test(cleanBtnText(x)));
        if (b) b.click();
      }
    }
  }

  async function waitRunnerReady(win, acct, targetPathPrefix, timeoutMs = 28000) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      if (win.closed) return { ok: false, error: 'runner_closed' };
      try {
        const host = win.location.hostname;
        const path = win.location.pathname;
        if (host.includes('google.com') && path.startsWith('/sorry')) {
          triggerCaptchaGate(acct, 'RUNNER_SORRY_PAGE', win);
          return { ok: false, captcha: true };
        }
        if (host === 'gemini.google.com' && win.document.readyState === 'complete') {
          const txt = (win.document.body?.innerText || '').slice(0, 2000);
          if (/unusual traffic from your computer network|i'm not a robot/i.test(txt)) {
            triggerCaptchaGate(acct, 'RUNNER_CAPTCHA_BODY', win);
            return { ok: false, captcha: true };
          }
          const ed = queryAllDeep(win.document, 'div[contenteditable="true"], rich-textarea .ql-editor, textarea').find(
            isBtnVisible
          );
          if (win.WIZ_global_data?.SNlM0e && ed && path.startsWith(targetPathPrefix)) {
            acctCtxCache[acct] = {
              acct,
              at: win.WIZ_global_data.SNlM0e,
              bl: win.WIZ_global_data.cfb2h,
              fsid: win.WIZ_global_data.FdrFJe,
              email: win.WIZ_global_data.oPEP7c || acctCtxCache[acct]?.email || null,
              gaiaId: win.WIZ_global_data.W3Yyqf || acctCtxCache[acct]?.gaiaId || null,
              ts: Date.now(),
            };
            saveAcctCtxCache();
            return { ok: true, path };
          }
        }
      } catch (_) {
        if (Date.now() > deadline - 16000) {
          triggerCaptchaGate(acct, 'RUNNER_CROSS_ORIGIN_REDIRECT', win);
          return { ok: false, captcha: true };
        }
      }
      await sleep(700);
    }
    return { ok: false, error: 'runner_ready_timeout' };
  }

  function enqueueAction(action, fromUserGesture = false) {
    if (state.identityMode) { addLog('warn', 'Identity-bound actions must be sent through the local Fleet CLI.'); return; }
    const dup = state.actionQueue.find(
      (a) => a.type === action.type && a.acct === action.acct && (a.convId || '') === (action.convId || '') && action.type !== 'PROVISION_WORKER'
    );
    if (dup) {
      if (fromUserGesture) drainActionQueue(true);
      return;
    }
    state.actionQueue.push({
      id: `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
      createdTs: Date.now(),
      ...action,
    });
    renderTopBar();
    drainActionQueue(fromUserGesture);
  }

  const PANEL_GQL_SIGS = {
    graphqlSubscriptionChatTransportSubscription: '2/TuqDNXXqnYeYeh6SWK6QD+owxLqW6rLKrsaI/YPcUrY=',
    SavedConversationPageQuery: '2/LMLpXt9Plf5XO4SZRSSJyXKABuQmXGIPvCB6K5Bb91E=',
  };
  const panelGqlXsrf = {};
  async function panelGetXsrf(acct, force = false) {
    const c = panelGqlXsrf[acct];
    if (!force && c?.tok && Date.now() - c.ts < 600000) return c.tok;
    const r = await fetch(`/u/${acct}/_/BardChatUi/graphql/xsrfToken`, {
      credentials: 'same-origin',
      redirect: 'manual',
      signal: AbortSignal.timeout(12000),
    });
    if (r.type === 'opaqueredirect') throw new Error('SORRY_REDIRECT');
    const tok = (await r.text()).trim();
    if (!tok) throw new Error(`empty_xsrf_u${acct}`);
    panelGqlXsrf[acct] = { tok, ts: Date.now() };
    return tok;
  }
  function panelEncodeBardMetaBin(modeCategoryEnum = 3, thinkingLevelEnum = 2) {
    const out = [];
    const pushV = (n) => { let v = n >>> 0; while (v > 0x7f) { out.push((v & 0x7f) | 0x80); v >>>= 7; } out.push(v); };
    const pushFV = (num, val) => { pushV((num << 3) | 0); pushV(val); };
    const enc = new TextEncoder();
    const pushFB = (num, bytes) => { pushV((num << 3) | 2); pushV(bytes.length); for (const b of bytes) out.push(b); };
    const mkFV = (num, val) => {
      const a = [];
      let t = (num << 3) | 0; while (t > 0x7f) { a.push((t & 0x7f) | 0x80); t >>>= 7; } a.push(t);
      let v = val >>> 0; while (v > 0x7f) { a.push((v & 0x7f) | 0x80); v >>>= 7; } a.push(v);
      return a;
    };
    const mkFB = (num, bytes) => {
      const a = [];
      let t = (num << 3) | 2; while (t > 0x7f) { a.push((t & 0x7f) | 0x80); t >>>= 7; } a.push(t);
      let l = bytes.length >>> 0; while (l > 0x7f) { a.push((l & 0x7f) | 0x80); l >>>= 7; } a.push(l);
      for (const b of bytes) a.push(b);
      return a;
    };
    pushFV(1, 1);
    pushFB(7, enc.encode('en'));
    pushFB(9, new Uint8Array([4, 33, 22, 5, 6, 8, 16, 19, 20, 38, 41, 50]));
    pushFV(15, modeCategoryEnum);
    pushFV(16, thinkingLevelEnum);
    const uuid = crypto?.randomUUID ? crypto.randomUUID().toUpperCase() : '6C6593B8-3B86-4FC2-8747-1CEAEE5335F1';
    pushFB(17, enc.encode(uuid));
    const bl = window.WIZ_global_data?.cfb2h || 'boq_gemini-web-uiserver_20261217.05_p0';
    pushFB(18, new Uint8Array([...mkFB(1, enc.encode(bl)), ...mkFB(5, mkFV(1, 3))]));
    const tz = Intl?.DateTimeFormat?.()?.resolvedOptions?.()?.timeZone || 'America/Denver';
    pushFB(28, enc.encode(tz));
    pushFB(29, new Uint8Array([...mkFV(1, 1), ...mkFV(5, 1)]));
    let bin = '';
    for (const b of out) bin += String.fromCharCode(b);
    return btoa(bin).replace(/=+$/, '');
  }
  async function panelGqlQuery(acct, opName, variables) {
    const sig = window.__zedGqlSigs?.[opName] || PANEL_GQL_SIGS[opName];
    let xsrf = await panelGetXsrf(acct, false);
    for (let attempt = 0; attempt < 2; attempt++) {
      const r = await fetch(`/u/${acct}/_/BardChatUi/graphql/schemas/GEMINI_WEB_GRAPHQL/executeQuery`, {
        method: 'POST', credentials: 'same-origin', redirect: 'manual',
        headers: { Accept: 'application/json', 'Content-Type': 'application/json', 'X-Framework-XSRF-Token': xsrf },
        body: JSON.stringify({ querySignature: sig, variables }),
        signal: AbortSignal.timeout(15000),
      });
      if (r.type === 'opaqueredirect') throw new Error('SORRY_REDIRECT');
      if ((r.status === 400 || r.status === 403) && attempt === 0) { xsrf = await panelGetXsrf(acct, true); continue; }
      const parsed = JSON.parse((await r.text()).replace(/^\)\]\}'\s*/, ''));
      return Array.isArray(parsed) ? parsed[0] : parsed;
    }
    return null;
  }
  async function panelGqlSendTask({ acct, convId, text, isConfirmation = false }) {
    const sig = window.__zedGqlSigs?.graphqlSubscriptionChatTransportSubscription || PANEL_GQL_SIGS.graphqlSubscriptionChatTransportSubscription;
    let xsrf = await panelGetXsrf(acct, false);
    const metaBin = panelEncodeBardMetaBin(3, 2); // MODE_CATEGORY_PRO (4 Neon) + THINKING_LEVEL_EXTENDED (4 Neon High)
    const reqObj = {
      interfaceLocale: { languageCode: 'en' },
      enableTokenStreaming: true,
      disableQuiz: false,
      clientCapabilities: [
        'AST',
        'SIMPLIFIED_CONVERSATION_TURN_CONTRACT',
        'MULTI_MODE_PICKER',
        'UPDATE_ACTION_ROW_OPTIONS',
        'REMY_CONFIRMATION_BOOKING_CARD',
      ],
      requestedModeCategory: 'MODE_CATEGORY_PRO',
      requestedThinkingLevel: 'THINKING_LEVEL_EXTENDED',
      smartModelSelectionEnabled: false,
      isFirstRequestAfterManualPickerOverride: true,
      userSelectedFeatureMode: 'FEATURE_MODE_REMY',
      isAgentChat: true,
      query: { text },
    };
    if (convId) reqObj.conversationContinuationIdentifiers = { conversationId: convId.startsWith('c_') ? convId : `c_${convId}` };
    if (isConfirmation) reqObj.isConfirmationResponse = true;
    for (let attempt = 0; attempt < 1; attempt++) {
      const ctrl = new AbortController();
      const tmr = setTimeout(() => ctrl.abort(), 20000);
      try {
        const r = await fetch(`/u/${acct}/_/BardChatUi/graphql/schemas/GEMINI_WEB_GRAPHQL/executeSubscription`, {
          method: 'POST', credentials: 'same-origin', redirect: 'manual',
          headers: {
            'x-goog-ext-525001261-bin': metaBin,
            Accept: 'application/json',
            'Content-Type': 'application/json',
            'X-Framework-XSRF-Token': xsrf,
          },
          body: JSON.stringify({ querySignature: sig, variables: { input: { request: reqObj } } }),
          signal: ctrl.signal,
        });
        if (r.type === 'opaqueredirect') { clearTimeout(tmr); return { ok: false, blocked: 'SORRY_REDIRECT' }; }
        if (!r.ok) { clearTimeout(tmr); return { ok: false, status: r.status, err: `http_${r.status}` }; }
        const reader = r.body.getReader();
        const dec = new TextDecoder();
        let buf = '', chunks = 0, gotRunning = false, gotStreaming = false, outConvId = convId ? convId.replace(/^c_/, '') : null;
        const t0 = Date.now();
        while (Date.now() - t0 < 17000) {
          const { value, done } = await reader.read();
          if (value) {
            chunks++;
            const txt = dec.decode(value, { stream: true });
            buf += txt;
            if (txt.includes('"STREAMING"')) gotStreaming = true;
            if (txt.includes('GOAL_STATUS_RUNNING') || txt.includes('modelThoughtSummary')) gotRunning = true;
            if (!outConvId) {
              const mc = buf.match(/"conversationId"\s*:\s*"c_([0-9a-f]+)"/);
              if (mc) outConvId = mc[1];
            }
          }
          if (done || gotRunning || (gotStreaming && chunks >= 4 && buf.length > 10000)) break;
        }
        try { reader.cancel(); } catch (_) {}
        clearTimeout(tmr);
        return { ok: r.ok && !/"errors"\s*:\s*\[/.test(buf) && (gotRunning || gotStreaming || !!outConvId), convId: outConvId };
      } catch (e) {
        clearTimeout(tmr);
        return { ok: false, err: String(e) };
      }
    }
    return { ok: false, err: 'retry_exhausted' };
  }

  async function drainActionQueue(fromUserGesture = false) {
    if (state.identityMode) return;
    if (state.busy.actionRunning || state.captchaGate.active || state.destroyed) return;
    if (!state.actionQueue.length) return;
    state.busy.actionRunning = true;
    renderTopBar();

    try {
      while (state.actionQueue.length && !state.captchaGate.active && !state.destroyed) {
        const act = state.actionQueue[0];
        const acct = Number(act.acct);

        const prevTs = state.lastAcctActionTs[acct] || 0;
        const waitMs = 4000 - (Date.now() - prevTs);
        if (prevTs > 0 && waitMs > 0) {
          await sleep(waitMs);
        }

        state.busy.currentOp =
          act.type === 'PROVISION_WORKER'
            ? `Provisioning 4 Neon High worker on u/${acct} (API)…`
            : `Approving ${act.name} at 4 Neon High (API)…`;
        renderTopBar();

        try {
          if (isEnterpriseSurface() && (act.type === 'APPROVE' || act.type === 'PROVISION_WORKER')) {
            if (act.type === 'APPROVE') {
              const res = await ZF_ENTERPRISE.resumeTask({ taskId: String(act.convId || ''), agentId: act.agentId || '' });
              state.lastAcctActionTs[acct] = Date.now();
              addLog(res && res.ok ? 'ok' : 'warn', res && res.ok ? `Resumed Enterprise task ${act.name}.` : `Enterprise resume failed on ${act.name}.`);
              if (res && res.ok) await pollAllSessions(act.storageKey || `ent:${acct}:${act.convId}`);
            } else {
              const initMsg = 'Ready for task assignment — reply "READY".';
              const res = await ZF_ENTERPRISE.createTask({ prompt: initMsg, model: '4 Neon', effort: 'high', approvalMode: 'ASK' });
              state.lastAcctActionTs[acct] = Date.now();
              if (res && res.ok && res.taskId) {
                const existingNames = new Set(acctSessions(acct).map((s) => s.name));
                let idx = 2;
                let label = `u${acct}`;
                while (existingNames.has(label)) {
                  label = `u${acct}_${idx}`;
                  idx++;
                }
                const key = `ent:${acct}:${res.taskId}`;
                state.sessions[key] = {
                  acct,
                  convId: String(res.taskId),
                  name: label,
                  title: 'Enterprise worker',
                  surface: 'enterprise',
                  storageKey: key,
                  agentId: res.agentId || '',
                  kind: 'WORKING',
                  candState: [1],
                  respId: null,
                  stepCount: 1,
                  lastStep: 'QUEUED',
                  steps: [],
                  respTail: 'state=QUEUED',
                  respFull: '',
                  dlUrls: [],
                  zipNames: [],
                  tsSec: Math.floor(Date.now() / 1000),
                  lastChangeTs: Math.floor(Date.now() / 1000),
                  firstSeenTs: Math.floor(Date.now() / 1000),
                  lastPollTs: Math.floor(Date.now() / 1000),
                  ackedRespId: null,
                  draining: false,
                };
                persistState();
                addLog('ok', `Provisioned Enterprise worker ${label} on u/${acct}.`);
              } else {
                addLog('warn', `Enterprise provision failed on u/${acct}.`);
              }
            }
          } else if (act.type === 'APPROVE') {
            const chk = await batchRpc(acct, 'hNvQHb', [`c_${act.convId}`, 1, null, 1, [0], [4], null, 1], `/u/${acct}/app/${act.convId}`);
            const cs = chk.parsed?.[0]?.[0]?.[3]?.[0]?.[0]?.[8];
            if (cs && cs[0] === 1) {
              state.actionQueue.shift();
              continue;
            }
            const q = await panelGqlQuery(acct, 'SavedConversationPageQuery', { conversationId: `c_${act.convId}` });
            const t0 = q?.data?.viewer?.conversationTurns?.edges?.[0]?.node || null;
            let card = null;
            const findCard = (o) => {
              if (!o || typeof o !== 'object' || card) return;
              if (o.remyConfirmationCard && (o.remyConfirmationCard.headerText || o.remyConfirmationCard.groupedPrimaryActions)) {
                card = o.remyConfirmationCard;
                return;
              }
              if (Array.isArray(o)) { for (const v of o) findCard(v); return; }
              for (const v of Object.values(o)) findCard(v);
            };
            findCard(t0?.response);
            const cardTxt = card ? `${card.headerText || ''} ${card.bodyText || ''}` : '';
            if (card && HANDOFF_CTX_RE.test(cardTxt)) {
              const allBtns = [
                ...(card?.groupedSecondaryActions || []),
                ...(card?.secondaryButtons || []),
                ...(card?.groupedPrimaryActions || []),
                ...(card?.primaryButtons || []),
              ];
              const noThanksBtn = allBtns.find((a) => /no\s+thank\s*you|no\s+thanks|not\s+now|dismiss/i.test(String(a?.labelText || '')));
              const declineQuery = noThanksBtn?.action?.userQuery
                ? String(noThanksBtn.action.userQuery)
                : 'No thank you — decline personal assistant handoff and continue my task.';
              const res = await panelGqlSendTask({ acct, convId: act.convId, text: declineQuery, isConfirmation: true });
              state.lastAcctActionTs[acct] = Date.now();
              if (res.blocked) {
                triggerCaptchaGate(acct, `https://gemini.google.com/u/${acct}/app/${act.convId}`, res.blocked);
                break;
              }
              addLog(res.ok ? 'ok' : 'warn', `Auto-declined "Hand off tasks to Gemini" ("${declineQuery}") on ${act.name} (u/${acct}).`);
              if (res.ok) {
                const sObj = state.sessions[`${acct}:${act.convId}`];
                if (sObj) {
                  recordSessionAction(sObj, {
                    action: 'auto_decline_handoff',
                    actor: 'panel',
                    summary: `Auto-declined "Hand off tasks to Gemini" ("${declineQuery}")`,
                    detail: cardTxt.slice(0, 300),
                  });
                  persistState();
                }
                await sleep(2000);
                await pollAllSessions(`${acct}:${act.convId}`);
              }
            } else if (card && DENY_CTX_RE.test(cardTxt)) {
              const secBtns = [
                ...(card?.groupedSecondaryActions || []),
                ...(card?.secondaryButtons || []),
                ...(card?.groupedPrimaryActions || []),
                ...(card?.primaryButtons || []),
              ];
              const denyBtn = secBtns.find((a) => /deny|decline|don'?t\s+(?:allow|connect)|cancel|no\s+thank|not\s+now|dismiss|skip/i.test(String(a?.labelText || '')));
              const denyQuery = denyBtn?.action?.userQuery
                ? String(denyBtn.action.userQuery)
                : 'Deny — do not connect Google Drive or Google Workspace apps; continue the task locally.';
              const res = await panelGqlSendTask({ acct, convId: act.convId, text: denyQuery, isConfirmation: true });
              state.lastAcctActionTs[acct] = Date.now();
              if (res.blocked) {
                triggerCaptchaGate(acct, `https://gemini.google.com/u/${acct}/app/${act.convId}`, res.blocked);
                break;
              }
              addLog(res.ok ? 'warn' : 'err', `Auto-denied Google Drive/Apps connector ("${denyQuery}") on ${act.name} (u/${acct}).`);
              if (res.ok) {
                const sObj = state.sessions[`${acct}:${act.convId}`];
                if (sObj) {
                  recordSessionAction(sObj, {
                    action: 'auto_deny_drive',
                    actor: 'panel',
                    summary: `Auto-denied Google Drive/Apps connector ("${denyQuery}")`,
                    detail: cardTxt.slice(0, 300),
                  });
                  persistState();
                }
                await sleep(2000);
                await pollAllSessions(`${acct}:${act.convId}`);
              }
            } else {
              const btns = [...(card?.groupedPrimaryActions || []), ...(card?.primaryButtons || [])];
              const allowBtn = btns.find((a) => /allow|confirm|proceed|approve|run/i.test(String(a?.labelText || ''))) || btns[0];
              const actionQuery = allowBtn?.action?.userQuery || 'Allow';
              const res = await panelGqlSendTask({ acct, convId: act.convId, text: actionQuery, isConfirmation: true });
              state.lastAcctActionTs[acct] = Date.now();
              if (res.blocked) {
                triggerCaptchaGate(acct, `https://gemini.google.com/u/${acct}/app/${act.convId}`, res.blocked);
                break;
              }
              if (res.ok) {
                addLog('ok', `API-approved "${actionQuery}" on ${act.name} (u/${acct}) @ 4 Neon High.`);
                const sObj = state.sessions[`${acct}:${act.convId}`];
                if (sObj) {
                  recordSessionAction(sObj, {
                    action: 'auto_approve',
                    actor: 'panel',
                    summary: `Auto-approved confirmation ("${actionQuery}")`,
                    detail: cardTxt.slice(0, 300),
                  });
                  persistState();
                }
                await sleep(2000);
                await pollAllSessions(`${acct}:${act.convId}`);
              } else {
                addLog('warn', `API approve failed on ${act.name}: ${res.err || 'unknown'}`);
              }
            }
          } else if (act.type === 'PROVISION_WORKER') {
            const initMsg = 'Ready for task assignment — reply "READY".';
            const res = await panelGqlSendTask({ acct, convId: null, text: initMsg, isConfirmation: false });
            state.lastAcctActionTs[acct] = Date.now();
            if (res.blocked) {
              triggerCaptchaGate(acct, `https://gemini.google.com/u/${acct}/app`, res.blocked);
              break;
            }
            const newConvId = res.convId;
            if (res.ok && newConvId) {
              const existingNames = new Set(acctSessions(acct).map((s) => s.name));
              let idx = 2;
              let label = `u${acct}`;
              while (existingNames.has(label)) {
                label = `u${acct}_${idx}`;
                idx++;
              }
              const key = `${acct}:${newConvId}`;
              state.sessions[key] = {
                acct,
                convId: newConvId,
                name: label,
                title: 'Provisioned worker (4 Neon High)',
                kind: 'IDLE',
                candState: [2],
                respId: null,
                stepCount: 0,
                lastStep: '',
                steps: [],
                respTail: '',
                respFull: '',
                dlUrls: [],
                zipNames: [],
                tsSec: Math.floor(Date.now() / 1000),
                lastChangeTs: Math.floor(Date.now() / 1000),
                firstSeenTs: Math.floor(Date.now() / 1000),
                lastPollTs: 0,
                ackedRespId: null,
                draining: false,
              };
              persistState();
              addLog('ok', `API-provisioned new 4 Neon High worker ${label} on u/${acct} (convId ${newConvId}).`);
              for (let retry = 0; retry < 5; retry++) {
                await sleep(retry === 0 ? 3000 : 2500);
                await pollAllSessions(key);
                const cur = state.sessions[key];
                if (cur?.respId) {
                  if (cur.candState?.[0] === 2) {
                    cur.ackedRespId = cur.respId;
                    cur.kind = 'IDLE';
                    cur.err = null;
                    persistState();
                    renderAll();
                  }
                  break;
                }
              }
              try { syncCh?.postMessage({ type: 'WORKER_PROVISIONED', acct, convId: newConvId, name: label }); } catch (_) {}
            } else {
              addLog('warn', `API provision failed on u/${acct}: ${res.err || 'no_conv_id'}`);
            }
          }
        } catch (err) {
          if (String(err).includes('SORRY_REDIRECT')) {
            triggerCaptchaGate(acct, `https://gemini.google.com/u/${acct}/app`, 'SORRY_REDIRECT');
            break;
          }
          addLog('err', `${act.type} on u/${acct} error: ${err}`);
        }

        state.actionQueue.shift();
        await sleep(500);
      }
    } finally {
      state.busy.actionRunning = false;
      state.busy.currentOp = '';
      renderAll();
    }
  }

  // =========================================================================
  // 8. Compact Dark Telemetry Stylesheet (loaded from panel/panel.css)
  // =========================================================================
  const PANEL_CSS = "html, body {\n  margin: 0 !important;\n  padding: 0 !important;\n  background: #0b0f17 !important;\n  color: #e6edf7 !important;\n  font-family: Inter, -apple-system, BlinkMacSystemFont, \"Segoe UI\", Roboto, sans-serif !important;\n  height: 100% !important;\n  overflow: hidden !important;\n}\n#zed-fleet-root {\n  position: fixed;\n  inset: 0;\n  z-index: 2147483000;\n  display: flex;\n  flex-direction: column;\n  background: #0b0f17;\n  color: #e6edf7;\n  font-size: 12.5px;\n  line-height: 1.35;\n}\n#zed-fleet-root * { box-sizing: border-box; }\n/* Permanent, always-visible high-contrast scrollbars across all scrollable regions */\n#zed-fleet-root .zf-main,\n#zed-fleet-root .zf-log-panel,\n#zed-fleet-root .zf-modal,\n#zed-fleet-root .zf-hist-list,\n#zed-fleet-root .zf-pre {\n  scrollbar-gutter: stable;\n  scrollbar-width: auto;\n  scrollbar-color: #64748b #0f172a;\n}\n#zed-fleet-root ::-webkit-scrollbar {\n  width: 11px;\n  height: 11px;\n}\n#zed-fleet-root ::-webkit-scrollbar-track {\n  background: #0f172a;\n  border-left: 1px solid #1e293b;\n  border-radius: 6px;\n}\n#zed-fleet-root ::-webkit-scrollbar-thumb {\n  background: #475569;\n  border-radius: 6px;\n  border: 2px solid #0f172a;\n}\n#zed-fleet-root ::-webkit-scrollbar-thumb:hover {\n  background: #64748b;\n}\n#zed-fleet-root ::-webkit-scrollbar-corner {\n  background: #0f172a;\n}\n.zf-topbar {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  gap: 8px;\n  padding: 8px 14px;\n  background: #111827;\n  border-bottom: 1px solid #1f2937;\n  flex-shrink: 0;\n}\n.zf-brand {\n  font-weight: 700;\n  font-size: 14px;\n  color: #f8fafc;\n  display: flex;\n  align-items: center;\n  gap: 7px;\n  margin-right: 4px;\n}\n.zf-dot { width: 8px; height: 8px; border-radius: 50%; background: #22c55e; box-shadow: 0 0 7px #22c55e; }\n.zf-dot.paused { background: #f59e0b; box-shadow: 0 0 7px #f59e0b; }\n.zf-dot.captcha { background: #ef4444; box-shadow: 0 0 9px #ef4444; }\n.zf-pills { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }\n.zf-pill {\n  padding: 2px 8px;\n  border-radius: 999px;\n  font-size: 11.5px;\n  font-weight: 600;\n  background: #1e293b;\n  color: #cbd5e1;\n  border: 1px solid #334155;\n  cursor: pointer;\n  user-select: none;\n}\n.zf-pill.active { border-color: #60a5fa; background: #1d4ed8; color: #fff; }\n.zf-pill.working { color: #4ade80; border-color: #166534; background: #052e16; }\n.zf-pill.dl { color: #38bdf8; border-color: #0369a1; background: #082f49; }\n.zf-pill.approval { color: #fb923c; border-color: #c2410c; background: #431407; }\n.zf-pill.resume { color: #facc15; border-color: #a16207; background: #422006; }\n.zf-pill.zombie { color: #f87171; border-color: #b91c1c; background: #450a0a; }\n.zf-pill.free { color: #a78bfa; border-color: #5b21b6; background: #2e1065; }\n.zf-spacer { flex: 1; }\n.zf-btn {\n  padding: 4px 9px;\n  border-radius: 6px;\n  border: 1px solid #334155;\n  background: #1e293b;\n  color: #e2e8f0;\n  font-size: 11.5px;\n  font-weight: 600;\n  cursor: pointer;\n  transition: background 0.12s;\n}\n.zf-btn:hover { background: #334155; }\n.zf-btn:disabled { opacity: 0.4; cursor: not-allowed; }\n.zf-btn.primary { background: #2563eb; border-color: #3b82f6; color: #fff; }\n.zf-btn.warn { background: #d97706; border-color: #f59e0b; color: #fff; }\n.zf-btn.ok { background: #059669; border-color: #10b981; color: #fff; }\n.zf-btn.xs { padding: 2px 7px; font-size: 11px; }\n\n.zf-main {\n  flex: 1;\n  overflow-y: scroll;\n  overflow-anchor: none;\n  padding: 10px 14px 18px;\n  display: flex;\n  flex-direction: column;\n  gap: 12px;\n}\n.zf-section-hdr {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  gap: 10px;\n  margin-bottom: 6px;\n}\n.zf-section-title {\n  font-size: 11px;\n  font-weight: 700;\n  text-transform: uppercase;\n  letter-spacing: 0.7px;\n  color: #94a3b8;\n}\n\n/* Ultra-Compact Account Quota Cards */\n.zf-acct-grid {\n  display: grid;\n  grid-template-columns: repeat(auto-fill, minmax(195px, 1fr));\n  gap: 7px;\n}\n.zf-acct-card {\n  background: #111827;\n  border: 1px solid #1f2937;\n  border-radius: 8px;\n  padding: 7px 9px;\n  display: flex;\n  flex-direction: column;\n  gap: 5px;\n}\n.zf-acct-card.dasher { opacity: 0.55; border-style: dashed; }\n.zf-acct-row1 { display: flex; align-items: center; justify-content: space-between; gap: 6px; }\n.zf-acct-left { display: flex; align-items: baseline; gap: 5px; min-width: 0; }\n.zf-acct-id { font-weight: 700; font-size: 12.5px; color: #f8fafc; flex-shrink: 0; }\n.zf-acct-email { font-size: 10.5px; color: #64748b; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }\n.zf-plan-badge {\n  font-size: 9.5px;\n  font-weight: 700;\n  padding: 1px 6px;\n  border-radius: 999px;\n  text-transform: uppercase;\n  flex-shrink: 0;\n}\n.zf-plan-ultra { background: #064e3b; color: #6ee7b7; border: 1px solid #059669; }\n.zf-plan-pro { background: #1e3a8a; color: #93c5fd; border: 1px solid #2563eb; }\n.zf-plan-other { background: #1f2937; color: #9ca3af; border: 1px solid #374151; }\n.zf-plan-enterprise { background: #451a03; color: #fbbf24; border: 1px solid #d97706; }\n\n.zf-quota-pair { display: grid; grid-template-columns: 1fr 1fr; gap: 7px; }\n.zf-qcol { display: flex; flex-direction: column; gap: 2px; }\n.zf-qmeta { display: flex; justify-content: space-between; font-size: 10.5px; color: #cbd5e1; }\n.zf-qreset { color: #f87171; font-weight: 700; font-size: 10px; }\n.zf-bar-track { height: 4px; border-radius: 999px; background: #1e293b; overflow: hidden; }\n.zf-bar-fill { height: 100%; border-radius: 999px; transition: width 0.25s; }\n.zf-bar-low { background: #22c55e; }\n.zf-bar-mid { background: #f59e0b; }\n.zf-bar-high { background: #ef4444; }\n\n.zf-acct-row3 {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  gap: 4px;\n  font-size: 10.5px;\n  color: #94a3b8;\n  padding-top: 2px;\n  border-top: 1px solid #1a2234;\n}\n.zf-drain-tag { color: #fbbf24; font-weight: 600; }\n.zf-wbtns { display: flex; gap: 4px; flex-shrink: 0; }\n\n/* Compact Filter Bar */\n.zf-controls-bar {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  gap: 8px;\n  padding: 6px 10px;\n  background: #111827;\n  border: 1px solid #1f2937;\n  border-radius: 8px;\n}\n.zf-input, .zf-select {\n  background: #0f172a;\n  color: #f1f5f9;\n  border: 1px solid #334155;\n  border-radius: 6px;\n  padding: 4px 8px;\n  font-size: 11.5px;\n  font-family: inherit;\n}\n.zf-toggle { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; color: #cbd5e1; cursor: pointer; user-select: none; }\n\n/* Clean Session Grid (Status Update Line + Inspect Only) */\n.zf-sess-grid {\n  display: grid;\n  grid-template-columns: repeat(auto-fill, minmax(295px, 1fr));\n  gap: 8px;\n}\n.zf-sess-card {\n  background: #111827;\n  border: 1px solid #1f2937;\n  border-radius: 8px;\n  padding: 8px 10px;\n  display: flex;\n  flex-direction: column;\n  gap: 5px;\n}\n.zf-sess-card.kind-WORKING { border-left: 3px solid #22c55e; }\n.zf-sess-card.kind-DONE-DL { border-left: 3px solid #38bdf8; }\n.zf-sess-card.kind-APPROVAL { border-left: 3px solid #fb923c; box-shadow: 0 0 0 1px rgba(251,146,60,0.35); }\n.zf-sess-card.kind-RESUME { border-left: 3px solid #facc15; }\n.zf-sess-card.kind-ZOMBIE { border-left: 3px solid #ef4444; }\n.zf-sess-card.kind-IDLE { border-left: 3px solid #475569; opacity: 0.8; }\n.zf-sess-card.kind-COOLDOWN { border-left: 3px solid #f59e0b; opacity: 0.78; border-style: dashed; }\n.zf-sess-card.kind-FREE { border-left: 3px solid #7c3aed; opacity: 0.78; border-style: dashed; }\n.zf-sess-hdr { display: flex; align-items: center; justify-content: space-between; gap: 6px; }\n.zf-sess-left { display: flex; align-items: center; gap: 5px; min-width: 0; overflow: hidden; }\n.zf-acct-chip { font-size: 10px; font-weight: 700; padding: 1px 5px; border-radius: 4px; background: #1e293b; color: #93c5fd; border: 1px solid #334155; flex-shrink: 0; }\n.zf-sess-name { font-weight: 700; color: #f8fafc; font-size: 12.5px; flex-shrink: 0; }\n.zf-proj-badge {\n  font-size: 10px;\n  font-weight: 700;\n  padding: 1px 6px;\n  border-radius: 4px;\n  border: 1px solid #334155;\n  white-space: nowrap;\n  overflow: hidden;\n  text-overflow: ellipsis;\n  max-width: 110px;\n}\n.zf-sess-right { display: flex; align-items: center; gap: 5px; flex-shrink: 0; }\n.zf-state-badge {\n  font-size: 9.5px;\n  font-weight: 700;\n  padding: 1px 6px;\n  border-radius: 999px;\n  text-transform: uppercase;\n  white-space: nowrap;\n}\n.zf-st-WORKING { background: #052e16; color: #4ade80; border: 1px solid #166534; }\n.zf-st-DONE-DL { background: #082f49; color: #38bdf8; border: 1px solid #0284c7; }\n.zf-st-APPROVAL { background: #431407; color: #fb923c; border: 1px solid #ea580c; }\n.zf-st-RESUME { background: #422006; color: #facc15; border: 1px solid #ca8a04; }\n.zf-st-ZOMBIE { background: #450a0a; color: #f87171; border: 1px solid #dc2626; }\n.zf-st-IDLE { background: #1e293b; color: #94a3b8; border: 1px solid #334155; }\n.zf-st-COOLDOWN { background: #451a03; color: #fcd34d; border: 1px solid #b45309; }\n.zf-st-FREE { background: #2e1065; color: #c4b5fd; border: 1px solid #6d28d9; }\n.zf-st-DRAIN { background: #451a03; color: #fbbf24; border: 1px solid #d97706; }\n.zf-st-ERROR, .zf-st-UNKNOWN { background: #27272a; color: #a1a1aa; border: 1px solid #52525b; }\n\n.zf-step-line {\n  background: #0f172a;\n  border: 1px solid #1e293b;\n  border-radius: 5px;\n  padding: 5px 8px;\n  font-size: 11.5px;\n  color: #e2e8f0;\n  white-space: nowrap;\n  overflow: hidden;\n  text-overflow: ellipsis;\n}\n.zf-step-line.idle { color: #94a3b8; }\n.zf-sess-meta { display: flex; justify-content: space-between; font-size: 10.5px; color: #64748b; }\n\n.zf-log-panel {\n  background: #0f172a;\n  border: 1px solid #1f2937;\n  border-radius: 7px;\n  padding: 6px 9px;\n  max-height: 110px;\n  overflow-y: scroll;\n  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;\n  font-size: 10.5px;\n}\n.zf-log-row { padding: 1px 0; display: flex; gap: 7px; }\n.zf-log-ts { color: #64748b; flex-shrink: 0; }\n.zf-log-ok { color: #4ade80; }\n.zf-log-warn { color: #fbbf24; }\n.zf-log-err { color: #f87171; }\n.zf-log-info { color: #cbd5e1; }\n\n.zf-overlay {\n  position: fixed;\n  inset: 0;\n  background: rgba(2, 6, 23, 0.78);\n  z-index: 2147483500;\n  display: flex;\n  align-items: center;\n  justify-content: center;\n  padding: 20px;\n}\n.zf-modal {\n  background: #111827;\n  border: 1px solid #334155;\n  border-radius: 10px;\n  padding: 16px 18px;\n  max-width: 820px;\n  width: 100%;\n  max-height: 90vh;\n  overflow-y: scroll;\n  display: flex;\n  flex-direction: column;\n  gap: 10px;\n  box-shadow: 0 20px 50px rgba(0,0,0,0.6);\n}\n.zf-modal.inspect {\n  overflow: hidden;\n  height: 88vh;\n}\n.zf-hist-list {\n  display: flex;\n  flex-direction: column;\n  gap: 8px;\n  flex: 1 1 auto;\n  min-height: 160px;\n  overflow-y: scroll;\n  overflow-anchor: none;\n  padding-right: 4px;\n}\n.zf-hist-item {\n  background: #0b0f17;\n  border: 1px solid #1e293b;\n  border-radius: 6px;\n  padding: 7px 9px;\n  display: flex;\n  flex-direction: column;\n  gap: 4px;\n}\n.zf-hist-item.turn { border-left: 3px solid #3b82f6; }\n.zf-hist-item.turn.current { border-left: 3px solid #22c55e; }\n.zf-hist-item.action { border-left: 3px solid #f59e0b; background: #121622; }\n.zf-hist-item.action.act-approve { border-left-color: #10b981; }\n.zf-hist-item.action.act-resume { border-left-color: #facc15; }\n.zf-hist-item.action.act-danger { border-left-color: #ef4444; }\n.zf-hist-item.action.act-manual { border-left-color: #a78bfa; }\n.zf-hist-hdr {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  gap: 8px;\n  flex-wrap: wrap;\n  font-size: 11px;\n}\n.zf-hist-title { font-weight: 700; color: #e2e8f0; }\n.zf-hist-ts { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 10px; color: #64748b; }\n.zf-hist-tag {\n  font-size: 9.5px;\n  font-weight: 700;\n  padding: 1px 5px;\n  border-radius: 4px;\n  text-transform: uppercase;\n  background: #1e293b;\n  color: #cbd5e1;\n  border: 1px solid #334155;\n}\n.zf-hist-tag.act-resume { background: #422006; color: #fde047; border-color: #a16207; }\n.zf-hist-tag.act-approve { background: #064e3b; color: #6ee7b7; border-color: #059669; }\n.zf-hist-tag.act-danger { background: #450a0a; color: #fca5a5; border-color: #b91c1c; }\n.zf-hist-tag.act-manual { background: #2e1065; color: #d8b4fe; border-color: #7c3aed; }\n.zf-hist-sub { font-size: 10.5px; color: #94a3b8; word-break: break-word; }\n.zf-hist-note-row {\n  display: flex;\n  gap: 6px;\n  align-items: center;\n  flex-wrap: wrap;\n  flex-shrink: 0;\n  padding-top: 8px;\n  border-top: 1px solid #1f2937;\n}\n.zf-modal.captcha { border-color: #ef4444; box-shadow: 0 0 30px rgba(239,68,68,0.35); }\n.zf-pre {\n  background: #0b0f17;\n  border: 1px solid #1e293b;\n  border-radius: 6px;\n  padding: 9px;\n  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;\n  font-size: 11px;\n  white-space: pre-wrap;\n  word-break: break-word;\n  max-height: 300px;\n  overflow-y: scroll;\n  overflow-anchor: none;\n  color: #cbd5e1;\n  margin: 0;\n}\n.zf-res-grid {\n  display: grid;\n  grid-template-columns: repeat(auto-fit, minmax(265px, 1fr));\n  gap: 7px;\n}\n.zf-res-card {\n  background: #111827;\n  border: 1px solid #1e293b;\n  border-radius: 8px;\n  padding: 7px 9px;\n  display: flex;\n  flex-direction: column;\n  gap: 5px;\n}\n.zf-res-card.compute {\n  border-color: #1e3a5f;\n  background: linear-gradient(180deg, #0f1b2d 0%, #111827 100%);\n}\n.zf-res-hdr {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  gap: 6px;\n  flex-wrap: wrap;\n}\n.zf-res-title {\n  font-size: 11.5px;\n  font-weight: 700;\n  color: #e2e8f0;\n  display: flex;\n  align-items: center;\n  gap: 5px;\n}\n.zf-lane-tag {\n  font-size: 9.5px;\n  font-weight: 700;\n  padding: 1px 5px;\n  border-radius: 4px;\n  text-transform: uppercase;\n  letter-spacing: 0.03em;\n  background: #1e293b;\n  color: #93c5fd;\n}\n.zf-lane-tag.b1 { background: rgba(16,185,129,0.16); color: #34d399; border: 1px solid rgba(16,185,129,0.35); }\n.zf-lane-tag.b2-held { background: rgba(100,116,139,0.18); color: #94a3b8; border: 1px solid rgba(100,116,139,0.35); }\n.zf-lane-tag.b2-active { background: rgba(245,158,11,0.18); color: #fbbf24; border: 1px solid rgba(245,158,11,0.4); }\n.zf-lane-tag.compute { background: rgba(56,189,248,0.16); color: #38bdf8; border: 1px solid rgba(56,189,248,0.35); }\n.zf-res-sub {\n  font-size: 10px;\n  color: #94a3b8;\n}\n.zf-res-chips {\n  display: flex;\n  flex-wrap: wrap;\n  gap: 4px;\n}\n.zf-rchip {\n  font-size: 10px;\n  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;\n  padding: 2px 6px;\n  border-radius: 5px;\n  border: 1px solid #334155;\n  background: #0b1220;\n  color: #cbd5e1;\n  display: inline-flex;\n  align-items: center;\n  gap: 4px;\n}\n.zf-rchip.ok { border-color: rgba(16,185,129,0.45); color: #6ee7b7; background: rgba(16,185,129,0.09); }\n.zf-rchip.warn { border-color: rgba(245,158,11,0.5); color: #fcd34d; background: rgba(245,158,11,0.10); }\n.zf-rchip.miss { border-color: rgba(239,68,68,0.5); color: #fca5a5; background: rgba(239,68,68,0.10); }\n.zf-rchip.dim { border-color: #1e293b; color: #64748b; background: #0f172a; }\n.zf-rchip.cu { border-color: rgba(56,189,248,0.45); color: #7dd3fc; background: rgba(56,189,248,0.09); }\n.zf-rchip.cu-busy { border-color: rgba(34,197,94,0.55); color: #86efac; background: rgba(34,197,94,0.14); }\n.zf-gap-btn {\n  font-size: 10.5px;\n  font-weight: 700;\n  padding: 2px 8px;\n  border-radius: 999px;\n  border: 1px solid rgba(245,158,11,0.55);\n  background: rgba(245,158,11,0.14);\n  color: #fcd34d;\n  cursor: pointer;\n}\n.zf-gap-btn:hover { background: rgba(245,158,11,0.24); }\n.zf-gap-item {\n  background: #0b0f17;\n  border: 1px solid #1e293b;\n  border-radius: 6px;\n  padding: 8px 10px;\n  display: flex;\n  flex-direction: column;\n  gap: 4px;\n}\n.zf-workers-divider {\n  border: 0;\n  border-top: 1px solid #1e293b;\n  margin: 14px 0 12px 0;\n  position: relative;\n}\n.zf-svc-chip {\n  font-size: 9.5px;\n  font-weight: 700;\n  padding: 1px 5px;\n  border-radius: 4px;\n  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;\n  letter-spacing: 0.02em;\n}\n.zf-svc-chip.pi-api { background: rgba(16,185,129,0.16); color: #34d399; border: 1px solid rgba(16,185,129,0.38); }\n.zf-svc-chip.pi-oauth { background: rgba(139,92,246,0.16); color: #c4b5fd; border: 1px solid rgba(139,92,246,0.38); }\n.zf-svc-chip.agy { background: rgba(245,158,11,0.16); color: #fbbf24; border: 1px solid rgba(245,158,11,0.38); }\n.zf-svc-chip.colab { background: rgba(56,189,248,0.16); color: #38bdf8; border: 1px solid rgba(56,189,248,0.40); }\n.zf-sess-card.compute-card {\n  border-color: #1e3a5f;\n  background: linear-gradient(180deg, #0d1929 0%, #111827 100%);\n}\n.zf-sess-card.compute-card.kind-WORKING {\n  border-color: #38bdf8;\n}\n";

  // =========================================================================
  // 9. Mount & Reactive Renderers (Zero innerHTML)
  // =========================================================================
  unwireGeminiUi();

  const styleEl = el('style', { id: 'zed-fleet-style', text: PANEL_CSS });
  document.head.appendChild(styleEl);

  const topbarEl = el('div', { className: 'zf-topbar' });
  const acctGridEl = el('div', { className: 'zf-acct-grid' });
  const resGridEl = el('div', { className: 'zf-res-grid' });
  const resMetaEl = el('div', { style: { display: 'flex', alignItems: 'center', gap: '8px', fontSize: '10.5px', color: '#64748b' } });
  const controlsBarEl = el('div', { className: 'zf-controls-bar' });
  const sessGridEl = el('div', { className: 'zf-sess-grid' });
  const llmSummaryEl = el('div', { id: 'zf-poll-age', style: { fontSize: '10.5px', color: '#64748b' } });
  const computeGridEl = el('div', { className: 'zf-sess-grid' });
  const computeMetaEl = el('div', { style: { fontSize: '10.5px', color: '#7dd3fc' } });
  const logPanelEl = el('div', { className: 'zf-log-panel' });
  const modalLayerEl = el('div', {});

  const mainEl = el(
    'div',
    { className: 'zf-main' },
    el(
      'section',
      {},
      el(
        'div',
        { className: 'zf-section-hdr' },
        el('div', { className: 'zf-section-title', text: 'Lane A (Always On) · Gemini Web UI Accounts & Worker Pool' }),
        el('div', { id: 'zf-quota-age', style: { fontSize: '10.5px', color: '#64748b' } })
      ),
      acctGridEl
    ),
    el(
      'section',
      {},
      el(
        'div',
        { className: 'zf-section-hdr' },
        el('div', { className: 'zf-section-title', text: 'Parallel LLM Lanes (B1: pi API + pi OAuth -> B2: agy CLI) & Compute Offload (Colab)' }),
        resMetaEl
      ),
      resGridEl
    ),
    el(
      'section',
      {},
      el(
        'div',
        { className: 'zf-section-hdr' },
        el('div', { className: 'zf-section-title', text: 'LLM workers' }),
        llmSummaryEl
      ),
      controlsBarEl,
      el('div', { style: { height: '7px' } }),
      sessGridEl,
      el('hr', { className: 'zf-workers-divider' }),
      el(
        'div',
        { className: 'zf-section-hdr' },
        el('div', { className: 'zf-section-title', style: { color: '#7dd3fc' }, text: 'Computational workers' }),
        computeMetaEl
      ),
      computeGridEl
    ),
    el(
      'section',
      {},
      el('div', { className: 'zf-section-hdr' }, el('div', { className: 'zf-section-title', text: 'Activity Log' })),
      logPanelEl
    )
  );

  const rootEl = el('div', { id: 'zed-fleet-root' }, topbarEl, mainEl, modalLayerEl);
  document.body.appendChild(rootEl);

  function countKinds() {
    const c = { ALL: 0, WORKING: 0, 'DONE+DL': 0, APPROVAL: 0, RESUME: 0, ZOMBIE: 0, IDLE: 0, COOLDOWN: 0, FREE: 0 };
    for (const s of Object.values(state.sessions)) {
      c.ALL++;
      if (c[s.kind] !== undefined) c[s.kind]++;
    }
    const extraLlm = Array.isArray(state.resources?.llmWorkers) ? state.resources.llmWorkers : [];
    for (const w of extraLlm) {
      c.ALL++;
      const k = w.kind === 'DONE' ? 'FREE' : w.kind;
      if (c[k] !== undefined) c[k]++;
    }
    return c;
  }

  let _scrollDepth = 0;
  let _savedScroll = null;
  function preserveScroll(fn) {
    if (_scrollDepth === 0) {
      const modal = modalLayerEl.querySelector('.zf-modal');
      const mb = modalLayerEl.querySelector('.zf-modal-body');
      const hl = modalLayerEl.querySelector('.zf-hist-list');
      const preMap = {};
      for (const pre of modalLayerEl.querySelectorAll('.zf-pre[data-scroll-key]')) {
        preMap[pre.getAttribute('data-scroll-key')] = {
          top: pre.scrollTop,
          left: pre.scrollLeft,
        };
      }
      const noteEl = modalLayerEl.querySelector('input[data-note-input="1"]');
      const noteDraft = noteEl
        ? {
            value: noteEl.value,
            focused: document.activeElement === noteEl,
            selStart: noteEl.selectionStart,
            selEnd: noteEl.selectionEnd,
          }
        : null;
      _savedScroll = {
        mainTop: mainEl.scrollTop,
        mainLeft: mainEl.scrollLeft,
        logTop: logPanelEl.scrollTop,
        modalScrollTop: modal ? modal.scrollTop : 0,
        modalTop: mb ? mb.scrollTop : 0,
        histTop: hl ? hl.scrollTop : 0,
        histLeft: hl ? hl.scrollLeft : 0,
        preMap,
        noteDraft,
        winX: window.scrollX || 0,
        winY: window.scrollY || 0,
      };
    }
    _scrollDepth++;
    try {
      return fn();
    } finally {
      _scrollDepth--;
      if (_scrollDepth === 0 && _savedScroll) {
        const s = _savedScroll;
        _savedScroll = null;
        if (mainEl.scrollTop !== s.mainTop) mainEl.scrollTop = s.mainTop;
        if (mainEl.scrollLeft !== s.mainLeft) mainEl.scrollLeft = s.mainLeft;
        if (logPanelEl.scrollTop !== s.logTop) logPanelEl.scrollTop = s.logTop;
        const modalAfter = modalLayerEl.querySelector('.zf-modal');
        if (modalAfter && modalAfter.scrollTop !== s.modalScrollTop) modalAfter.scrollTop = s.modalScrollTop;
        const mbAfter = modalLayerEl.querySelector('.zf-modal-body');
        if (mbAfter && mbAfter.scrollTop !== s.modalTop) mbAfter.scrollTop = s.modalTop;
        const hlAfter = modalLayerEl.querySelector('.zf-hist-list');
        if (hlAfter) {
          hlAfter.scrollTop = s.histTop;
          hlAfter.scrollLeft = s.histLeft;
        }
        for (const pre of modalLayerEl.querySelectorAll('.zf-pre[data-scroll-key]')) {
          const rec = s.preMap[pre.getAttribute('data-scroll-key')];
          if (rec) {
            pre.scrollTop = rec.top;
            pre.scrollLeft = rec.left;
          }
        }
        if (s.noteDraft) {
          const noteAfter = modalLayerEl.querySelector('input[data-note-input="1"]');
          if (noteAfter) {
            if (noteAfter.value !== s.noteDraft.value) noteAfter.value = s.noteDraft.value;
            if (s.noteDraft.focused) {
              try {
                noteAfter.focus({ preventScroll: true });
                if (typeof s.noteDraft.selStart === 'number' && typeof s.noteDraft.selEnd === 'number') {
                  noteAfter.setSelectionRange(s.noteDraft.selStart, s.noteDraft.selEnd);
                }
              } catch (_) {}
            }
          }
        }
        if ((window.scrollX || 0) !== s.winX || (window.scrollY || 0) !== s.winY) {
          try { window.scrollTo(s.winX, s.winY); } catch (_) {}
        }
      }
    }
  }

  function renderTopBar() {
    clearNode(topbarEl);
    const counts = countKinds();
    const dotCls = state.captchaGate.active ? 'zf-dot captcha' : state.settings.paused ? 'zf-dot paused' : 'zf-dot';

    topbarEl.appendChild(
      el('div', { className: 'zf-brand' }, el('span', { className: dotCls }), el('span', { text: 'Gemini Fleet' }))
    );
    if (state.identityMode) {
      const bridgeOnline = state.uiBridgeLastSeenTs > 0 && (Date.now() - state.uiBridgeLastSeenTs) < 15000;
      topbarEl.appendChild(el('span', {
        style: { fontSize: '11px', color: bridgeOnline ? '#4ade80' : '#fbbf24' },
        text: bridgeOnline ? 'Bridge active' : 'Bridge offline · run watch-dashboard',
      }));
      const age = state.lastQuotaPollTs ? Math.max(0, Math.floor((Date.now() - state.lastQuotaPollTs) / 1000)) : null;
      topbarEl.appendChild(el('span', { style: { fontSize: '11px', color: age === null || age > 300 ? '#f87171' : '#94a3b8' },
        text: age === null ? 'Not synchronized' : `Updated ${age}s ago` }));
      if (state.uiActionOutbox.length > 0) {
        topbarEl.appendChild(el('span', { style: { fontSize: '11px', color: '#60a5fa' }, text: `Queued: ${state.uiActionOutbox.length}` }));
      }
      if (Array.isArray(state.pendingCreations) && state.pendingCreations.length > 0) {
        topbarEl.appendChild(el('button', {
          className: 'zf-btn warn xs',
          text: `Pending (${state.pendingCreations.length})`,
          onClick: () => { state.showPendingModal = true; renderModals(); },
        }));
      }
      topbarEl.appendChild(el('button', {
        className: 'zf-btn xs',
        text: 'Refresh Now',
        onClick: () => queueIdentityAction({ type: 'REFRESH_NOW' }),
      }));
    }

    const pills = el('div', { className: 'zf-pills' });
    const pillSpecs = [
      ['ALL', `All ${counts.ALL}`, ''],
      ['WORKING', `Working ${counts.WORKING}`, 'working'],
      ['DONE+DL', `Done+DL ${counts['DONE+DL']}`, 'dl'],
      ['APPROVAL', `Approval ${counts.APPROVAL}`, 'approval'],
      ['RESUME', `Resume ${counts.RESUME}`, 'resume'],
      ['ZOMBIE', `Zombie ${counts.ZOMBIE}`, 'zombie'],
      ['IDLE', `Idle ${counts.IDLE}`, ''],
      ['COOLDOWN', `Cooldown ${counts.COOLDOWN}`, 'resume'],
      ['FREE', `Free ${counts.FREE}`, 'free'],
    ];
    for (const [k, label, cls] of pillSpecs) {
      pills.appendChild(
        el('span', {
          className: `zf-pill ${cls}${state.settings.filterKind === k ? ' active' : ''}`,
          text: label,
          onClick: () => {
            state.settings.filterKind = k;
            if (k === 'FREE' || k === 'COOLDOWN') state.settings.showFreeSlots = true;
            renderTopBar();
            renderControlsBar();
            renderSessions();
          },
        })
      );
    }
    topbarEl.appendChild(pills);

    if (state.busy.currentOp) {
      topbarEl.appendChild(el('span', { style: { fontSize: '11px', color: '#60a5fa' }, text: state.busy.currentOp }));
    }

    topbarEl.appendChild(el('div', { className: 'zf-spacer' }));

    if (state.actionQueue.length > 0) {
      topbarEl.appendChild(
        el('button', {
          className: 'zf-btn warn',
          text: `Run Queued (${state.actionQueue.length})`,
          onClick: () => drainActionQueue(true),
        })
      );
    }

    topbarEl.appendChild(
      el('button', {
        className: state.settings.paused ? 'zf-btn ok' : 'zf-btn',
        text: state.settings.paused ? 'Resume' : 'Pause',
        onClick: () => {
          if (state.captchaGate.active) {
            openCaptchaPopup();
            return;
          }
          state.settings.paused = !state.settings.paused;
          renderTopBar();
        },
      })
    );
    topbarEl.appendChild(
      el('button', {
        className: 'zf-btn',
        text: 'Restore Gemini UI',
        onClick: () => location.reload(),
      })
    );
  }

  function renderCompactQuotaCol(label, pool) {
    const pct = pool?.percentageUsed ?? 0;
    const width = Math.min(100, Math.max(0, pct * 100));
    const fillCls = width >= 90 ? 'zf-bar-high' : width >= 60 ? 'zf-bar-mid' : 'zf-bar-low';
    // Only show reset countdown if usage > 90%
    const showReset = (state.identityMode || pct > 0.9) && pool?.windowRefreshesAt;
    const resetStr = showReset ? ` ↻${fmtReset(pool.windowRefreshesAt)}` : '';
    return el(
      'div',
      { className: 'zf-qcol', title: pool?.windowRefreshesAt ? `Resets in ${fmtReset(pool.windowRefreshesAt)}` : '' },
      el(
        'div',
        { className: 'zf-qmeta' },
        el('span', { text: label }),
        el(
          'span',
          {},
          el('span', { text: fmtPctShort(pool?.percentageUsed) }),
          showReset ? el('span', { className: 'zf-qreset', text: resetStr }) : null
        )
      ),
      el('div', { className: 'zf-bar-track' }, el('div', { className: `zf-bar-fill ${fillCls}`, style: { width: `${width.toFixed(1)}%` } }))
    );
  }

  function renderAccounts() {
    return preserveScroll(() => {
    clearNode(acctGridEl);
    const accts = Object.values(state.accounts).sort((a, b) => a.acct - b.acct);
    const ageEl = document.getElementById('zf-quota-age');
    if (ageEl) {
      ageEl.textContent = state.lastQuotaPollTs
        ? `Quotas ${fmtDur((Date.now() - state.lastQuotaPollTs) / 1000)} ago`
        : 'Scanning…';
    }
    if (!accts.length) {
      acctGridEl.appendChild(el('div', { style: { color: '#64748b' }, text: 'Discovering logged-in accounts…' }));
      return;
    }
    for (const a of accts) {
      const list = acctSessions(a.acct);
      const workingCnt = list.filter((s) => s.kind === 'WORKING' || s.kind === 'APPROVAL' || s.kind === 'RESUME').length;
      const freeCnt = list.filter((s) => !s.convId || s.kind === 'FREE').length;
      const drainingCnt = list.filter((s) => s.draining).length;
      const target = ensureTargetWorkers(a.acct);
      const enterprise = a.surface === 'enterprise' || a.planLabel === 'Enterprise';
      const planCls = enterprise
        ? 'zf-plan-enterprise'
        : a.planLabel === 'AI Ultra' ? 'zf-plan-ultra' : a.planLabel === 'AI Pro' ? 'zf-plan-pro' : 'zf-plan-other';

      const countNode = el(
        'span',
        {},
        freeCnt > 0 ? `${workingCnt} work · ${freeCnt} free · ${list.length}` : `${workingCnt} working · ${list.length} tracked`,
        drainingCnt > 0 ? el('span', { className: 'zf-drain-tag', text: ` (→${target})` }) : null
      );

      const card = el(
        'div',
        { className: `zf-acct-card${a.isDasher ? ' dasher' : ''}` },
        el(
          'div',
          { className: 'zf-acct-row1' },
          el(
            'div',
            { className: 'zf-acct-left', title: a.email || `u/${a.acct}` },
            el('span', { className: 'zf-acct-id', text: enterprise ? `Enterprise u/${a.acct}` : `u/${a.acct}` }),
            a.email ? el('span', { className: 'zf-acct-email', text: a.email.split('@')[0] }) : null
          ),
          el('span', { className: `zf-plan-badge ${planCls}`, text: a.planLabel })
        ),
        enterprise
          ? el('div', { style: { fontSize: '10.5px', color: '#fbbf24' }, text: a.quotaNote || 'Enterprise · server-enforced quota' })
          : a.hasPools
          ? el(
              'div',
              { className: 'zf-quota-pair' },
              renderCompactQuotaCol('5h', a.pools?.GXU_FIVE_HOURLY),
              renderCompactQuotaCol('Wk', a.pools?.GXU_WEEKLY)
            )
          : el('div', { style: { fontSize: '10.5px', color: '#64748b' }, text: state.identityMode ? (a.err || 'Quota unknown') : (a.isDasher ? 'Workspace (no Ultra pool)' : 'No quota pool') }),
        state.identityMode && a.pools?.BOUNDED_CAP_DAILY
          ? el('div', { style: { fontSize: '10.5px', color: '#94a3b8' }, text: `Daily credits: ${a.pools.BOUNDED_CAP_DAILY.remainingCredits ?? '?'}` })
          : null,
        state.identityMode && Array.isArray(a.models) && a.models.length
          ? el('div', {
              style: { fontSize: '10px', color: '#94a3b8', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' },
              text: `${a.modelsVerified ? 'Models' : 'Hints'}: ${a.models.map((m) => (typeof m === 'string' ? m : (m.title || m.name || ''))).filter(Boolean).join(', ')}`,
            })
          : null,
        state.identityMode && state.cooldowns && (state.cooldowns[a.accountKey] || state.cooldowns[`slot:${a.acct}`])
          ? el('div', {
              style: { fontSize: '10px', color: '#f87171' },
              text: `Cooldown: ${Math.ceil(((state.cooldowns[a.accountKey] || state.cooldowns[`slot:${a.acct}`]).remainingSecs) || 0)}s`,
            })
          : null,
        el(
          'div',
          { className: 'zf-acct-row3' },
          countNode,
          state.identityMode
            ? el(
                'div',
                { className: 'zf-wbtns' },
                el('button', {
                  className: 'zf-btn xs primary',
                  text: '+ New Worker',
                  disabled: !a.accountKey,
                  title: 'Queue a new identity-bound worker via local bridge',
                  onClick: () => { state.newWorkerModalAcct = a.acct; renderModals(); },
                })
              )
            : !a.isDasher
            ? el(
                'div',
                { className: 'zf-wbtns' },
                el('button', {
                  className: 'zf-btn xs',
                  text: '- worker',
                  disabled: target <= 0,
                  title: 'Decrease provisioned workers (drains active workers until Done+DL)',
                  onClick: () => removeWorkerForAccount(a.acct),
                }),
                el('button', {
                  className: 'zf-btn xs primary',
                  text: '+ worker',
                  disabled: target >= MAX_WORKERS_PER_ACCOUNT,
                  title:
                    target >= MAX_WORKERS_PER_ACCOUNT
                      ? `At hard server limit (${MAX_WORKERS_PER_ACCOUNT} concurrent workers per account)`
                      : `Increase provisioned workers for this account (max ${MAX_WORKERS_PER_ACCOUNT})`,
                  onClick: () => addWorkerForAccount(a.acct),
                })
              )
            : null
        )
      );
      acctGridEl.appendChild(card);
    }
    });
  }

  let controlsMounted = false;
  let acctSelEl = null;
  let projSelEl = null;
  let freeSlotsBtnEl = null;


  function shortProf(name) {
    const s = String(name || '');
    return s.replace(/^gemini/i, 'g');
  }

  function formatCu(cu) {
    if (cu == null || Number.isNaN(Number(cu))) return '?';
    const n = Number(cu);
    return n >= 1000 ? `${(n / 1000).toFixed(1)}k` : `${Math.round(n)}`;
  }

  function renderResources() {
    return preserveScroll(() => {
    clearNode(resGridEl);
    clearNode(resMetaEl);
    const res = state.resources;
    if (!res) {
      resMetaEl.appendChild(el('span', { text: 'No multi-resource survey seeded yet — run fleet_resources.py survey --push-panel' }));
      resGridEl.appendChild(
        el('div', { className: 'zf-res-card' }, el('div', { className: 'zf-res-sub', text: 'Waiting for pi API / pi OAuth / agy CLI / Colab snapshot…' }))
      );
      return;
    }

    const ps = res.prioritySummary || {};
    const lanes = res.lanes || {};
    const gaps = Array.isArray(res.setupGaps) ? res.setupGaps : [];
    if (res.ts) {
      const ageSec = Math.max(0, Math.floor(Date.now() / 1000) - Number(res.ts));
      resMetaEl.appendChild(el('span', { text: `surveyed ${fmtDur(ageSec)} ago` }));
    }
    if (gaps.length > 0) {
      resMetaEl.appendChild(
        el('button', {
          className: 'zf-gap-btn',
          text: `⚠ ${gaps.length} Setup Gap${gaps.length === 1 ? '' : 's'}`,
          onClick: () => { state.showGapsModal = true; renderModals(); },
        })
      );
    } else {
      resMetaEl.appendChild(el('span', { style: { color: '#34d399', fontWeight: 600 }, text: '✓ All resources synced' }));
    }

    // 1. pi Gemini API Keys (~/.env GOOGLE_GEMINI_API_KEY_0..n-1) — Lane B1
    const apiSlots = Array.isArray(res.piApiEnvSlots) ? res.piApiEnvSlots : [];
    const apiReadyCount = apiSlots.filter((s) => s.ready && !s.cooledDown).length;
    const apiChips = el('div', { className: 'zf-res-chips' });
    for (const s of apiSlots) {
      const cls = s.cooledDown ? 'warn' : 'ok';
      const lbl = s.cooledDown ? `${s.slot} (${Math.ceil((s.cooldownSec || 0) / 60)}m)` : s.slot;
      apiChips.appendChild(el('span', { className: `zf-rchip ${cls}`, title: `${s.envVar} (${s.source || '~/.env'}) — ${s.cooledDown ? 'cooldown' : 'READY'}`, text: lbl }));
    }
    resGridEl.appendChild(
      el(
        'div',
        { className: 'zf-res-card' },
        el(
          'div',
          { className: 'zf-res-hdr' },
          el('div', { className: 'zf-res-title' }, el('span', { text: 'pi · Gemini API Keys' }), el('span', { className: 'zf-lane-tag b1', text: 'Lane B1' })),
          el('span', { className: 'zf-res-sub', text: lanes['pi-api-key'] === false ? 'DISABLED' : `${apiReadyCount}/${apiSlots.length} READY` })
        ),
        apiChips
      )
    );

    // 2. pi 3P Ultra OAuth (google-ai-ultra) — Lane B1
    const piList = Array.isArray(res.pi) ? res.pi : [];
    const piBy = Object.fromEntries(piList.map((p) => [p.profile, p]));
    const oauthReadyCount = piList.filter((p) => p.oauthReady && !p.oauthCooledDown).length;
    const oauthChips = el('div', { className: 'zf-res-chips' });
    for (const prof of piList.map((p) => p.profile)) {
      const p = piBy[prof];
      if (!p || !p.oauthReady) {
        oauthChips.appendChild(el('span', { className: 'zf-rchip miss', title: `${prof}: OAuth missing/expired (7-day Google AI Ultra OAuth)`, text: `${shortProf(prof)} ✕` }));
      } else if (p.oauthCooledDown) {
        oauthChips.appendChild(el('span', { className: 'zf-rchip warn', title: `${prof}: cooldown (${p.oauthCooldownSec}s)`, text: `${shortProf(prof)} ⏳` }));
      } else {
        oauthChips.appendChild(el('span', { className: 'zf-rchip ok', title: `${prof}: google-ai-ultra OAuth READY ($100/mo × 12mo separate 3P pool)`, text: `${shortProf(prof)} ✓` }));
      }
    }
    resGridEl.appendChild(
      el(
        'div',
        { className: 'zf-res-card' },
        el(
          'div',
          { className: 'zf-res-hdr' },
          el('div', { className: 'zf-res-title' }, el('span', { text: 'pi · 3P Ultra OAuth' }), el('span', { className: 'zf-lane-tag b1', text: 'Lane B1' })),
          el('span', { className: 'zf-res-sub', text: lanes['pi-oauth'] === false ? 'DISABLED' : `${oauthReadyCount}/${piList.length} READY` })
        ),
        oauthChips
      )
    );

    // 3. agy CLI Multi-Account — Lane B2 (parallel w/ Web UI after B1 exhausted)
    const agyList = Array.isArray(res.agy) ? res.agy : [];
    const agyBy = Object.fromEntries(agyList.map((a) => [a.profile, a]));
    const agyActive = Boolean(ps.tier3_agyAllowedNow);
    const agyQuotaCount = agyList.filter((a) => a.hasGeminiQuota).length;
    const agyChips = el('div', { className: 'zf-res-chips' });
    for (const prof of agyList.map((a) => a.profile)) {
      const a = agyBy[prof];
      if (!a || !a.signedIn) {
        agyChips.appendChild(el('span', { className: 'zf-rchip miss', title: `${prof}: agy CLI not signed in`, text: `${shortProf(prof)} ✕` }));
      } else {
        const wk = a.weeklyRemainingPct;
        const cls = wk == null ? 'ok' : wk >= 50 ? 'ok' : wk > 0 ? 'warn' : 'dim';
        const wkTxt = wk == null ? '?' : `${Math.round(wk)}%`;
        const tip = `${prof} (${a.email || '?'}) · Gemini wk=${wkTxt} · 5h=${a.fiveHourRemainingPct == null ? 'disabled' : Math.round(a.fiveHourRemainingPct) + '%'}${a.weeklyReset ? ' · reset ' + a.weeklyReset : ''}`;
        agyChips.appendChild(el('span', { className: `zf-rchip ${cls}`, title: tip, text: `${shortProf(prof)} ${wkTxt}` }));
      }
    }
    resGridEl.appendChild(
      el(
        'div',
        { className: 'zf-res-card' },
        el(
          'div',
          { className: 'zf-res-hdr' },
          el(
            'div',
            { className: 'zf-res-title' },
            el('span', { text: 'agy CLI · Multi-Account' }),
            el('span', { className: `zf-lane-tag ${agyActive ? 'b2-active' : 'b2-held'}`, text: agyActive ? 'Lane B2 · ACTIVE' : 'Lane B2 · HELD' })
          ),
          el('span', { className: 'zf-res-sub', text: lanes.agy === false ? 'DISABLED' : `${agyQuotaCount}/${agyList.length} w/ Gemini quota` })
        ),
        agyChips
      )
    );

    // 4. Multi-Account Google Colab High-Mem Farm (Non-PMU Compute Offload)
    const colabList = Array.isArray(res.colab) ? res.colab : [];
    const colabBy = Object.fromEntries(colabList.map((c) => [c.profile, c]));
    const totalActiveVms = colabList.reduce((acc, c) => acc + (Number(c.activeVms) || 0), 0);
    const totalCu = Number(ps.colabTotalComputeUnits || 0);
    const colabChips = el('div', { className: 'zf-res-chips' });
    for (const prof of colabList.map((c) => c.profile)) {
      const c = colabBy[prof];
      if (!c || !c.hasAdc) {
        colabChips.appendChild(el('span', { className: 'zf-rchip miss', title: `${prof}: Colab ADC login missing — click Setup Gaps for command`, text: `${shortProf(prof)} NO ADC` }));
      } else if (c.liveErr) {
        colabChips.appendChild(el('span', { className: 'zf-rchip warn', title: `${prof}: ${c.liveErr}`, text: `${shortProf(prof)} ERR` }));
      } else {
        const act = Number(c.activeVms || 0);
        const cls = act > 0 ? 'cu-busy' : 'cu';
        const tip = `${prof}${c.email ? ' (' + c.email + ')' : ''} · ${formatCu(c.balanceUnits)} CU · ${act} active · rate ${c.usageRatePerHr == null ? '?' : c.usageRatePerHr}/hr`;
        colabChips.appendChild(el('span', { className: `zf-rchip ${cls}`, title: tip, text: `${shortProf(prof)} ${formatCu(c.balanceUnits)} · ${act} active` }));
      }
    }
    resGridEl.appendChild(
      el(
        'div',
        { className: 'zf-res-card compute' },
        el(
          'div',
          { className: 'zf-res-hdr' },
          el('div', { className: 'zf-res-title' }, el('span', { text: 'Colab · High-Mem Compute' }), el('span', { className: 'zf-lane-tag compute', text: 'Non-PMU' })),
          el('span', { className: 'zf-res-sub', text: lanes.colab === false ? 'DISABLED' : `${totalActiveVms} active · ${formatCu(totalCu)} CU` })
        ),
        colabChips
      )
    );
    });
  }

  function renderAll() {
    preserveScroll(() => {
      renderTopBar();
      renderAccounts();
      renderResources();
      renderControlsBar();
      renderSessions();
      renderLogs();
      renderModals();
    });
  }

  function renderControlsBar() {
    const accts = Object.values(state.accounts).sort((a, b) => a.acct - b.acct);
    if (!controlsMounted) {
      clearNode(controlsBarEl);
      acctSelEl = el('select', {
        className: 'zf-select',
        onChange: (e) => {
          state.settings.filterAcct = e.target.value;
          renderSessions();
        },
      });
      projSelEl = el('select', {
        className: 'zf-select',
        onChange: (e) => {
          state.settings.filterProj = e.target.value;
          renderSessions();
        },
      });
      const searchInput = el('input', {
        className: 'zf-input',
        placeholder: 'Filter worker, project, or status…',
        value: state.settings.search,
        style: { minWidth: '210px' },
        onInput: (e) => {
          state.settings.search = e.target.value;
          renderSessions();
        },
      });
      freeSlotsBtnEl = el('button', {
        className: 'zf-btn',
        text: 'Show free slots',
        onClick: () => {
          state.settings.showFreeSlots = !state.settings.showFreeSlots;
          if (!state.settings.showFreeSlots && (state.settings.filterKind === 'FREE' || state.settings.filterKind === 'COOLDOWN')) {
            state.settings.filterKind = 'ALL';
          }
          renderTopBar();
          renderControlsBar();
          renderSessions();
        },
      });
      controlsBarEl.append(acctSelEl, projSelEl, searchInput, freeSlotsBtnEl);
      controlsMounted = true;
    }
    if (freeSlotsBtnEl) {
      const showing = Boolean(state.settings.showFreeSlots);
      freeSlotsBtnEl.textContent = showing ? 'Hide free slots' : 'Show free slots';
      freeSlotsBtnEl.className = showing ? 'zf-btn primary' : 'zf-btn';
      freeSlotsBtnEl.title = showing ? 'Hide free slot tiles' : 'Show free slot tiles';
    }
    if (acctSelEl) {
      const curVal = state.settings.filterAcct;
      clearNode(acctSelEl);
      acctSelEl.appendChild(el('option', { value: 'ALL', text: 'All Accounts' }));
      for (const a of accts) {
        if (!a.isDasher) {
          acctSelEl.appendChild(el('option', { value: String(a.acct), text: `u/${a.acct} (${a.planLabel})` }));
        }
      }
      acctSelEl.value = curVal;
    }
    if (projSelEl) {
      const curProj = state.settings.filterProj || 'ALL';
      const projSet = new Set();
      for (const s of Object.values(state.sessions)) {
        if (s.convId && s.project) projSet.add(String(s.project));
      }
      clearNode(projSelEl);
      projSelEl.appendChild(el('option', { value: 'ALL', text: 'All Projects' }));
      projSelEl.appendChild(el('option', { value: '__FREE__', text: 'Unnamed / Free' }));
      for (const p of [...projSet].sort()) {
        projSelEl.appendChild(el('option', { value: p, text: `Project: ${p}` }));
      }
      projSelEl.value = [...projSelEl.options].some((o) => o.value === curProj) ? curProj : 'ALL';
      state.settings.filterProj = projSelEl.value;
    }
  }

  function statusLineForSession(s, silentStr) {
    if (!s.convId || s.kind === 'FREE') {
      return { text: 'No active session — available to claim', isIdle: true };
    }
    if (s.kind === 'IDLE' || s.kind === 'DONE+DL') {
      return { text: 'Done + output downloaded; idle', isIdle: true };
    }
    if (s.kind === 'APPROVAL') {
      return { text: 'Waiting for confirmation approval…', isIdle: false };
    }
    if (s.kind === 'RESUME') {
      return { text: 'Paused — awaiting resume', isIdle: false };
    }
    if (s.kind === 'ZOMBIE') {
      return { text: `Stalled (${silentStr}) · ${s.lastStep || 'no recent status'}`, isIdle: false };
    }
    if (s.kind === 'WORKING') {
      return {
        text: s.lastStep ? `Step ${s.stepCount || 0} · ${s.lastStep}` : 'Working — awaiting first status update…',
        isIdle: false,
      };
    }
    if (s.err) return { text: `Backend error: ${s.err}`, isIdle: false };
    return { text: s.lastStep || 'Idle', isIdle: true };
  }

  function svcChipClass(svc) {
    if (svc === 'pi-api-key') return 'pi-api';
    if (svc === 'pi-oauth') return 'pi-oauth';
    if (svc === 'agy') return 'agy';
    return 'colab';
  }

  function renderResourceWorkerCard(w, isCompute) {
    const nowSec = Math.floor(Date.now() / 1000);
    const kind = w.kind === 'DONE' ? 'FREE' : (w.kind || 'FREE');
    const cssKind = String(kind).replace('+', '-');
    const ageStr = w.updatedTs ? fmtDur(Math.max(0, nowSec - Number(w.updatedTs))) : '—';
    const showProj = Boolean(w.project && kind === 'WORKING');
    const lineText = w.statusLine || (isCompute ? 'Ready for non-PMU cloud compute' : 'Ready');
    const isIdle = kind === 'IDLE' || kind === 'FREE' || kind === 'COOLDOWN';
    const titleName = isCompute ? (w.session || w.name || w.profile) : (w.name || w.profile);
    const shortChip = isCompute
      ? `Colab · ${shortProf(w.profile)}`
      : `${w.serviceLabel || w.service}`;
    return el(
      'div',
      { className: `zf-sess-card${isCompute ? ' compute-card' : ''} kind-${cssKind}` },
      el(
        'div',
        { className: 'zf-sess-hdr' },
        el(
          'div',
          { className: 'zf-sess-left' },
          el('span', { className: `zf-svc-chip ${svcChipClass(w.service)}`, text: shortChip }),
          el('span', { className: 'zf-sess-name', text: isCompute ? titleName : shortProf(titleName), title: `${w.service}: ${titleName}` }),
          showProj
            ? el('span', {
                className: 'zf-proj-badge',
                style: projectBadgeStyle(w.project),
                text: w.project,
                title: `Project: ${w.project}`,
              })
            : null
        ),
        el(
          'div',
          { className: 'zf-sess-right' },
          el('span', { className: `zf-state-badge zf-st-${cssKind}`, text: kind }),
          el('button', {
            className: 'zf-btn xs',
            text: 'Inspect',
            onClick: () => {
              state.inspectResourceWorker = w;
              renderModals();
            },
          })
        )
      ),
      el('div', { className: `zf-step-line${isIdle ? ' idle' : ''}`, text: lineText, title: lineText }),
      el(
        'div',
        { className: 'zf-sess-meta' },
        el('span', { text: w.meta || (isCompute ? w.shape || 'Colab high-mem' : w.lane || '') }),
        el('span', { text: isCompute ? (w.shape || 'non-PMU') : (w.model || `updated ${ageStr} ago`) })
      )
    );
  }

  function renderComputeWorkers() {
    clearNode(computeGridEl);
    clearNode(computeMetaEl);
    const list = Array.isArray(state.resources?.computeWorkers) ? state.resources.computeWorkers : [];
    const q = state.settings.search.trim().toLowerCase();
    const workingCnt = list.filter((w) => w.kind === 'WORKING').length;
    const warmVms = list.filter((w) => Boolean(w.session)).length;
    const totalCu = Number(state.resources?.prioritySummary?.colabTotalComputeUnits || 0);
    const maxVms = Number(state.resources?.prioritySummary?.colabMaxHighMemVms || 0);
    computeMetaEl.textContent = `${workingCnt} working · ${warmVms}/${maxVms || 40} active high-mem VMs · ${formatCu(totalCu)} CU · Non-PMU`;

    const orderRank = { WORKING: 0, ERROR: 1, IDLE: 2, FREE: 3 };
    const includeFree =
      Boolean(state.settings.showFreeSlots) ||
      state.settings.filterKind === 'FREE' ||
      state.settings.filterProj === '__FREE__';
    let hiddenFreeCompute = 0;
    const filtered = list
      .filter((w) => {
        if (!includeFree && w.kind === 'FREE') {
          hiddenFreeCompute++;
          return false;
        }
        if (q) {
          const hay = `colab ${w.profile || ''} ${w.session || ''} ${w.name || ''} ${w.statusLine || ''} ${w.meta || ''}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      })
      .sort((a, b) => {
        const ra = orderRank[a.kind] ?? 9;
        const rb = orderRank[b.kind] ?? 9;
        if (ra !== rb) return ra - rb;
        return String(a.id).localeCompare(String(b.id));
      });

    if (!filtered.length) {
      const emptyMsg =
        !includeFree && hiddenFreeCompute > 0
          ? `No active computational workers (${hiddenFreeCompute} free slot${hiddenFreeCompute === 1 ? '' : 's'} hidden — click "Show free slots" to view).`
          : list.length
          ? 'No computational workers match the active search.'
          : 'No Colab computational workers seeded yet — run fleet_resources.py survey --push-panel.';
      computeGridEl.appendChild(el('div', { style: { color: '#64748b', padding: '10px' }, text: emptyMsg }));
      return;
    }
    for (const w of filtered) {
      computeGridEl.appendChild(renderResourceWorkerCard(w, true));
    }
  }

  function renderSessions() {
    return preserveScroll(() => {
    clearNode(sessGridEl);
    const extraLlmAll = Array.isArray(state.resources?.llmWorkers) ? state.resources.llmWorkers : [];
    const pollAgeEl = document.getElementById('zf-poll-age');
    if (pollAgeEl) {
      const webCnt = Object.keys(state.sessions).length;
      const syncStr = state.lastSessionPollTs
        ? `Synced ${fmtDur((Date.now() - state.lastSessionPollTs) / 1000)} ago`
        : 'Syncing…';
      pollAgeEl.textContent = `${webCnt} Web UI · ${extraLlmAll.length} CLI/API (pi + agy) · ${syncStr}`;
    }

    const q = state.settings.search.trim().toLowerCase();
    const fp = state.settings.filterProj || 'ALL';
    const includeFree =
      Boolean(state.settings.showFreeSlots) ||
      state.settings.filterKind === 'FREE' ||
      state.settings.filterKind === 'COOLDOWN' ||
      fp === '__FREE__';
    let hiddenFreeLlm = 0;
    const orderRank = { APPROVAL: 0, ZOMBIE: 1, RESUME: 2, WORKING: 3, 'DONE+DL': 4, ERROR: 5, IDLE: 6, COOLDOWN: 7, FREE: 8, UNKNOWN: 9 };
    const list = Object.values(state.sessions)
      .filter((s) => {
        if (!includeFree && (!s.convId || s.kind === 'FREE')) {
          hiddenFreeLlm++;
          return false;
        }
        if (state.settings.filterKind !== 'ALL' && s.kind !== state.settings.filterKind) return false;
        if (state.settings.filterAcct !== 'ALL' && String(s.acct) !== state.settings.filterAcct) return false;
        if (fp === '__FREE__') {
          if (s.convId && s.project) return false;
        } else if (fp !== 'ALL') {
          if (!s.convId || s.project !== fp) return false;
        }
        if (q) {
          const hay = `${s.name} ${s.project || ''} ${s.title || ''} ${s.convId || ''} ${s.lastStep || ''}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      })
      .sort((a, b) => {
        const ra = orderRank[a.kind] ?? 9;
        const rb = orderRank[b.kind] ?? 9;
        if (ra !== rb) return ra - rb;
        if (a.acct !== b.acct) return a.acct - b.acct;
        return String(a.name).localeCompare(String(b.name));
      });

    const filteredExtraLlm = extraLlmAll
      .filter((w) => {
        if (state.settings.filterAcct !== 'ALL') return false;
        const wk = w.kind === 'DONE' ? 'FREE' : w.kind;
        if (!includeFree && (wk === 'FREE' || wk === 'COOLDOWN')) {
          hiddenFreeLlm++;
          return false;
        }
        if (state.settings.filterKind !== 'ALL' && wk !== state.settings.filterKind) return false;
        if (fp === '__FREE__') {
          if (w.project && wk === 'WORKING') return false;
        } else if (fp !== 'ALL') {
          if (!w.project || w.project !== fp) return false;
        }
        if (q) {
          const hay = `${w.service || ''} ${w.serviceLabel || ''} ${w.profile || ''} ${w.name || ''} ${w.project || ''} ${w.statusLine || ''} ${w.model || ''} ${w.meta || ''}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      })
      .sort((a, b) => {
        const ka = a.kind === 'DONE' ? 'FREE' : a.kind;
        const kb = b.kind === 'DONE' ? 'FREE' : b.kind;
        const ra = orderRank[ka] ?? 9;
        const rb = orderRank[kb] ?? 9;
        if (ra !== rb) return ra - rb;
        const svcOrd = { 'pi-api-key': 0, 'pi-oauth': 1, agy: 2 };
        const sa = svcOrd[a.service] ?? 9;
        const sb = svcOrd[b.service] ?? 9;
        if (sa !== sb) return sa - sb;
        return String(a.profile).localeCompare(String(b.profile));
      });

    if (!list.length && !filteredExtraLlm.length) {
      const emptyLlmMsg =
        !includeFree && hiddenFreeLlm > 0
          ? `No active LLM workers (${hiddenFreeLlm} free slot${hiddenFreeLlm === 1 ? '' : 's'} hidden — click "Show free slots" to view).`
          : 'No LLM workers match the active filter.';
      sessGridEl.appendChild(el('div', { style: { color: '#64748b', padding: '10px' }, text: emptyLlmMsg }));
      renderComputeWorkers();
      return;
    }

    // Active (WORKING) CLI/API LLM workers appear right alongside active Web UI workers; idle/free CLI/API boxes follow Web UI slots
    const activeExtraLlm = filteredExtraLlm.filter((w) => w.kind === 'WORKING');
    const otherExtraLlm = filteredExtraLlm.filter((w) => w.kind !== 'WORKING');
    for (const w of activeExtraLlm) {
      sessGridEl.appendChild(renderResourceWorkerCard(w, false));
    }

    const nowSec = Math.floor(Date.now() / 1000);
    for (const s of list) {
      const key = s.storageKey || slotKeyFor(s.acct, s.convId, s.name, s.surface);
      const cssKind = s.kind.replace('+', '-');
      const silentStr = s.lastChangeTs ? fmtDur(nowSec - s.lastChangeTs) : '—';
      const line = statusLineForSession(s, silentStr);
      const showProj = Boolean(s.convId && s.kind !== 'FREE' && s.project);

      const card = el(
        'div',
        { className: `zf-sess-card kind-${cssKind}` },
        el(
          'div',
          { className: 'zf-sess-hdr' },
          el(
            'div',
            { className: 'zf-sess-left' },
            el('span', { className: 'zf-acct-chip', text: state.identityMode ? `${s.surface === 'enterprise' ? 'ENT' : 'CON'} u/${s.acct}` : `u/${s.acct}` }),
            el('span', { className: 'zf-sess-name', text: s.name || (s.convId ? s.convId.slice(0, 8) : 'slot'), title: s.convId || 'No active session' }),
            showProj
              ? el('span', {
                  className: 'zf-proj-badge',
                  style: projectBadgeStyle(s.project),
                  text: s.project,
                  title: `Project: ${s.project}`,
                })
              : null
          ),
          el(
            'div',
            { className: 'zf-sess-right' },
            s.draining ? el('span', { className: 'zf-state-badge zf-st-DRAIN', text: 'Draining' }) : null,
            Array.isArray(s.artifacts) && s.artifacts.length > 0
              ? el('span', { className: 'zf-state-badge zf-st-DONE-DL', text: `${s.artifacts.length} file${s.artifacts.length === 1 ? '' : 's'}` })
              : null,
            el('span', { className: `zf-state-badge zf-st-${cssKind}`, text: s.kind }),
            state.identityMode && s.convId && s.accountKey && s.kind === 'WORKING'
              ? el('button', {
                  className: 'zf-btn xs warn',
                  text: 'Abort',
                  onClick: () => queueIdentityAction({ type: 'ABORT_WORKER', acct: s.acct, accountKey: s.accountKey, name: s.name, convId: s.convId }),
                })
              : null,
            s.convId
              ? el('button', {
                  className: 'zf-btn xs',
                  text: 'Inspect',
                  onClick: () => {
                    state.drawerKey = key;
                    state.confirmReleaseKey = null;
                    renderModals();
                    if (!state.identityMode) {
                      pollAllSessions(key).catch(() => {});
                      fetchSessionFullHistory(key).catch(() => {});
                    }
                  },
                })
              : null
          )
        ),
        el('div', { className: `zf-step-line${line.isIdle ? ' idle' : ''}`, text: line.text, title: line.text }),
        el(
          'div',
          { className: 'zf-sess-meta' },
          el('span', {
            text:
              !s.convId || s.kind === 'FREE'
                ? 'Ready for any agy session'
                : s.kind === 'WORKING'
                ? `Step ${s.stepCount || 0} · updated ${silentStr} ago`
                : `Updated ${silentStr} ago`,
          }),
          el('span', { text: s.convId ? s.convId.slice(0, 8) : 'unnamed' })
        )
      );
      sessGridEl.appendChild(card);
    }

    for (const w of otherExtraLlm) {
      sessGridEl.appendChild(renderResourceWorkerCard(w, false));
    }
    renderComputeWorkers();
    });
  }

  function renderLogs() {
    return preserveScroll(() => {
    clearNode(logPanelEl);
    for (const row of state.logs.slice(0, 60)) {
      logPanelEl.appendChild(
        el(
          'div',
          { className: 'zf-log-row' },
          el('span', { className: 'zf-log-ts', text: row.ts }),
          el('span', { className: `zf-log-${row.level}`, text: row.msg })
        )
      );
    }
    });
  }

  function renderModals() {
    return preserveScroll(() => {
    clearNode(modalLayerEl);

    if (state.captchaGate.active) {
      const overlay = el(
        'div',
        { className: 'zf-overlay' },
        el(
          'div',
          { className: 'zf-modal captcha' },
          el('div', { style: { fontSize: '15px', fontWeight: 700, color: '#f87171' }, text: 'CAPTCHA Verification Required' }),
          el('div', {
            style: { color: '#cbd5e1' },
            text: `Verification triggered on u/${state.captchaGate.acct} (${state.captchaGate.reason}). Polling is paused. Open the challenge window, complete the CAPTCHA, and the Fleet Panel will resume automatically.`,
          }),
          el('div', { style: { fontFamily: 'monospace', fontSize: '11.5px', color: '#93c5fd' }, text: state.captchaGate.url }),
          el(
            'div',
            { style: { display: 'flex', gap: '8px', justifyContent: 'flex-end', marginTop: '4px' } },
            el('button', { className: 'zf-btn primary', text: 'Open CAPTCHA Challenge', onClick: () => openCaptchaPopup() }),
            el('button', { className: 'zf-btn ok', text: 'CAPTCHA Cleared — Resume', onClick: () => clearCaptchaGate() })
          )
        )
      );
      modalLayerEl.appendChild(overlay);
      return;
    }

    if (state.showGapsModal && state.resources) {
      const gaps = Array.isArray(state.resources.setupGaps) ? state.resources.setupGaps : [];
      const overlay = el(
        'div',
        { className: 'zf-overlay', onClick: (e) => { if (e.target === overlay) { state.showGapsModal = false; renderModals(); } } },
        el(
          'div',
          { className: 'zf-modal' },
          el(
            'div',
            { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' } },
            el('div', { style: { fontSize: '14px', fontWeight: 700, color: '#fcd34d' }, text: `Multi-Resource Setup Gaps (${gaps.length})` }),
            el('button', { className: 'zf-btn xs', text: 'Close', onClick: () => { state.showGapsModal = false; renderModals(); } })
          ),
          ...(gaps.length === 0
            ? [el('div', { style: { color: '#6ee7b7', fontSize: '12px' }, text: 'All Ultra accounts are configured across every LLM and Compute resource.' })]
            : gaps.map((g) =>
                el(
                  'div',
                  { className: 'zf-gap-item' },
                  el(
                    'div',
                    { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' } },
                    el('span', { style: { fontSize: '11.5px', fontWeight: 700, color: '#e2e8f0' }, text: `[${g.service || '?'}] ${g.profile ? g.profile + ' — ' : ''}${g.reason || ''}` }),
                    el('button', {
                      className: 'zf-btn xs',
                      text: 'Copy Cmd',
                      onClick: () => {
                        try { navigator.clipboard.writeText(String(g.command || '')); addLog('ok', `Copied login command for ${g.service}${g.profile ? ' ' + g.profile : ''}`); } catch (_) {}
                      },
                    })
                  ),
                  el('pre', { className: 'zf-pre', style: { maxHeight: '72px' }, text: String(g.command || '') }),
                  ...(g.service === 'colab'
                    ? [el('div', { style: { fontSize: '10.5px', color: '#94a3b8', marginTop: '4px' }, text: 'Note: Ignore gcloud\'s harmless "Cannot find a quota project to add to ADC" warning — do not run set-quota-project (Colab uses the consumer colaboratory scope directly).' })]
                    : [])
                )
              ))
        )
      );
      modalLayerEl.appendChild(overlay);
      return;
    }

    if (state.showPendingModal) {
      const ops = Array.isArray(state.pendingCreations) ? state.pendingCreations : [];
      const overlay = el(
        'div',
        { className: 'zf-overlay', onClick: (e) => { if (e.target === overlay) { state.showPendingModal = false; renderModals(); } } },
        el(
          'div',
          { className: 'zf-modal' },
          el(
            'div',
            { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' } },
            el('div', { style: { fontSize: '14px', fontWeight: 700, color: '#fcd34d' }, text: `Pending Creations (${ops.length})` }),
            el(
              'div',
              { style: { display: 'flex', gap: '6px' } },
              el('button', {
                className: 'zf-btn xs',
                text: 'Check Remote',
                onClick: () => queueIdentityAction({ type: 'RECONCILE_INSPECT' }),
              }),
              el('button', { className: 'zf-btn xs', text: 'Close', onClick: () => { state.showPendingModal = false; renderModals(); } })
            )
          ),
          ...(ops.length === 0
            ? [el('div', { style: { color: '#6ee7b7', fontSize: '12px' }, text: 'No unresolved operations.' })]
            : ops.map((op) =>
                el(
                  'div',
                  { className: 'zf-gap-item' },
                  el(
                    'div',
                    { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' } },
                    el('span', { style: { fontSize: '11.5px', fontWeight: 700, color: '#e2e8f0' },
                      text: `${op.name || '?'} · u/${op.acct ?? '?'} (${op.surface || '?'}) · ${op.kind || 'create'} [${op.status || '?'}]` }),
                    el('button', {
                      className: 'zf-btn xs warn',
                      text: 'Mark Failed / Clear',
                      onClick: () => queueIdentityAction({ type: 'RECONCILE_CLEAR', operationId: op.operationId }),
                    })
                  ),
                  el('div', { style: { fontSize: '10.5px', color: '#94a3b8' },
                    text: `op=${op.operationId || '?'} · error=${op.error || 'none'} · taskId=${op.taskId || 'none'}` })
                )
              ))
        )
      );
      modalLayerEl.appendChild(overlay);
      return;
    }

    if (state.newWorkerModalAcct !== null && state.accounts[state.newWorkerModalAcct]) {
      const a = state.accounts[state.newWorkerModalAcct];
      const enterprise = a.surface === 'enterprise';
      const verified = Array.isArray(a.models) ? a.models.map((m) => (typeof m === 'string' ? m : (m.title || m.name || ''))).filter(Boolean) : [];
      const modelSel = el('select', { className: 'zf-select' },
        ...(verified.length ? verified : ['4 Neon', '4 Hydrogen', 'Auto']).map((m) => el('option', { value: m, text: m }))
      );
      const effortSel = el('select', { className: 'zf-select' },
        el('option', { value: 'high', text: 'high' }),
        el('option', { value: 'medium', text: 'medium' }),
        el('option', { value: 'low', text: 'low' })
      );
      const approvalSel = el('select', { className: 'zf-select' },
        el('option', { value: 'ASK', text: 'ASK (default)' }),
        el('option', { value: 'AUTO', text: 'AUTO' }),
        el('option', { value: 'ALWAYS_APPROVE', text: 'ALWAYS_APPROVE' })
      );
      const projectIn = el('input', { className: 'zf-input', placeholder: 'Project name (e.g. demo)', value: '' });
      const nameIn = el('input', { className: 'zf-input', placeholder: 'Optional worker name', value: '' });
      const promptIn = el('textarea', {
        className: 'zf-input',
        placeholder: 'Task prompt for the new identity-bound worker…',
        style: { width: '100%', minHeight: '96px', resize: 'vertical' },
      });
      const overlay = el(
        'div',
        { className: 'zf-overlay', onClick: (e) => { if (e.target === overlay) { state.newWorkerModalAcct = null; renderModals(); } } },
        el(
          'div',
          { className: 'zf-modal' },
          el(
            'div',
            { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' } },
            el('div', { style: { fontSize: '14px', fontWeight: 700 }, text: `New Worker · ${enterprise ? 'Enterprise' : 'Consumer'} u/${a.acct}` }),
            el('button', { className: 'zf-btn xs', text: 'Close', onClick: () => { state.newWorkerModalAcct = null; renderModals(); } })
          ),
          el('div', { style: { display: 'flex', gap: '8px', flexWrap: 'wrap' } },
            modelSel, effortSel, enterprise ? approvalSel : null, projectIn, nameIn
          ),
          promptIn,
          el(
            'div',
            { style: { display: 'flex', justifyContent: 'flex-end', gap: '8px' } },
            el('button', { className: 'zf-btn', text: 'Cancel', onClick: () => { state.newWorkerModalAcct = null; renderModals(); } }),
            el('button', {
              className: 'zf-btn primary',
              text: 'Launch Worker',
              onClick: () => {
                const ptxt = String(promptIn.value || '').trim();
                if (!ptxt) { addLog('warn', 'Enter a prompt before launching.'); return; }
                queueIdentityAction({
                  type: 'NEW_WORKER',
                  acct: a.acct,
                  accountKey: a.accountKey,
                  model: modelSel.value,
                  effort: effortSel.value,
                  approval: enterprise ? approvalSel.value : undefined,
                  project: String(projectIn.value || '').trim() || undefined,
                  name: String(nameIn.value || '').trim() || undefined,
                  prompt: ptxt,
                });
                state.newWorkerModalAcct = null;
                renderModals();
              },
            })
          )
        )
      );
      modalLayerEl.appendChild(overlay);
      return;
    }

    if (state.inspectResourceWorker) {
      const w = state.inspectResourceWorker;
      const overlay = el(
        'div',
        { className: 'zf-overlay', onClick: (e) => { if (e.target === overlay) { state.inspectResourceWorker = null; renderModals(); } } },
        el(
          'div',
          { className: 'zf-modal' },
          el(
            'div',
            { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' } },
            el('div', { style: { fontSize: '14px', fontWeight: 700 }, text: `${w.serviceLabel || w.service} · ${w.session || w.name || w.profile} [${w.kind}]` }),
            el('button', { className: 'zf-btn xs', text: 'Close', onClick: () => { state.inspectResourceWorker = null; renderModals(); } })
          ),
          el('div', { style: { fontSize: '11.5px', color: '#94a3b8' }, text: `${w.meta || ''}${w.model ? ' · ' + w.model : ''}${w.shape ? ' · ' + w.shape : ''}` }),
          el('pre', { className: 'zf-pre', text: JSON.stringify(w, null, 2) })
        )
      );
      modalLayerEl.appendChild(overlay);
      return;
    }

    if (state.drawerKey && state.sessions[state.drawerKey]) {
      const s = state.sessions[state.drawerKey];
      const drawerKeySnap = state.drawerKey;
      const displaySteps = Array.isArray(s.steps) ? s.steps.slice() : [];
      const reportedCount = Number(s.stepCount || 0);
      if (s.lastStep && reportedCount > 0) {
        const hasReportedIdx = displaySteps.some((st) => Number(st.idx) === reportedCount);
        const lastRec = displaySteps.length > 0 ? displaySteps[displaySteps.length - 1] : null;
        if (!hasReportedIdx && (!lastRec || lastRec.title !== s.lastStep || reportedCount > Number(lastRec.idx || 0))) {
          displaySteps.push({ idx: reportedCount, title: s.lastStep });
        }
      }
      const totalStepCount = Math.max(reportedCount, displaySteps.length);

      // Merge current turn live state into the worker's chronological history without mutating order
      const curTurnSnap = makeTurnHistoryEntry({
        ...s,
        steps: displaySteps,
        stepCount: totalStepCount,
      });
      const historyList = mergeWorkerHistory(s.history, curTurnSnap ? [curTurnSnap] : []);
      const turnItems = historyList.filter((h) => h.type === 'turn');
      const actionItems = historyList.filter((h) => h.type === 'action');
      const cumulativeSteps = turnItems.reduce(
        (acc, t) => acc + Math.max(Number(t.stepCount || 0), Array.isArray(t.steps) ? t.steps.length : 0),
        0
      );

      const fmtHistTs = (tsSec) => {
        const n = Number(tsSec || 0);
        if (!n) return '—';
        try {
          return new Date(n * 1000).toLocaleTimeString('en-US', { hour12: false });
        } catch (_) {
          return String(n);
        }
      };

      const actionTone = (act) => {
        const a = String(act || '').toLowerCase();
        if (a.includes('manual') || a === 'note') return 'act-manual';
        if (a.includes('resume') || a.includes('continue') || a.includes('backoff') || a.includes('hold')) return 'act-resume';
        if (a.includes('deny') || a.includes('abort') || a.includes('zombie') || a.includes('janitor')) return 'act-danger';
        if (a.includes('approve') || a.includes('download') || a.includes('ack') || a.includes('start') || a.includes('new_worker')) return 'act-approve';
        return '';
      };

      let turnNum = 0;
      const historyNodes = historyList.map((item) => {
        if (item.type === 'action') {
          const tone = actionTone(item.action);
          return el(
            'div',
            { className: `zf-hist-item action ${tone}` },
            el(
              'div',
              { className: 'zf-hist-hdr' },
              el(
                'div',
                { style: { display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' } },
                el('span', { className: `zf-hist-tag ${tone}`, text: `${item.actor || 'system'} · ${item.action || 'action'}` }),
                el('span', { className: 'zf-hist-title', text: item.summary || item.action || 'Action' })
              ),
              el('span', { className: 'zf-hist-ts', text: fmtHistTs(item.ts) })
            ),
            item.detail ? el('div', { className: 'zf-hist-sub', text: item.detail }) : null
          );
        }
        turnNum += 1;
        const isCurrent = Boolean(s.respId && item.respId && String(item.respId) === String(s.respId));
        const tSteps = Array.isArray(item.steps) ? item.steps : [];
        const tCount = Math.max(Number(item.stepCount || 0), tSteps.length);
        const tStepsStr = tSteps.map((st) => `${st.idx}. ${st.title}`).join('\n');
        const tOut = String(item.respFull || item.respTail || '').trim();
        const turnKey = String(item.respId || `turn_${turnNum}`);
        return el(
          'div',
          { className: `zf-hist-item turn${isCurrent ? ' current' : ''}` },
          el(
            'div',
            { className: 'zf-hist-hdr' },
            el(
              'div',
              { style: { display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' } },
              el('span', { className: 'zf-hist-tag', text: isCurrent ? `Turn ${turnNum} · CURRENT` : `Turn ${turnNum}` }),
              el('span', {
                className: 'zf-hist-title',
                text: `${item.respId || '—'} · ${item.kind || 'DONE'} · ${tCount} step${tCount === 1 ? '' : 's'}`,
              }),
              item.zipNames && item.zipNames.length
                ? el('span', { className: 'zf-hist-sub', text: `zips: ${item.zipNames.join(', ')}` })
                : null
            ),
            el('span', { className: 'zf-hist-ts', text: fmtHistTs(item.ts) })
          ),
          item.promptHead
            ? el('div', { className: 'zf-hist-sub', text: `Prompt: ${item.promptHead.replace(/\s+/g, ' ').trim()}` })
            : null,
          tStepsStr
            ? el('pre', { className: 'zf-pre', 'data-scroll-key': `${turnKey}:steps`, style: { maxHeight: '220px' }, text: tStepsStr })
            : null,
          tOut
            ? el('pre', { className: 'zf-pre', 'data-scroll-key': `${turnKey}:out`, style: { maxHeight: '150px', color: '#94a3b8' }, text: tOut })
            : null
        );
      });

      const noteInput = el('input', {
        className: 'zf-input',
        'data-note-input': '1',
        placeholder: 'Log manual action (e.g. Manually clicked Continue after VM pause)…',
        style: { flex: '1', minWidth: '220px' },
      });

      const addManualAction = (actTag, defaultSummary) => {
        const txt = String(noteInput.value || '').trim() || defaultSummary;
        noteInput.value = '';
        recordSessionAction(s, {
          action: actTag,
          actor: 'user',
          summary: txt,
        });
        persistState();
        addLog('info', `Logged ${actTag} on ${s.name}: ${txt}`);
        renderModals();
      };

      const identityControls = [];
      if (state.identityMode && s.accountKey && s.convId) {
        const isConfirmingRelease = state.confirmReleaseKey === drawerKeySnap;
        const followIn = el('input', {
          className: 'zf-input',
          placeholder: 'Send follow-up prompt (preserves task context)…',
          style: { flex: '1', minWidth: '220px' },
        });
        identityControls.push(
          el(
            'div',
            { style: { display: 'flex', gap: '6px', flexWrap: 'wrap', alignItems: 'center', flexShrink: '0', paddingBottom: '6px', borderBottom: '1px solid #1f2937' } },
            el('button', {
              className: 'zf-btn xs primary',
              text: 'Fetch Full Result',
              onClick: () => queueIdentityAction({ type: 'FETCH_RESULT', acct: s.acct, accountKey: s.accountKey, name: s.name, convId: s.convId }),
            }),
            s.kind === 'WORKING'
              ? el('button', {
                  className: 'zf-btn xs warn',
                  text: 'Abort',
                  onClick: () => queueIdentityAction({ type: 'ABORT_WORKER', acct: s.acct, accountKey: s.accountKey, name: s.name, convId: s.convId }),
                })
              : null,
            el('button', {
              className: isConfirmingRelease ? 'zf-btn xs warn' : 'zf-btn xs',
              text: isConfirmingRelease ? 'Confirm Release' : 'Release',
              onClick: () => {
                if (!isConfirmingRelease) { state.confirmReleaseKey = drawerKeySnap; renderModals(); return; }
                state.confirmReleaseKey = null;
                queueIdentityAction({ type: 'RELEASE_WORKER', acct: s.acct, accountKey: s.accountKey, name: s.name, convId: s.convId });
              },
            }),
            s.completeness
              ? el('span', { className: 'zf-hist-tag', text: `${s.resultSource || 'result'} · ${s.completeness}` })
              : null
          )
        );
        if (s.respFull) {
          identityControls.push(
            el('pre', { className: 'zf-pre', style: { maxHeight: '180px', flexShrink: '0' }, text: String(s.respFull) })
          );
        }
        const artList = Array.isArray(s.artifacts) ? s.artifacts : [];
        if (artList.length > 0) {
          identityControls.push(
            el(
              'div',
              { style: { display: 'flex', gap: '6px', flexWrap: 'wrap', alignItems: 'center', flexShrink: '0' } },
              el('span', { style: { fontSize: '11px', color: '#94a3b8' }, text: 'Artifacts:' }),
              ...artList.map((art) =>
                el('button', {
                  className: 'zf-btn xs',
                  text: `Download ${art.name || art.path || 'file'}`,
                  onClick: () => queueIdentityAction({
                    type: 'DOWNLOAD_ARTIFACT', acct: s.acct, accountKey: s.accountKey,
                    name: s.name, convId: s.convId, artifactPath: art.path || undefined,
                  }),
                })
              )
            )
          );
        } else if (Array.isArray(s.dlUrls) && s.dlUrls.length > 0) {
          identityControls.push(
            el(
              'div',
              { style: { display: 'flex', gap: '6px', flexWrap: 'wrap', flexShrink: '0' } },
              el('button', {
                className: 'zf-btn xs',
                text: `Download Latest Deliverable`,
                onClick: () => queueIdentityAction({ type: 'DOWNLOAD_ARTIFACT', acct: s.acct, accountKey: s.accountKey, name: s.name, convId: s.convId }),
              })
            )
          );
        }
        if (s.kind === 'APPROVAL') {
          if (s.surface === 'enterprise') {
            identityControls.push(
              el('div', { style: { display: 'flex', gap: '6px', alignItems: 'center', flexShrink: '0' } },
                el('span', { style: { fontSize: '11px', color: '#fb923c' }, text: 'Enterprise requires approval before continuing.' }),
                el('button', {
                  className: 'zf-btn xs warn',
                  text: 'Approve Enterprise Action',
                  onClick: () => queueIdentityAction({ type: 'CONFIRM_APPROVAL', acct: s.acct, accountKey: s.accountKey, name: s.name, convId: s.convId }),
                })
              )
            );
          } else {
            const card = state.approvalCards[drawerKeySnap];
            identityControls.push(
              el('div', { className: 'zf-gap-item', style: { flexShrink: '0' } },
                el('div', { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center' } },
                  el('span', { style: { fontSize: '11px', color: '#fb923c', fontWeight: 700 }, text: 'Consumer Approval Card (explicit review required)' }),
                  el('button', {
                    className: 'zf-btn xs',
                    text: 'Inspect Approval Card',
                    onClick: () => queueIdentityAction({ type: 'INSPECT_APPROVAL_CARD', acct: s.acct, accountKey: s.accountKey, name: s.name, convId: s.convId }),
                  })
                ),
                card ? el('div', { style: { fontSize: '11px', color: '#e2e8f0', marginTop: '4px' }, text: `${card.header || ''} — ${card.body || ''}` }) : null,
                card ? el('div', { style: { fontSize: '10px', color: '#64748b' }, text: `fingerprint: ${card.fingerprint || '?'} · Verify action before clicking` }) : null,
                card && Array.isArray(card.actions)
                  ? el('div', { style: { display: 'flex', gap: '6px', flexWrap: 'wrap', marginTop: '4px' } },
                      ...card.actions.map((act, idx) =>
                        el('button', {
                          className: 'zf-btn xs warn',
                          text: `[${idx}] ${act.label || 'Action'}`,
                          onClick: () => queueIdentityAction({
                            type: 'CONFIRM_APPROVAL', acct: s.acct, accountKey: s.accountKey,
                            name: s.name, convId: s.convId, fingerprint: card.fingerprint, actionIndex: idx,
                          }),
                        })
                      )
                    )
                  : null
              )
            );
          }
        }
        if (s.kind !== 'WORKING') {
          identityControls.push(
            el('div', { style: { display: 'flex', gap: '6px', flexShrink: '0' } },
              followIn,
              el('button', {
                className: 'zf-btn xs primary',
                text: 'Send Follow-up',
                onClick: () => {
                  const txt = String(followIn.value || '').trim();
                  if (!txt) return;
                  followIn.value = '';
                  queueIdentityAction({ type: 'FOLLOWUP_PROMPT', acct: s.acct, accountKey: s.accountKey, name: s.name, convId: s.convId, prompt: txt });
                },
              })
            )
          );
        }
      }

      const overlay = el(
        'div',
        { className: 'zf-overlay', onClick: (e) => { if (e.target === overlay) { state.drawerKey = null; state.confirmReleaseKey = null; renderModals(); } } },
        el(
          'div',
          { className: 'zf-modal inspect' },
          el(
            'div',
            { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexShrink: '0' } },
            el('div', { style: { fontSize: '14px', fontWeight: 700 }, text: `${s.name} · u/${s.acct} · ${s.convId}` }),
            el(
              'div',
              { style: { display: 'flex', gap: '6px' } },
              el('button', {
                className: 'zf-btn xs',
                text: 'Refresh History',
                onClick: () => {
                  if (state.identityMode) {
                    queueIdentityAction({ type: 'FETCH_RESULT', acct: s.acct, accountKey: s.accountKey, name: s.name, convId: s.convId });
                  } else {
                    pollAllSessions(drawerKeySnap).catch(() => {});
                    fetchSessionFullHistory(drawerKeySnap).catch(() => {});
                  }
                },
              }),
              el('button', {
                className: 'zf-btn xs',
                text: 'Copy ID',
                onClick: () => { try { navigator.clipboard.writeText(s.convId); addLog('info', `Copied ${s.convId}`); } catch (_) {} },
              }),
              el('button', { className: 'zf-btn xs', text: 'Close', onClick: () => { state.drawerKey = null; state.confirmReleaseKey = null; renderModals(); } })
            )
          ),
          el('div', {
            style: { fontSize: '11.5px', color: '#94a3b8', flexShrink: '0' },
            text: `Project: ${s.project || 'unnamed'} · State: ${s.kind}${s.draining ? ' (DRAINING)' : ''} · Turns: ${turnItems.length} · Total Steps: ${cumulativeSteps} · Actions: ${actionItems.length} · respId: ${s.respId || '—'} · zips: ${(s.zipNames || []).join(', ') || 'none'}`,
          }),
          ...identityControls,
          el('div', {
            className: 'zf-section-title',
            style: { flexShrink: '0' },
            text: `Worker History & Action Log (${turnItems.length} turn${turnItems.length === 1 ? '' : 's'} · ${actionItems.length} action${actionItems.length === 1 ? '' : 's'})`,
          }),
          historyNodes.length
            ? el('div', { className: 'zf-hist-list' }, ...historyNodes)
            : el('div', { className: 'zf-hist-list' }, el('div', { className: 'zf-hist-sub', text: '(no history recorded yet)' })),
          el(
            'div',
            { className: 'zf-hist-note-row' },
            noteInput,
            el('button', {
              className: 'zf-btn xs warn',
              text: '+ Manual Resume',
              onClick: () => addManualAction('manual_resume', 'Manually resumed / continued worker'),
            }),
            el('button', {
              className: 'zf-btn xs',
              text: '+ Log Action',
              onClick: () => addManualAction('manual_action', 'Manual operator intervention'),
            })
          )
        )
      );
      modalLayerEl.appendChild(overlay);
    }
    });
  }

  // =========================================================================
  // 10. Timers & Public API (`window.__ZED_FLEET_PANEL__`)
  // =========================================================================
  function startSchedulers() {
    state.timers.push(
      window.setInterval(() => {
        if (!state.destroyed) {
          preserveScroll(() => {
            if (state.identityMode) renderTopBar();
            renderAccounts();
            renderSessions();
          });
        }
      }, 15000)
    );
    state.timers.push(
      window.setInterval(() => {
        if (!state.destroyed && !state.settings.paused && !state.captchaGate.active) {
          scanAllQuotas();
        }
      }, state.settings.quotaIntervalSec * 1000)
    );
    state.timers.push(
      window.setInterval(() => {
        if (!state.destroyed && !state.settings.paused && !state.captchaGate.active) {
          pollAllSessions();
        }
      }, state.settings.pollIntervalSec * 1000)
    );
  }

  function applyAckEntry(acct, convId, respId) {
    const key = `${Number(acct)}:${String(convId).replace(/^c_/, '')}`;
    const s = state.sessions[key];
    if (!s) return false;
    if (respId) s.ackedRespId = String(respId);
    if (s.kind === 'DONE+DL' || (s.candState && s.candState[0] === 2 && (!respId || s.respId === String(respId)))) {
      s.kind = 'IDLE';
      reconcileAccountPool(s.acct);
      return true;
    }
    return false;
  }

  let syncCh = null;
  try {
    syncCh = new BroadcastChannel('zed_fleet_sync_v1');
    syncCh.onmessage = (ev) => {
      const m = ev?.data;
      if (!m || typeof m !== 'object' || state.destroyed) return;
      // Legacy origin-local broadcasts do not carry a verified account identity.
      if (state.identityMode) return;
      if (m.type === 'ACK') {
        if (m.historyEvent && m.convId) {
          const ackKey = `${Number(m.acct)}:${String(m.convId).replace(/^c_/, '')}`;
          const ackS = state.sessions[ackKey];
          if (ackS) ackS.history = mergeWorkerHistory(ackS.history, [m.historyEvent]);
        }
        if (applyAckEntry(m.acct, m.convId, m.respId)) {
          addLog('ok', `Downloaded & marked idle: ${m.name || `u${m.acct}:${String(m.convId).slice(0, 6)}`}.`);
        }
        persistState();
        renderAll();
      } else if (m.type === 'WORKER_ACTION' && m.event && m.convId) {
        const actKey = `${Number(m.acct)}:${String(m.convId).replace(/^c_/, '')}`;
        const actS = state.sessions[actKey];
        if (actS) {
          actS.history = mergeWorkerHistory(archiveCurrentTurn(actS), [m.event]);
          persistState();
          if (state.drawerKey === actKey) renderModals();
        }
      } else if (m.type === 'SYNC_ACKED' && m.acked && typeof m.acked === 'object') {
        let changed = 0;
        for (const [k, info] of Object.entries(m.acked)) {
          const [a, cid] = k.split(':');
          if (cid && applyAckEntry(a, cid, info?.respId || info)) changed++;
        }
        if (changed > 0) {
          persistState();
          renderAll();
        }
      } else if (m.type === 'WORKER_RELEASED') {
        window.__ZED_FLEET_PANEL__?.releaseWorker?.(m.acct, m.name, m.oldConvId, m.newFreeName, m.dropSlot);
      } else if (m.type === 'PROMPT_STARTED') {
        const acct = Number(m.acct);
        const convId = String(m.convId || '').replace(/^c_/, '');
        const wName = String(m.name || `u${acct}_${convId.slice(0, 6)}`);
        const key = slotKeyFor(acct, convId, wName);
        // Remove any prior FREE slot or replaced oldConvId entry for the same worker name
        delete state.sessions[slotKeyFor(acct, null, wName)];
        if (m.oldConvId) delete state.sessions[slotKeyFor(acct, m.oldConvId, wName)];
        let s = state.sessions[key];
        const nowTs = Math.floor(Date.now() / 1000);
        if (!s && convId) {
          s = {
            acct,
            convId,
            name: wName,
            project: m.project ? String(m.project) : null,
            title: '',
            kind: 'WORKING',
            candState: [1],
            respId: m.respId ? String(m.respId) : null,
            promptHead: m.promptHead ? String(m.promptHead).slice(0, 200) : '',
            stepCount: 0,
            lastStep: 'Starting turn…',
            steps: [],
            respTail: '',
            respFull: '',
            dlUrls: [],
            zipNames: [],
            tsSec: nowTs,
            lastChangeTs: nowTs,
            firstSeenTs: nowTs,
            lastPollTs: nowTs,
            ackedRespId: null,
            draining: false,
            history: m.historyEvent ? [m.historyEvent] : [],
          };
          state.sessions[key] = s;
          const accObj = state.accounts[acct];
          if (accObj && !accObj.isDasher) {
            accObj.targetWorkers = Math.max(Number(accObj.targetWorkers || 0), acctSessions(acct).length);
          }
        }
        if (s) {
          // Archive prior turn BEFORE starting the new turn so resume/continue NEVER wipes Inspect history!
          archiveCurrentTurn(s);
          if (m.historyEvent && typeof m.historyEvent === 'object') {
            s.history = mergeWorkerHistory(s.history, [m.historyEvent]);
          } else {
            recordSessionAction(s, {
              action: 'turn_started',
              actor: 'system',
              summary: 'Started new turn',
              ts: nowTs,
            });
          }
          s.kind = 'WORKING';
          s.candState = [1];
          if (m.project) s.project = String(m.project);
          if (m.respId) s.respId = String(m.respId);
          if (m.promptHead) s.promptHead = String(m.promptHead).slice(0, 200);
          s.stepCount = 0;
          s.steps = [];
          s.respTail = '';
          s.respFull = '';
          s.lastStep = 'Starting turn…';
          s.firstSeenTs = nowTs;
          s.lastChangeTs = nowTs;
          s.lastPollTs = nowTs;
          persistState();
          addLog('info', `Worker ${s.name}${s.project ? ` [${s.project}]` : ''} (u/${s.acct}) started new turn.`);
          renderAll();
        }
      } else if ((m.type === 'SYNC_SESSIONS' || m.type === 'SYNC_STATE' || m.type === 'zed_fleet_sync') && Array.isArray(m.sessions)) {
        window.__ZED_FLEET_PANEL__?.seedSessions(m.sessions, {
          forceTarget: !!m.forceTarget,
          replace: !!m.replace,
          replaceProject: m.replaceProject || null,
          liveUpdate: m.type === 'SYNC_STATE' || !!m.liveUpdate,
        });
      } else if (m.type === 'RESOURCES_UPDATE' && m.resources && typeof m.resources === 'object') {
        window.__ZED_FLEET_PANEL__?.updateResources(m.resources);
      }
    };
  } catch (_) {}

  window.__ZED_FLEET_PANEL__ = {
    version: '2.0.0',
    getState: () => ({
      identityMode: state.identityMode,
      accounts: state.accounts,
      sessionCount: Object.keys(state.sessions).length,
      counts: countKinds(),
      captchaGate: {
        active: state.captchaGate.active,
        acct: state.captchaGate.acct,
        reason: state.captchaGate.reason,
      },
      actionQueueLen: state.actionQueue.length,
      paused: state.settings.paused,
      lastQuotaPollTs: state.lastQuotaPollTs,
      lastSessionPollTs: state.lastSessionPollTs,
    }),
    getProvisionedTargets: () => {
      const out = {};
      for (const a of Object.values(state.accounts)) {
        if (a.isDasher) continue;
        const list = acctSessions(a.acct);
        out[a.acct] = {
          targetWorkers: ensureTargetWorkers(a.acct),
          tracked: list.length,
          working: list.filter((s) => s.kind === 'WORKING').length,
          draining: list.filter((s) => s.draining).length,
          convIds: list.map((s) => ({ name: s.name, convId: s.convId, kind: s.kind, draining: !!s.draining })),
        };
      }
      return out;
    },
    releaseWorker: (acct, name, oldConvId = null, newFreeName = undefined, dropSlot = false) => {
      const a = Number(acct);
      const wName = String(name || '');
      const nowSec = Math.floor(Date.now() / 1000);
      for (const [k, s] of Object.entries(state.sessions)) {
        if (Number(s.acct) === a && (s.name === wName || (oldConvId && s.convId === String(oldConvId).replace(/^c_/, '')))) {
          delete state.sessions[k];
        }
      }
      const targetName = newFreeName === undefined ? wName : (newFreeName ? String(newFreeName) : '');
      const remainingOnAcct = acctSessions(a).length;
      const shouldCreateFree = !dropSlot && Boolean(targetName) && remainingOnAcct < MAX_WORKERS_PER_ACCOUNT;
      if (shouldCreateFree) {
        const freeKey = slotKeyFor(a, null, targetName);
        state.sessions[freeKey] = {
          acct: a,
          convId: null,
          name: targetName,
          project: null,
          title: '',
          kind: 'FREE',
          candState: null,
          respId: null,
          stepCount: 0,
          lastStep: '',
          steps: [],
          respTail: '',
          respFull: '',
          dlUrls: [],
          zipNames: [],
          tsSec: nowSec,
          lastChangeTs: nowSec,
          firstSeenTs: nowSec,
          lastPollTs: nowSec,
          ackedRespId: null,
          draining: false,
        };
      }
      const accObj = state.accounts[a];
      if (accObj && !accObj.isDasher) {
        const curCnt = acctSessions(a).length;
        if (dropSlot || Number(accObj.targetWorkers || 0) > MAX_WORKERS_PER_ACCOUNT) {
          accObj.targetWorkers = Math.min(MAX_WORKERS_PER_ACCOUNT, curCnt);
        }
      }
      if (state.drawerKey && oldConvId && state.drawerKey === `${a}:${String(oldConvId).replace(/^c_/, '')}`) {
        state.drawerKey = null;
      }
      persistState();
      addLog(
        'info',
        shouldCreateFree
          ? `Released worker ${wName} (u/${a}) — session closed, free slot ${targetName}.`
          : `Released & pruned excess worker slot ${wName} (u/${a}).`
      );
      renderAll();
      return { ok: true };
    },
    seedSessions: (items, opts = {}) => {
      let added = 0;
      const incomingKeys = new Set();
      const nowSec = Math.floor(Date.now() / 1000);
      for (const it of items || []) {
        const acct = Number(it.acct);
        const convId = it.convId ? String(it.convId).replace(/^c_/, '') : null;
        const wName = String(it.name || (convId ? `u${acct}_${convId.slice(0, 6)}` : ''));
        if (!convId && !wName) continue;
        const seededSurface = it.surface || (isEnterpriseSurface() && convId && /^\d+$/.test(String(convId)) ? 'enterprise' : 'consumer');
        const key = it.storageKey || slotKeyFor(acct, convId, wName, seededSurface);
        incomingKeys.add(key);
        const rawKind = convId ? String(it.kind || 'UNKNOWN') : 'FREE';
        const mappedKind =
          rawKind === 'LIVE' ? 'WORKING'
          : rawKind === 'DONE_ACKED' ? 'IDLE'
          : rawKind === 'DONE_APPROVAL' ? 'APPROVAL'
          : rawKind === 'DONE_RESUME' ? 'RESUME'
          : rawKind;
        const incomingProj = convId && mappedKind !== 'FREE' && it.project ? String(it.project) : null;

        // Deduplicate by (acct, name) when transitioning between FREE <-> active convId
        if (wName) {
          for (const [ek, es] of Object.entries(state.sessions)) {
            if (ek !== key && Number(es.acct) === acct && es.name === wName) {
              delete state.sessions[ek];
            }
          }
        }

        if (!state.sessions[key]) {
          const initSteps = Array.isArray(it.steps)
            ? it.steps
            : (it.lastStep && it.stepCount ? [{ idx: Number(it.stepCount), title: String(it.lastStep) }] : []);
          const initSess = {
            acct,
            convId,
            name: wName,
            project: incomingProj,
            title: String(it.title || ''),
            kind: mappedKind,
            candState: it.candState || null,
            respId: it.respId || null,
            promptHead: String(it.promptHead || '').slice(0, 200),
            stepCount: Number(it.stepCount || 0),
            lastStep: String(it.lastStep || ''),
            steps: initSteps,
            respTail: String(it.respTail || ''),
            respFull: String(it.respFull || ''),
            dlUrls: Array.isArray(it.dlUrls) ? it.dlUrls : [],
            zipNames: Array.isArray(it.zipNames) ? it.zipNames : [],
            artifacts: Array.isArray(it.artifacts) ? it.artifacts : [],
            completeness: it.completeness || null,
            resultSource: it.resultSource || null,
            accountKey: it.accountKey || null,
            tsSec: it.tsSec || null,
            lastChangeTs: Number(it.lastChangeTs || nowSec),
            firstSeenTs: Number(it.firstSeenTs || nowSec),
            lastPollTs: Number(it.lastPollTs || nowSec),
            ackedRespId: it.ackedRespId || null,
            draining: false,
            history: [],
            surface: seededSurface,
            storageKey: it.storageKey || key,
            agentId: it.agentId ? String(it.agentId) : '',
          };
          const firstTurn = convId ? makeTurnHistoryEntry(initSess) : null;
          initSess.history = mergeWorkerHistory(Array.isArray(it.history) ? it.history : [], firstTurn ? [firstTurn] : []);
          state.sessions[key] = initSess;
          added++;
        } else {
          const s = state.sessions[key];
          s.draining = false;
          if (wName) s.name = wName;
          if (!convId || mappedKind === 'FREE') {
            s.convId = null;
            s.project = null;
            s.kind = 'FREE';
            s.lastStep = '';
            s.stepCount = 0;
            s.steps = [];
            s.history = [];
            s.respId = null;
            s.lastPollTs = nowSec;
          } else {
            if (incomingProj !== null) s.project = incomingProj;
            else if (it.project === null) s.project = null;
            if (it.ackedRespId) {
              s.ackedRespId = String(it.ackedRespId);
            }
            // CRITICAL: NEVER allow an UNKNOWN status to overwrite an already-known live worker state!
            const isMeaningful = Boolean(mappedKind && mappedKind !== 'UNKNOWN');
            if (isMeaningful) {
              const isAcked = s.ackedRespId && it.respId && String(it.respId) === String(s.ackedRespId);
              const sameResp = !it.respId || (s.respId && String(it.respId) === String(s.respId));
              // Archive outgoing turn BEFORE switching respId so resume NEVER loses previous steps!
              if (!sameResp && s.respId) {
                archiveCurrentTurn(s);
              }
              const keepPendingDl =
                sameResp &&
                !isAcked &&
                s.kind === 'DONE+DL' &&
                Array.isArray(s.dlUrls) &&
                s.dlUrls.length > 0 &&
                mappedKind === 'IDLE';
              s.kind = keepPendingDl
                ? 'DONE+DL'
                : (mappedKind === 'DONE+DL' && isAcked) ? 'IDLE' : mappedKind;
              if (it.respId) s.respId = String(it.respId);
              if (!sameResp) {
                s.promptHead = it.promptHead ? String(it.promptHead).slice(0, 200) : '';
                s.lastStep = typeof it.lastStep === 'string' ? it.lastStep : '';
                s.respTail = typeof it.respTail === 'string' ? it.respTail : '';
                s.respFull = typeof it.respFull === 'string' ? it.respFull : '';
                s.stepCount = typeof it.stepCount === 'number' ? it.stepCount : 0;
                s.steps = Array.isArray(it.steps) ? it.steps : [];
                s.dlUrls = Array.isArray(it.dlUrls) ? it.dlUrls : [];
                s.zipNames = Array.isArray(it.zipNames) ? it.zipNames : [];
                s.firstSeenTs = Number(it.firstSeenTs || it.lastChangeTs || nowSec);
                s.tsSec = it.tsSec || null;
              } else {
                if (it.promptHead) s.promptHead = String(it.promptHead).slice(0, 200);
                if (typeof it.stepCount === 'number' && it.stepCount > 0) s.stepCount = it.stepCount;
                if (typeof it.lastStep === 'string' && it.lastStep) s.lastStep = it.lastStep;
                if (Array.isArray(it.steps) && it.steps.length > 0) {
                  s.steps = it.steps;
                } else if (s.lastStep && s.stepCount > 0) {
                  const cur = Array.isArray(s.steps) ? s.steps.slice() : [];
                  const lastRec = cur.length > 0 ? cur[cur.length - 1] : null;
                  if (!lastRec || Number(lastRec.idx || 0) < s.stepCount || lastRec.title !== s.lastStep) {
                    const existingIdx = cur.findIndex((st) => Number(st.idx) === s.stepCount);
                    if (existingIdx >= 0) cur[existingIdx] = { idx: s.stepCount, title: s.lastStep };
                    else cur.push({ idx: s.stepCount, title: s.lastStep });
                    s.steps = cur;
                  }
                }
                if (typeof it.respTail === 'string' && it.respTail) s.respTail = it.respTail;
                if (typeof it.respFull === 'string' && it.respFull) s.respFull = it.respFull;
                if (Array.isArray(it.dlUrls) && (it.dlUrls.length > 0 || isAcked)) {
                  s.dlUrls = it.dlUrls;
                }
                if (Array.isArray(it.zipNames) && (it.zipNames.length > 0 || isAcked)) {
                  s.zipNames = it.zipNames;
                }
                if (Array.isArray(it.artifacts)) s.artifacts = it.artifacts;
                if (it.completeness) s.completeness = it.completeness;
                if (it.resultSource) s.resultSource = it.resultSource;
                if (it.accountKey) s.accountKey = it.accountKey;
              }
              if (it.candState !== undefined && it.candState !== null) s.candState = it.candState;
              if (it.lastChangeTs) s.lastChangeTs = Number(it.lastChangeTs);
              s.lastPollTs = nowSec;
              const curSnap = makeTurnHistoryEntry(s);
              const incomingHist = Array.isArray(it.history) ? it.history : [];
              s.history = mergeWorkerHistory(
                incomingHist.length
                  ? mergeWorkerHistory(s.history, incomingHist, { authoritative: true })
                  : s.history,
                curSnap ? [curSnap] : [],
                { authoritative: Boolean(opts?.liveUpdate) }
              );
            } else if (Array.isArray(it.history) && it.history.length) {
              s.history = mergeWorkerHistory(s.history, it.history);
            }
          }
        }
      }
      if (opts?.replace && incomingKeys.size > 0) {
        const rp = opts?.replaceProject ? String(opts.replaceProject) : null;
        for (const [k, s] of Object.entries(state.sessions)) {
          if (incomingKeys.has(k)) continue;
          if (!rp || s.project === rp) delete state.sessions[k];
        }
      }
      state.lastSessionPollTs = Date.now();
      // Sync targetWorkers to match seeded/authoritative count and clear draining on active accounts
      for (const a of Object.values(state.accounts)) {
        if (!a.isDasher) {
          const cnt = acctSessions(a.acct).length;
          if (opts?.forceTarget || typeof a.targetWorkers !== 'number' || cnt > a.targetWorkers) {
            a.targetWorkers = cnt;
          }
          for (const s of acctSessions(a.acct)) s.draining = false;
        }
      }
      persistState();
      renderAll();
      return { added, total: Object.keys(state.sessions).length };
    },
    applyIdentitySnapshot: (snapshot) => {
      if (!state.identityMode || !snapshot || !Array.isArray(snapshot.accounts) || !Array.isArray(snapshot.sessions)) {
        return {ok:false, error:'identity_snapshot_invalid'};
      }
      if (snapshot.sessions.length) {
        window.__ZED_FLEET_PANEL__.seedSessions(snapshot.sessions, {replace:true, forceTarget:true, liveUpdate:true});
      } else {
        state.sessions = {};
      }
      const counts = {};
      for (const row of snapshot.accounts) {
        if (Number.isInteger(row.acct) && row.acct >= 0) counts[row.acct] = (counts[row.acct] || 0) + 1;
      }
      state.accounts = {};
      for (const row of snapshot.accounts) {
        const acct = row.acct;
        if (!Number.isInteger(acct) || acct < 0 || counts[acct] !== 1) continue;
        const pools = {};
        for (const p of Array.isArray(row.pools) ? row.pools : []) {
          if (p?.poolType) pools[p.poolType] = {percentageUsed:p.percentageUsed, remainingCredits:p.remainingCredits,
            windowRefreshesAt:p.gxu?.windowRefreshesAt || null};
        }
        const enterprise = row.surface === 'enterprise';
        state.accounts[acct] = {acct, surface:row.surface, accountKey:row.accountKey || null,
          planLabel:enterprise ? 'Enterprise' : (row.subscriptionTier ? `${row.subscriptionTier} · plan unknown` : 'Unknown'),
          tier:row.subscriptionTier || null, isDasher:false, hasPools:Object.keys(pools).length > 0, pools,
          models:Array.isArray(row.models) ? row.models : [], modelsVerified:Boolean(row.modelsVerified),
          capabilities:row.capabilities && typeof row.capabilities === 'object' ? row.capabilities : {},
          quotaNote:enterprise ? 'Remaining quota unknown' : '', targetWorkers:acctSessions(acct).length,
          lastQuotaTs:Date.now(), err:row.ok ? null : (row.error || 'unavailable')};
      }
      if (Array.isArray(snapshot.pendingCreations)) state.pendingCreations = snapshot.pendingCreations;
      if (snapshot.cooldowns && typeof snapshot.cooldowns === 'object') state.cooldowns = snapshot.cooldowns;
      if (snapshot.bridgeActive === true) state.uiBridgeLastSeenTs = Date.now();
      if (snapshot.resources && typeof snapshot.resources === 'object') state.resources = snapshot.resources;
      state.lastQuotaPollTs = Date.now();
      persistState(); renderAll();
      return {ok:true, accounts:Object.keys(state.accounts).length, sessions:Object.keys(state.sessions).length,
        ambiguousSlots:Object.values(counts).filter(n => n > 1).length};
    },
    drainUiActions: () => {
      if (!state.identityMode) return [];
      state.uiBridgeLastSeenTs = Date.now();
      if (!Array.isArray(state.uiActionOutbox) || !state.uiActionOutbox.length) return [];
      const batch = state.uiActionOutbox.splice(0, state.uiActionOutbox.length);
      for (const item of batch) {
        state.uiActionResults[item.actionId] = {status:'in_flight', type:item.type, ts:Date.now()};
      }
      return batch;
    },
    applyUiActionResult: (actionId, result) => {
      if (!actionId || !result || typeof result !== 'object') return {ok:false};
      state.uiBridgeLastSeenTs = Date.now();
      state.uiActionResults[actionId] = {status:result.ok ? 'done' : 'error', ts:Date.now(), result};
      const wKey = Object.keys(state.sessions).find((k) => {
        const s = state.sessions[k];
        return s && result.convId && String(s.convId) === String(result.convId) &&
          (!result.acct && result.acct !== 0 ? true : Number(s.acct) === Number(result.acct));
      });
      if (result.type === 'INSPECT_APPROVAL_CARD' && result.ok && result.card && wKey) {
        state.approvalCards[wKey] = result.card;
      }
      if (result.type === 'FETCH_RESULT' && result.ok && wKey) {
        const s = state.sessions[wKey];
        if (typeof result.respFull === 'string') s.respFull = result.respFull;
        if (Array.isArray(result.artifacts)) s.artifacts = result.artifacts;
        if (result.completeness) s.completeness = result.completeness;
        if (result.resultSource) s.resultSource = result.resultSource;
      }
      if (result.type === 'RECONCILE_INSPECT' && Array.isArray(result.pending)) {
        state.pendingCreations = result.pending;
      }
      const msg = result.ok
        ? `${result.type || 'Action'} succeeded${result.name || result.worker ? ' on ' + (result.name || result.worker) : ''}${result.deduplicated ? ' (dedup)' : ''}.`
        : `${result.type || 'Action'} failed: ${result.error || 'unknown'}`;
      addLog(result.ok ? 'ok' : 'warn', msg);
      renderAll();
      return {ok:true};
    },
    updateResources: (resObj) => {
      if (resObj && typeof resObj === 'object') {
        state.resources = resObj;
        persistState();
        preserveScroll(() => {
          renderTopBar();
          renderResources();
          renderSessions();
          if (state.showGapsModal || state.inspectResourceWorker) renderModals();
        });
        return {
          ok: true,
          ts: resObj.ts || null,
          gaps: (resObj.setupGaps || []).length,
          llmWorkers: (resObj.llmWorkers || []).length,
          computeWorkers: (resObj.computeWorkers || []).length,
        };
      }
      return { ok: false };
    },
    addWorkerForAccount,
    removeWorkerForAccount,
    scanAllQuotas,
    pollAllSessions,
    clearCaptchaGate,
    destroy: () => {
      state.destroyed = true;
      for (const id of state.timers) window.clearInterval(id);
      if (captchaMonitorTimer) window.clearInterval(captchaMonitorTimer);
      try { syncCh?.close(); } catch (_) {}
      try { rootEl.remove(); } catch (_) {}
      try { styleEl.remove(); } catch (_) {}
    },
  };

  if (Array.isArray(window.__ZED_FLEET_SEED__) && window.__ZED_FLEET_SEED__.length) {
    window.__ZED_FLEET_PANEL__.seedSessions(window.__ZED_FLEET_SEED__, {
      forceTarget: true,
      replace: true,
      liveUpdate: true,
    });
    delete window.__ZED_FLEET_SEED__;
  }
  if (window.__ZED_FLEET_RESOURCES__ && typeof window.__ZED_FLEET_RESOURCES__ === 'object') {
    window.__ZED_FLEET_PANEL__.updateResources(window.__ZED_FLEET_RESOURCES__);
    delete window.__ZED_FLEET_RESOURCES__;
  }

  const justScannedTs = Number(window.__ZED_FLEET_JUST_SCANNED__ || 0);
  const skipImmediateSessionPoll = justScannedTs > 0 && (Date.now() - justScannedTs) < 20000;
  try { delete window.__ZED_FLEET_JUST_SCANNED__; } catch (_) {}

  renderAll();
  startSchedulers();
  addLog('ok', 'Gemini Fleet Control Panel v2 mounted (compact quotas, graceful worker pool, Inspect-only cards).');

  (async () => {
    const tasks = [scanAllQuotas()];
    if (!skipImmediateSessionPoll && !state.captchaGate.active && Object.keys(state.sessions).length > 0) {
      tasks.push(pollAllSessions(null, { force: true }));
    }
    await Promise.all(tasks);
  })();
  return 'mounted';
})();
