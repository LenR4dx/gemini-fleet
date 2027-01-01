// Inspect already-open Gemini targets through the user's attached CDP browser.
// Only salted identity digests and target metadata leave the page.
const readline = require('node:readline');
const identityExpression = require('./cdp-identity-expression');

async function main() {
  const input = readline.createInterface({ input: process.stdin });
  let line = '';
  for await (const chunk of input) line += chunk;
  const { cdpUrl, salt } = JSON.parse(line);
  const endpoint = new URL(cdpUrl);
  if (!['ws:', 'wss:'].includes(endpoint.protocol) || !/^[a-f0-9]{64}$/.test(salt)) throw new Error('invalid_input');
  const base = new URL(endpoint.href);
  base.protocol = endpoint.protocol === 'wss:' ? 'https:' : 'http:';
  base.pathname = '/json/list'; base.search = ''; base.hash = '';
  const response = await fetch(base, { signal: AbortSignal.timeout(8000) });
  if (!response.ok) throw new Error('cdp_list_failed');
  const tabs = await response.json();
  const results = [];
  for (const tab of tabs) {
    let url;
    try { url = new URL(tab.url); } catch (_) { continue; }
    if (url.protocol !== 'https:' || !['gemini.google.com', 'enterprise.gemini.google.com', 'enterprise.gemini.cloud.google'].includes(url.hostname)) continue;
    if (/\/sorry(?:\/|$)/.test(url.pathname)) continue;
    let target;
    try { target = new URL(tab.webSocketDebuggerUrl); } catch (_) { continue; }
    target.host = endpoint.host;
    target.protocol = endpoint.protocol;
    const expression = identityExpression(salt);
    const value = await new Promise((resolve) => {
      const socket = new WebSocket(target);
      const timer = setTimeout(() => { socket.close(); resolve(null); }, 15000);
      socket.onerror = () => { clearTimeout(timer); resolve(null); };
      socket.onopen = () => socket.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression, awaitPromise: true, returnByValue: true } }));
      socket.onmessage = (event) => {
        const message = JSON.parse(event.data);
        if (message.id !== 1) return;
        clearTimeout(timer); socket.close(); resolve(message.result?.result?.value || null);
      };
    });
    if (value && /^[a-f0-9]{64}$/.test(value.identity) && Number.isSafeInteger(value.index)) {
      results.push({ ...value, targetId: String(tab.id || '') });
    }
  }
  process.stdout.write(JSON.stringify({ ok: true, targets: results }));
}
main().catch(() => { process.stdout.write(JSON.stringify({ ok: false, error: 'identity_discovery_failed' })); process.exitCode = 1; });
