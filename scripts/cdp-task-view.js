// Read one Enterprise task's rendered agent response in a background, temporary tab.
// The caller supplies a task belonging to the selected, previously enrolled identity.
const readline = require('node:readline');
const identityExpression = require('./cdp-identity-expression');

async function main() {
  let line = '';
  for await (const chunk of readline.createInterface({ input: process.stdin })) line += chunk;
  const { cdpUrl, salt, identity, taskUrl, taskId } = JSON.parse(line);
  const endpoint = new URL(cdpUrl), page = new URL(taskUrl);
  if (!['ws:', 'wss:'].includes(endpoint.protocol) || !/^[a-f0-9]{64}$/.test(identity) ||
      !/^\d+$/.test(String(taskId)) || page.protocol !== 'https:' ||
      !['enterprise.gemini.google.com', 'enterprise.gemini.cloud.google'].includes(page.hostname) || page.username || page.password || page.port || page.search || page.hash ||
      !new RegExp('/cid/[0-9a-f-]+/sessions/' + taskId + '$', 'i').test(page.pathname)) throw new Error('invalid_input');
  const socket = new WebSocket(endpoint);
  let targetId = null, sessionId = null, sequence = 0;
  const pending = new Map();
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = () => reject(new Error('connection_failed')); });
  socket.onmessage = event => {
    const message = JSON.parse(event.data);
    const waiter = pending.get(message.id);
    if (!waiter) return;
    pending.delete(message.id); clearTimeout(waiter.timer);
    if (message.error) waiter.reject(new Error('cdp_command_failed'));
    else waiter.resolve(message.result || {});
  };
  const call = (method, params = {}, session = null, ms = 15000) => new Promise((resolve, reject) => {
    const id = ++sequence;
    const timer = setTimeout(() => { pending.delete(id); reject(new Error('timeout')); }, ms);
    pending.set(id, {resolve, reject, timer});
    socket.send(JSON.stringify({id, method, params, ...(session ? {sessionId: session} : {})}));
  });
  try {
    targetId = (await call('Target.createTarget', {url: 'about:blank', background: true})).targetId;
    sessionId = (await call('Target.attachToTarget', {targetId, flatten: true})).sessionId;
    await call('Page.enable', {}, sessionId);
    await call('Page.navigate', {url: taskUrl}, sessionId);
    const readyExpr = `document.readyState === 'complete' && !!window.WIZ_global_data?.oPEP7c && !!document.querySelector('.chat-transcript app-chat-turns-agent.message-agent .agent-response .msg-text')`;
    let ready = false;
    for (let i = 0; i < 30; i++) {
      const r = await call('Runtime.evaluate', {expression: readyExpr, returnByValue: true}, sessionId);
      if (r.result?.value === true) { ready = true; break; }
      await new Promise(resolve => setTimeout(resolve, 500));
    }
    if (!ready) return {ok: false, error: 'task_view_not_ready'};
    const expression = `(async () => {
      const info = await ${identityExpression(salt)};
      const currentTask = (location.pathname.match(/\\/sessions\\/(\\d+)(?:\\/|$)/) || [])[1];
      if (!info || info.surface !== 'enterprise' || info.identity !== ${JSON.stringify(identity)} || currentTask !== ${JSON.stringify(String(taskId))}) {
        return {ok:false, error:'account_or_task_mismatch'};
      }
      const turns = [...document.querySelectorAll('.chat-transcript app-chat-turns-agent.message-agent')];
      const latest = turns.at(-1);
      if (!latest) return {ok:false, error:'agent_response_unavailable'};
      const blocks = [...latest.querySelectorAll('.agent-response .msg-text')].map(e => e.innerText || '').filter(Boolean);
      if (!blocks.length) return {ok:false, error:'agent_response_unavailable'};
      return {ok:true, text:blocks.join('\\n'), source:'enterprise_rendered_task', completeness:'UNKNOWN'};
    })()`;
    const result = await call('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true}, sessionId, 30000);
    if (result.exceptionDetails || !result.result?.value) return {ok: false, error: 'task_view_evaluation_failed'};
    return result.result.value;
  } finally {
    if (targetId) {
      try { await call('Target.closeTarget', {targetId}, null, 5000); } catch (_) {}
    }
    socket.close();
  }
}
main().then(value => process.stdout.write(JSON.stringify(value))).catch(() => {
  process.stdout.write(JSON.stringify({ok:false, error:'task_view_failed'})); process.exitCode = 1;
});
