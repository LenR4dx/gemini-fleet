// Evaluate on a single CDP target only after checking its current account identity.
const readline = require('node:readline');
const identityExpression = require('./cdp-identity-expression');

async function main() {
  const input = readline.createInterface({ input: process.stdin });
  let line = '';
  for await (const chunk of input) line += chunk;
  const { cdpUrl, salt, targetId, identity, surface, expression, timeoutMs } = JSON.parse(line);
  const endpoint = new URL(cdpUrl);
  if (!['ws:', 'wss:'].includes(endpoint.protocol) || !/^[a-f0-9]{64}$/.test(identity) ||
      !['consumer', 'enterprise'].includes(surface) || typeof expression !== 'string' ||
      typeof targetId !== 'string' || !targetId) throw new Error('invalid_input');
  const base = new URL(endpoint.href);
  base.protocol = endpoint.protocol === 'wss:' ? 'https:' : 'http:';
  base.pathname = '/json/list'; base.search = ''; base.hash = '';
  const response = await fetch(base, { signal: AbortSignal.timeout(8000) });
  if (!response.ok) throw new Error('cdp_list_failed');
  const targets = await response.json();
  const tab = targets.find(t => t.id === targetId);
  if (!tab) return { ok: false, error: 'account_target_unavailable' };
  let page;
  try { page = new URL(tab.url); } catch (_) { return { ok: false, error: 'account_target_unavailable' }; }
  if (page.protocol !== 'https:' || !['gemini.google.com', 'enterprise.gemini.google.com', 'enterprise.gemini.cloud.google'].includes(page.hostname)) {
    return { ok: false, error: 'account_target_unavailable' };
  }
  const wsUrl = new URL(tab.webSocketDebuggerUrl);
  wsUrl.host = endpoint.host; wsUrl.protocol = endpoint.protocol;
  const wrapped = `(async () => {
    const info = await ${identityExpression(salt)};
    if (!info || info.identity !== ${JSON.stringify(identity)} || info.surface !== ${JSON.stringify(surface)} || !Number.isSafeInteger(info.index)) {
      return { fleetIdentityVerified: false };
    }
    const fleetAccountIndex = info.index;
    const value = await (${expression});
    return { fleetIdentityVerified: true, value };
  })()`;
  return await new Promise((resolve) => {
    const socket = new WebSocket(wsUrl);
    const timer = setTimeout(() => { socket.close(); resolve({ ok: false, error: 'evaluation_timeout' }); }, Math.max(1000, Math.min(120000, Number(timeoutMs) || 60000)));
    socket.onerror = () => { clearTimeout(timer); resolve({ ok: false, error: 'target_connection_failed' }); };
    socket.onopen = () => socket.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: wrapped, awaitPromise: true, returnByValue: true } }));
    socket.onmessage = (event) => {
      const message = JSON.parse(event.data);
      if (message.id !== 1) return;
      clearTimeout(timer); socket.close();
      if (message.error || message.result?.exceptionDetails) return resolve({ ok: false, error: 'evaluation_failed' });
      const value = message.result?.result?.value;
      if (!value || value.fleetIdentityVerified !== true) return resolve({ ok: false, error: 'account_identity_mismatch' });
      if (!Object.hasOwn(value, 'value')) return resolve({ ok: false, error: 'unserializable_result' });
      return resolve({ ok: true, value: value.value });
    };
  });
}
main().then(value => process.stdout.write(JSON.stringify(value))).catch(() => {
  process.stdout.write(JSON.stringify({ ok: false, error: 'scoped_evaluation_failed' })); process.exitCode = 1;
});
