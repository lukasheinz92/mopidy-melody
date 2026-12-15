<script>
  // Browse & Search: searches every backend in parallel and shows results per
  // source as they arrive; with an empty search field it shows the browse
  // sources. The search survives leaving the page (lib/search.svelte.js).
  import ItemList from '../components/ItemList.svelte';
  import BrowseRoots from '../components/BrowseRoots.svelte';
  import Icon from '../components/Icon.svelte';
  import TrackList from '../components/TrackList.svelte';
  import { playUris, playNow, playArtist } from '../lib/library.js';
  import { artUrl } from '../lib/art.svelte.js';
  import { href, route, onLeave } from '../lib/router.svelte.js';
  import { player } from '../lib/player.svelte.js';
  import { sourceName, artistNames, year } from '../lib/format.js';
  import { collectionSheet } from '../lib/actions.js';
  import { searchState as s, runSearch, clearSearch } from '../lib/search.svelte.js';
  import { getConfig } from '../lib/api.js';

  import { onMount, untrack } from 'svelte';

  // Schemes that only play URLs or duplicate another backend.
  const SKIP = new Set(['http', 'https', 'mms', 'rtmp', 'rtmps', 'rtsp', 'file', 'm3u', 'yt']);
  // Result order; other backends follow alphabetically.
  const ORDER = ['jellyfin', 'local', 'invidious', 'youtube', 'radiobrowser'];
  // Video sites: their hits are mostly songs, their "albums" playlists.
  const SONGS_FIRST = new Set(['invidious', 'youtube', 'ytmusic']);
  // Per source when searching all of them ("Show all" lifts it); set by
  // search_<kind> in [melody], or <source>_search_<kind> for one source.
  let limits = $state({ all: { artists: 5, albums: 5, tracks: 10 }, bySource: {} });
  getConfig().then((c) => {
    if (c.search_limits) limits = { all: c.search_limits, bySource: c.search_limits_by_source || {} };
  });
  const limitFor = (scheme, kind) => limits.bySource[scheme]?.[kind] ?? limits.all[kind];

  let input = $state();
  let timer;

  const schemes = $derived(
    player.uriSchemes
      .filter((x) => !SKIP.has(x))
      .sort((a, b) => {
        const ia = ORDER.indexOf(a) + 1 || 99;
        const ib = ORDER.indexOf(b) + 1 || 99;
        return ia - ib || a.localeCompare(b);
      })
  );

  // A #/search?q= link wins over the remembered search; otherwise put the
  // remembered one back into the address bar.
  if (route.params.q && route.params.q !== s.query) {
    s.query = route.params.q;
    s.source = route.params.source || 'all';
    s.scroll = 0;
  } else if (s.query) {
    syncUrl();
  }

  // Coming back (e.g. after playing something from an album) shows the
  // results scrolled as they were when the page was left.
  onLeave((main) => (s.scroll = s.query ? main?.scrollTop || 0 : 0));
  onMount(() => {
    if (s.scroll) document.querySelector('main')?.scrollTo({ top: s.scroll });
  });

  function syncUrl() {
    const q = s.query.trim();
    history.replaceState(
      null,
      '',
      q ? href('/search', { q, source: s.source === 'all' ? null : s.source }) : href('/browse')
    );
  }

  function run(force = false) {
    if (runSearch(schemes, force)) syncUrl();
  }

  function typed() {
    clearTimeout(timer);
    if (!s.query.trim()) {
      clearSearch(); // back to browsing
      syncUrl();
      return;
    }
    timer = setTimeout(run, 500);
  }

  function clear() {
    clearTimeout(timer);
    clearSearch();
    syncUrl();
    input?.focus();
  }

  $effect(() => {
    // Run once schemes are known (e.g. when opening a shared #/search?q= link).
    if (schemes.length) untrack(() => s.query && run());
  });

  // Focus only when search was asked for (the "/" shortcut, a #/search link);
  // opening the page on a phone shouldn't pop up the keyboard.
  $effect(() => {
    if (!s.query && route.path === '/search') input?.focus();
  });

  const entries = $derived(
    Object.entries(s.results).sort(
      ([a], [b]) => (ORDER.indexOf(a) + 1 || 99) - (ORDER.indexOf(b) + 1 || 99) || a.localeCompare(b)
    )
  );
  const loading = $derived(entries.some(([, r]) => r.loading));
  const nothing = $derived(
    !loading &&
      entries.length &&
      entries.every(([, r]) => !r.artists?.length && !r.albums?.length && !r.tracks?.length)
  );

  function sections(scheme, r) {
    const list = {
      artists: (r.artists || []).filter((a) => a.uri),
      albums: (r.albums || []).filter((a) => a.uri),
      tracks: r.tracks || [],
    };
    const kinds = SONGS_FIRST.has(scheme) ? ['tracks', 'albums', 'artists'] : ['artists', 'albums', 'tracks'];
    return kinds
      .filter((kind) => list[kind].length)
      .map((kind) => {
        const all = list[kind];
        const open = s.source !== 'all' || s.expanded[scheme + ':' + kind];
        const shown = open ? all.slice(0, 100) : all.slice(0, limitFor(scheme, kind));
        return { kind, all, shown, more: all.length - shown.length };
      });
  }

  function pick(source) {
    s.source = source;
    run(true);
    document.querySelector('main')?.scrollTo({ top: 0 });
  }

  const TITLES = { artists: 'Artists', albums: 'Albums', tracks: 'Songs' };
