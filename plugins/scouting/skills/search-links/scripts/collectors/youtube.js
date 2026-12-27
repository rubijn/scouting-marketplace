// YouTube search collector. Open the results page of one query, wait for it, run this, then
// open the next query: the results are kept in sessionStorage between pages.
// It reads the data the page was served and the answers it receives while scrolling.
const SCROLLS = 3; // about 20 results per scroll
const Q = new URLSearchParams(location.search).get('search_query') || '';
const items = JSON.parse(sessionStorage.getItem('__sl') || '{}');
let added = 0;
const cut = (s, n) => Array.from(String(s || '').replace(/\s+/g, ' ')).slice(0, n).join('');
const put = (id, fields) => {
  if (!id) return;
  const e = items[id] || (items[id] = { id, q: [] });
  if (!e.q.includes(Q)) { e.q.push(Q); added++; }
  for (const k in fields) if (fields[k] !== undefined && fields[k] !== '') e[k] = fields[k];
};
const walk = (o, d = 0) => {
  if (!o || typeof o !== 'object' || d > 40) return;
  if (o.shortsLockupViewModel) { // a Short: title and "views · age" only
    const v = o.shortsLockupViewModel, m = v.overlayMetadata || {};
    const row = (((m.secondRow || {}).metadataParts || [])[0] || {}).text || {};
    put((((v.onTap || {}).innertubeCommand || {}).reelWatchEndpoint || {}).videoId,
      { kind: 'short', text: cut((m.primaryText || {}).content, 300), counts: row.content || (m.secondaryText || {}).content });
    return;
  }
  if (o.videoRenderer && o.videoRenderer.videoId) { // a regular video, or a Short served in the video shape
    const v = o.videoRenderer, t = x => (x && (x.simpleText || ((x.runs || [])[0] || {}).text)) || '';
    const short = !!(v.navigationEndpoint || {}).reelWatchEndpoint;
    put(v.videoId, { kind: short ? 'short' : 'video', text: cut(t(v.title), 300), author: t(v.ownerText), counts: t(v.viewCountText), length: t(v.lengthText), age: t(v.publishedTimeText) });
    return;
  }
  for (const k in o) walk(o[k], d + 1);
};
const save = () => sessionStorage.setItem('__sl', JSON.stringify(items));
const f = window.fetch;
window.fetch = async function (...a) {
  const r = await f.apply(this, a);
  try { const u = typeof a[0] === 'string' ? a[0] : (a[0] && a[0].url) || ''; if (u.includes('/youtubei/v1/search')) r.clone().json().then(j => { walk(j); save(); }); } catch (e) {}
  return r;
};
walk(window.ytInitialData);
const pause = ms => new Promise(r => setTimeout(r, ms));
for (let k = 0; k < SCROLLS; k++) { window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'smooth' }); await pause(3000 + Math.random() * 1500); }
// Fallback: a Short shown on the page that the data walk did not find keeps its link and title.
for (const a of document.querySelectorAll('a[href^="/shorts/"]')) {
  const id = a.getAttribute('href').split('/')[2].split('?')[0];
  if (id && !(items[id] && items[id].q.includes(Q))) put(id, { kind: 'short', text: cut(a.getAttribute('title') || a.textContent, 300) });
}
save();
({ engine: 'youtube', query: Q, added, total: Object.keys(items).length, challenge: location.hostname.startsWith('consent') || location.pathname.startsWith('/sorry') })
