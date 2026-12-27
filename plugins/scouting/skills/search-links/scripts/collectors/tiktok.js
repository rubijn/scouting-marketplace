// TikTok search collector. The search page is a single-page app: run this once on any search
// page to install it, then type each query in the search box and run it again after the
// results show. It reads the answers the page receives; it sends nothing itself.
const SCROLLS = 2; // about 12 results per scroll
const S = window.__sl || (window.__sl = { items: JSON.parse(sessionStorage.getItem('__sl') || '{}'), received: 0 });
const cut = (s, n) => Array.from(String(s || '').replace(/\s+/g, ' ')).slice(0, n).join('');
const take = (url, text) => {
  try {
    const q = new URL(url, location.href).searchParams.get('keyword') || '';
    for (const d of JSON.parse(text).data || []) {
      const i = d.item;
      if (!i || !i.id || !i.author) continue;
      const e = S.items[i.id] || (S.items[i.id] = { q: [] });
      if (q && !e.q.includes(q)) e.q.push(q);
      Object.assign(e, {
        id: i.id, author: i.author.uniqueId, followers: (i.authorStats || {}).followerCount,
        views: (i.stats || {}).playCount, likes: (i.stats || {}).diggCount, comments: (i.stats || {}).commentCount,
        duration: (i.video || {}).duration, time: i.createTime, text: cut(i.desc, 300), ai: i.aigcLabelType || 0,
      });
      S.received++;
    }
  } catch (e) {}
};
if (!window.__slHook) {
  window.__slHook = true;
  const f = window.fetch;
  window.fetch = async function (...a) {
    const r = await f.apply(this, a);
    try { const u = typeof a[0] === 'string' ? a[0] : (a[0] && a[0].url) || ''; if (u.includes('/api/search/')) r.clone().text().then(t => take(u, t)); } catch (e) {}
    return r;
  };
  const o = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (m, u) {
    this.addEventListener('load', () => { try { if (String(u).includes('/api/search/')) take(String(u), this.responseText); } catch (e) {} });
    return o.apply(this, arguments);
  };
}
const pause = ms => new Promise(r => setTimeout(r, ms));
for (let k = 0; k < SCROLLS; k++) {
  await pause(4000 + Math.random() * 3000);
  const last = [...document.querySelectorAll('a[href*="/video/"]')].pop();
  if (last) last.scrollIntoView({ block: 'end', behavior: 'smooth' });
  window.scrollBy({ top: 600, behavior: 'smooth' });
}
await pause(3000);
sessionStorage.setItem('__sl', JSON.stringify(S.items));
const report = { engine: 'tiktok', received: S.received, total: Object.keys(S.items).length, challenge: !!document.querySelector('[id*=captcha],[class*=captcha]') };
S.received = 0;
report
