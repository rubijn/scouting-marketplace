// Instagram keyword-search collector. Open the keyword results page of one query, wait for
// it, run this, then open the next query: the results are kept in sessionStorage between
// pages. The first screen was loaded before this ran, so its posts keep their link only;
// the posts loaded while scrolling come with account, likes, date and caption.
const SCROLLS = 2; // 24 results per scroll
const Q = new URLSearchParams(location.search).get('q') || '';
const items = JSON.parse(sessionStorage.getItem('__sl') || '{}');
let detailed = 0;
const cut = (s, n) => Array.from(String(s || '').replace(/\s+/g, ' ')).slice(0, n).join('');
const entry = code => { const e = items[code] || (items[code] = { id: code, q: [] }); if (!e.q.includes(Q)) e.q.push(Q); return e; };
const take = text => {
  try {
    if (!text || text.length < 200 || !text.includes('"code"')) return;
    const walk = (o, d = 0) => {
      if (!o || typeof o !== 'object' || d > 60) return;
      const u = o.user || o.owner;
      if (typeof o.code === 'string' && o.code.length >= 10 && u && (o.like_count !== undefined || o.media_type !== undefined)) {
        Object.assign(entry(o.code), {
          author: u.username, likes: o.like_count, comments: o.comment_count, views: o.play_count || o.view_count,
          duration: o.video_duration, time: o.taken_at, media: o.media_type, product: o.product_type, text: cut(o.caption && o.caption.text, 300),
        });
        detailed++;
      }
      for (const k in o) walk(o[k], d + 1);
    };
    walk(JSON.parse(text.replace(/^for \(;;\);/, '')));
  } catch (e) {}
};
const f = window.fetch;
window.fetch = async function (...a) { const r = await f.apply(this, a); try { r.clone().text().then(take).catch(() => {}); } catch (e) {} return r; };
const o = XMLHttpRequest.prototype.open;
XMLHttpRequest.prototype.open = function () {
  this.addEventListener('load', () => { try { if (this.responseType === '' || this.responseType === 'text') take(this.responseText); } catch (e) {} });
  return o.apply(this, arguments);
};
const links = () => [...document.querySelectorAll('a[href*="/p/"],a[href*="/reel/"]')];
const pause = ms => new Promise(r => setTimeout(r, ms));
for (let k = 0; k < SCROLLS; k++) {
  await pause(1500 + Math.random() * 1500);
  const last = links().pop();
  if (last) last.scrollIntoView({ block: 'end', behavior: 'smooth' });
  window.scrollBy({ top: 500, behavior: 'smooth' });
  await pause(4500);
}
for (const a of links()) { const code = a.getAttribute('href').split('/').filter(Boolean).pop(); if (code) entry(code); }
sessionStorage.setItem('__sl', JSON.stringify(items));
({ engine: 'instagram', query: Q, detailed, total: Object.keys(items).length, empty: links().length === 0, challenge: /challenge|login/.test(location.pathname) })
