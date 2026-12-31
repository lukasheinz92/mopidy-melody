// Search state lives here, not in the pages, so the query and its results are
// still there after visiting an album or the player and coming back.

import { search } from './library.js';
import { player } from './player.svelte.js';

// Schemes that only play URLs or duplicate another backend.
const SKIP = new Set(['http', 'https', 'mms', 'rtmp', 'rtmps', 'rtsp', 'file', 'm3u', 'yt']);
// Result order; other backends follow alphabetically.
const ORDER = ['jellyfin', 'local', 'invidious', 'youtube', 'radiobrowser'];

export function bySource(a, b) {
  return (ORDER.indexOf(a) + 1 || 99) - (ORDER.indexOf(b) + 1 || 99) || a.localeCompare(b);
}

/** Schemes of the backends that can be searched, in result order. */
export const searchSchemes = () => player.uriSchemes.filter((x) => !SKIP.has(x)).sort(bySource);

const newState = () => ({
  query: '',
  source: 'all',
  key: '', // query|source of the results shown
  results: {}, // scheme -> { loading, artists, albums, tracks, error }
  expanded: {}, // "scheme:kind" -> true when "Show all" was pressed
  scroll: 0, // scroll position of the page when it was left
});

/** The Browse & Search page. */
export const searchState = $state(newState());
/** The search inside a browse folder (`uri`): its source is picked already. */
export const folderSearch = $state({ ...newState(), uri: null });

/** Search `schemes` for the current query unless these results are shown already. */
export function runSearch(s, schemes, force = false) {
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

export function clearSearch(s) {
  Object.assign(s, { query: '', key: '', results: {}, expanded: {}, scroll: 0 });
}

export const isLoading = (s) => Object.values(s.results).some((r) => r.loading);

/** True when every searched source answered without a hit. */
export function foundNothing(s) {
  const all = Object.values(s.results);
  return (
    all.length > 0 &&
    all.every((r) => !r.loading && !r.artists?.length && !r.albums?.length && !r.tracks?.length)
  );
}
