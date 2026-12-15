// Search state lives here, not in the page, so the query and its results are
// still there after visiting an album or the player and coming back.

import { search } from './library.js';

export const searchState = $state({
  query: '',
  source: 'all',
  key: '', // query|source of the results shown
  results: {}, // scheme -> { loading, artists, albums, tracks, error }
  expanded: {}, // "scheme:kind" -> true when "Show all" was pressed
  scroll: 0, // scroll position of the page when it was left
});

/** Search `schemes` for the current query unless these results are shown already. */
export function runSearch(schemes, force = false) {
  const s = searchState;
  const q = s.query.trim();
  if (q.length < 2 || !schemes.length) return false;
  const key = q + '|' + s.source;
  if (!force && key === s.key) return false;
  s.key = key;
  s.expanded = {};
  s.scroll = 0;
  const targets = s.source === 'all' ? schemes : [s.source];
  s.results = Object.fromEntries(targets.map((scheme) => [scheme, { loading: true }]));
  for (const scheme of targets) {
    search(q, scheme)
      .then((list) => {
        if (s.key !== key) return;
        const merged = { artists: [], albums: [], tracks: [] };
        for (const r of list || []) {
          merged.artists.push(...(r.artists || []));
          merged.albums.push(...(r.albums || []));
          merged.tracks.push(...(r.tracks || []));
        }
        s.results[scheme] = merged;
      })
      .catch((e) => {
        if (s.key === key) s.results[scheme] = { error: e.message, artists: [], albums: [], tracks: [] };
      });
  }
  return true;
}

export function clearSearch() {
  Object.assign(searchState, { query: '', key: '', results: {}, expanded: {}, scroll: 0 });
}
