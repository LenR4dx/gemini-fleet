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
