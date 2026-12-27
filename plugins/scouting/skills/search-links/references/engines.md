# Engines

One section per engine: how to show the results of a query, the collector to run, what comes
back, and what is known to go wrong. Checked on 2026-12-27 with Chrome on macOS, signed in on
the three sites. A site that changes its page breaks its collector first: see the last section.

All collectors keep their results in `sessionStorage` under `__sl`, per site and per tab, so
use one tab for a whole engine. They return counts only: `javascript_tool` cuts long strings
and blocks values that look like URLs with a query, tokens or encoded data.

## TikTok

| | |
| --- | --- |
| Results | `https://www.tiktok.com/search?q={query}` |
| Collector | `collectors/tiktok.js` |
| Per link | id, account, followers, views, likes, comments, length, date, caption, the platform's AI label |
| Per scroll | about 12 links; `SCROLLS = 2` gives about 36 per query |

The search page is a single-page app, and the collector only sees answers that arrive after
it was installed:

1. `navigate` to the results of the first query and run the collector once. This installs it;
   the first screen of that page is missed.
2. For every query, the first one included: click the search field (reference from `find`,
   focus confirmed), select all, type the query, press Return, wait 5 s or more, run the
   collector again. It scrolls and returns `received` (links since the last run) and `total`.

`received: 0` after a typed search means the text did not reach the field: look at a
screenshot before typing anything else. A full reload of the page drops the installed
collector but not the results; run it again once after a reload.

## YouTube

| | |
| --- | --- |
| Results | `https://www.youtube.com/results?search_query={query}`; add `&sp=EgIQCQ%3D%3D` for Shorts only |
| Collector | `collectors/youtube.js` |
| Per Short | id, title, views and age as shown ("2.7M views · 1 year ago", in the account's language); sometimes also channel and length |
| Per video | id, title, channel, views, length, age |
| Per scroll | about 20 links; `SCROLLS = 3` gives 40 to 80 per query |

`navigate` to each query, wait 3 s or more, run the collector. Every page load is a fresh
start, so the collector is run on every page.

YouTube serves Shorts in two shapes, and which one comes depends on the query; the collector
reads both and falls back on the links of the page. Channel, followers, exact date and length
are missing for most Shorts: `links.py enrich` asks `yt-dlp` for them, one request per kept
link, no account needed. Views are parsed from the displayed text; an unreadable one stays
empty.

## Instagram

| | |
| --- | --- |
| Results | `https://www.instagram.com/explore/search/keyword/?q={query}` |
| Collector | `collectors/instagram.js` |
| Per link | id, account, likes, comments, date, caption, reel or post |
| Missing | views and length; the 24 links of the first screen keep their link only |
| Per scroll | 24 links; `SCROLLS = 2` gives 72 per query |

`navigate` to each query, wait 5 s or more, run the collector on every page. `empty: true`
with no challenge is a query without results, which happens with three or four words: shorten
the query before counting it as a stop.

Instagram is the engine that reacts first to a fast rhythm, and the counters it returns for
likes are sometimes implausibly high: they are copied as received.

## Handing the results over

After the last query of an engine, run `collectors/export.js` with `BASE` and `NAME` filled
in. The tab leaves the site for the receiver's page, whose title becomes
`wrote raw-{engine}.json: N entries`. The fragment that carries the results never leaves the
machine. Above about 2,000 links, export in parts as the file's header says.

## When a collector returns nothing, or for a new engine

A collector is three things: the URL pattern of the answers that carry the results, the walk
that finds one result in such an answer, and the fields it copies. To repair or write one:

1. On a results page, list the requests the page makes while it scrolls
   (`read_network_requests`) and find the one whose answer holds the results.
2. Wrap `fetch` and `XMLHttpRequest` as the existing collectors do, keep the answers of that
   request in a variable of the page, and look at one result's keys from `javascript_tool`.
3. Write the walk and the fields, return counts, store under `__sl`.
4. Add the engine to `ENGINES` and to `record()` in `links.py`, with its link pattern.

Replaying a request of the page from a script is not the method here (tried on TikTok, it came
back empty): the collector only reads what the page itself received.
