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