</script>

<div class="page">
  <div class="page-header"><h1>Browse & Search</h1></div>
  <form class="field big" onsubmit={(e) => { e.preventDefault(); run(true); }}>
    <Icon name="search" size={22} />
    <input
      bind:this={input}
      bind:value={s.query}
      oninput={typed}
      placeholder="Artists, albums, songs, radio…"
      enterkeyhint="search"
      type="search"
    />
    {#if loading}<span class="mini-spin"></span>{/if}
    {#if s.query}
      <button type="button" class="clear" onclick={clear} aria-label="Clear search" title="Clear search">
        <Icon name="close" size={20} />
      </button>
    {/if}
  </form>

  {#if entries.length}
    <div class="chips">
      {#each ['all', ...schemes] as x (x)}
        <button
          class="chip"
          class:active={s.source === x}
          onclick={() => pick(x)}>{x === 'all' ? 'All' : sourceName(x)}</button
        >
      {/each}
    </div>
  {/if}

  {#each entries as [scheme, r] (scheme)}
    {@const secs = r.loading ? [] : sections(scheme, r)}
    {#if r.loading || secs.length || r.error}
      <section class="source">
        <h2 class="source-title">
          {#if s.source === 'all' && entries.length > 1}
            <!-- Show only this source, with everything it returned. -->
            <button class="source-link" onclick={() => pick(scheme)} title="Only {sourceName(scheme)}">
              {sourceName(scheme)}
              <Icon name="chevronRight" size={22} />
            </button>
          {:else}
            {sourceName(scheme)}
          {/if}
          {#if r.loading}<span class="mini-spin"></span>{/if}
        </h2>
        {#if r.error}
          <div class="error muted">{r.error}</div>
        {/if}
        {#each secs as sec (sec.kind)}
          <h3 class="kind">{TITLES[sec.kind]}</h3>
          {#if sec.kind === 'artists'}
            <ItemList
              round
              icon="artist"
              items={sec.shown.map((a) => ({
                uri: a.uri,
                href: href('/artist', { uri: a.uri, name: a.name }),
                image: artUrl(a.uri, { kind: 'artist', artist: a.name }),
                title: a.name,
                subtitle: 'Artist',
              }))}
              onplay={(a) => playArtist(a.uri)}
              sheet={(a) => collectionSheet({ uri: a.uri, name: a.title, kind: 'artist' })}
            />
          {:else if sec.kind === 'albums'}
            <ItemList
              items={sec.shown.map((a) => ({
                uri: a.uri,
                href: href('/album', { uri: a.uri, name: a.name }),
                image: artUrl(a.uri, { kind: 'album', artist: a.artists?.[0]?.name, album: a.name }),
                title: a.name,
                subtitle: [artistNames(a.artists), year(a.date)].filter(Boolean).join(' · '),
                artists: artistNames(a.artists),
              }))}
              onplay={(a) => playUris([a.uri])}
              sheet={(a) => collectionSheet({ uri: a.uri, name: a.title, subtitle: a.artists })}
            />
          {:else}
            <!-- A tap plays just that song: queueing the whole result list means a
                 slow lookup for every hit on remote backends (YouTube, Invidious). -->
            <TrackList tracks={sec.shown} quick ontap={(t) => playNow([t.uri])} />
          {/if}
          {#if sec.more > 0}
            <button class="show-all" onclick={() => (s.expanded[scheme + ':' + sec.kind] = true)}>
              Show all {sec.all.length} {TITLES[sec.kind].toLowerCase()}
            </button>
          {/if}
        {/each}
      </section>
    {/if}
  {/each}

  {#if nothing}
    <div class="empty"><Icon name="search" size={48} /><div>No results for “{s.query}”</div></div>
  {:else if !entries.length}
    <BrowseRoots />
  {/if}
</div>

<style>
  .big {
    height: 52px;
    margin-bottom: 14px;
    font-size: 16px;
  }
  .big input::-webkit-search-cancel-button {
    display: none;
  }
  .clear {
    display: grid;
    place-items: center;
    width: 34px;
    height: 34px;
    margin-right: -6px;
    border-radius: 50%;
    color: var(--text-2);
    flex-shrink: 0;
  }
  .clear:hover {
    background: var(--surface-hover);
    color: var(--text);
  }
  .mini-spin {
    width: 18px;
    height: 18px;
    border-radius: 50%;
    border: 2px solid var(--surface);
    border-top-color: var(--accent);
    animation: spin 0.8s linear infinite;
    flex-shrink: 0;
  }
  .source {
    margin-top: 8px;
    padding-top: 6px;
  }
  .source + .source {
    border-top: 1px solid var(--border);
    margin-top: 22px;
  }
  .source-title {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: clamp(19px, 2.4vw, 23px);
    font-weight: 750;
    margin: 12px 0 4px;
  }
  .source-link {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    font: inherit;
    color: inherit;
    border-radius: var(--radius-sm);
  }
  .source-link:hover {
    color: var(--accent-text);
  }
  .kind {
    font-size: 12.5px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--text-3);
    font-weight: 700;
    margin: 14px 0 8px;
  }
  .show-all {
    margin: 8px 0 4px;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 13.5px;
    font-weight: 600;
    color: var(--accent-text);
  }
  .show-all:hover {
    background: var(--accent-soft);
  }
  .error {
    font-size: 13px;
    margin-top: 4px;
  }
</style>
