// Hand the collected results of this site to the local receiver. Run it last on a site:
// the tab leaves the page. BASE is the line the receiver printed; NAME is the engine.
// Above about 2,000 results, export in parts: PARTS = 2, then PART = 1 and PART = 2,
// coming back to the site between the two (the results stay in sessionStorage).
const BASE = 'http://127.0.0.1:8765/TOKEN/';
const NAME = 'engine';
const PART = 1, PARTS = 1;
const all = Object.values((window.__sl && window.__sl.items) || JSON.parse(sessionStorage.getItem('__sl') || '{}'));
const part = all.filter((x, i) => i % PARTS === PART - 1);
const fragment = encodeURIComponent(JSON.stringify(part));
const ok = part.length > 0 && fragment.length < 1500000; // nothing to send, or too large for one part
if (ok) setTimeout(() => { location.href = BASE + '?name=' + NAME + (PARTS > 1 ? '-part' + PART : '') + '#' + fragment; }, 300);
({ entries: part.length, of: all.length, sent: ok, size: fragment.length })
