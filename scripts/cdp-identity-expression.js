// This expression executes in a trusted Gemini origin. Private values stay in the page.
module.exports = function identityExpression(salt) {
  if (!/^[a-f0-9]{64}$/.test(salt)) throw new Error('invalid_salt');
  return `(async () => {
    const origin = location.origin, path = location.pathname;
    const ent = ['https://enterprise.gemini.google.com','https://enterprise.gemini.cloud.google'].includes(origin);
    if (!ent && origin !== 'https://gemini.google.com') return null;
    if (/\\/sorry(?:\\/|$)/.test(path)) return null;
    const cid = ent ? (path.match(/\\/cid\\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(?:\\/|$)/i) || [])[1] : '';
    if (ent && !cid) return null;
    const email = String(window.WIZ_global_data?.oPEP7c || '').trim().toLowerCase();
    if (!/^[^@\\s]+@[^@\\s]+$/.test(email)) return null;
    const index = path.match(/\\/u\\/(\\d+)(?:\\/|$)/);
    const accountIndex = index ? Number(index[1]) : (ent ? 0 : null);
    if (!Number.isSafeInteger(accountIndex)) return null;
    // WIZ data can outlive a cookie/account change. Confirm the live account
    // bound to this index before trusting the document's cached identity.
    const accountUrl = ent ? origin + '/u/' + accountIndex + '/cid/' + cid : origin + '/u/' + accountIndex + '/app';
    let response;
    try { response = await fetch(accountUrl, { credentials: 'include', redirect: 'manual', cache: 'no-store', signal: AbortSignal.timeout(10000) }); }
    catch (_) { return null; }
    if (!response.ok || response.type === 'opaqueredirect') return null;
    const html = await response.text();
    const liveEmail = html.match(/"oPEP7c":"([^"\\\\]+)"/);
    if (!liveEmail || liveEmail[1].trim().toLowerCase() !== email) return null;
    const bytes = new TextEncoder().encode(${JSON.stringify(salt)} + '\\0' + origin + '\\0' + (cid || '').toLowerCase() + '\\0' + email);
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    const identity = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
    return { identity, surface: ent ? 'enterprise' : 'consumer', index: accountIndex };
  })()`;
};
