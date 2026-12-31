<script>
  // Source chips and the results per source, as they arrive. Shared by
  // Browse & Search and the browse folders, so a search looks and works the
  // same whether the source is picked before or after searching.
  import Icon from './Icon.svelte';
  import ResultRows from './ResultRows.svelte';
  import { sourceName } from '../lib/format.js';
  import { bySource, searchSchemes } from '../lib/search.svelte.js';
  import { getConfig } from '../lib/api.js';

  let {
    search: s, // searchState or folderSearch
    onpick, // (source) => void: a chip or a source's title was pressed
  } = $props();

  // Video sites: their hits are mostly songs, their "albums" playlists.
  const SONGS_FIRST = new Set(['invidious', 'youtube', 'ytmusic']);
  const TITLES = { artists: 'Artists', albums: 'Albums', tracks: 'Songs' };
  // Per source when searching all of them ("Show all" lifts it); set by
  // search_<kind> in [melody], or <source>_search_<kind> for one source.
  let limits = $state({ all: { artists: 5, albums: 5, tracks: 10 }, bySource: {} });
  getConfig().then((c) => {
    if (c.search_limits) limits = { all: c.search_limits, bySource: c.search_limits_by_source || {} };
  });
  const limitFor = (scheme, kind) => limits.bySource[scheme]?.[kind] ?? limits.all[kind];

  const schemes = $derived(searchSchemes());
  const entries = $derived(Object.entries(s.results).sort(([a], [b]) => bySource(a, b)));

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
</script>

{#if entries.length}
  <div class="chips">
    {#each ['all', ...schemes] as x (x)}
      <button class="chip" class:active={s.source === x} onclick={() => onpick(x)}
        >{x === 'all' ? 'All' : sourceName(x)}</button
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
          <button class="source-link" onclick={() => onpick(scheme)} title="Only {sourceName(scheme)}">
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
        <ResultRows kind={sec.kind} items={sec.shown} />
        {#if sec.more > 0}
          <button class="show-all" onclick={() => (s.expanded[scheme + ':' + sec.kind] = true)}>
            Show all {sec.all.length} {TITLES[sec.kind].toLowerCase()}
          </button>
        {/if}
      {/each}
    </section>
  {/if}
{/each}

<style>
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
