<script>
  // Folder view; the top level is part of the Browse & Search page. Its search
  // field searches the folder's source, with the same results as picking that
  // source on Browse & Search, and also filters the folder's own entries.
  import Card from '../components/Card.svelte';
  import Icon from '../components/Icon.svelte';
  import RefList from '../components/RefList.svelte';
  import ResultRows from '../components/ResultRows.svelte';
  import SearchField from '../components/SearchField.svelte';
  import SearchResults from '../components/SearchResults.svelte';
  import { browse, playArtist, playUris } from '../lib/library.js';
  import { artUrl } from '../lib/art.svelte.js';
  import { href, navigate, onLeave, route } from '../lib/router.svelte.js';
  import { player } from '../lib/player.svelte.js';
  import { collectionSheet } from '../lib/actions.js';
  import { scheme, sourceName } from '../lib/format.js';
  import {
    folderSearch as s,
    searchSchemes,
    runSearch,
    clearSearch,
    isLoading,
    foundNothing,
  } from '../lib/search.svelte.js';

  import { onDestroy, onMount, untrack } from 'svelte';

  // The page is created anew for every folder (App.svelte).
  const { uri, name = 'Browse', q = '' } = route.params;
  const refsPromise = $derived(player.online ? browse(uri) : new Promise(() => {}));

  // Not every folder's backend can be searched (file:); those only filter.
  const source = $derived(searchSchemes().includes(scheme(uri)) ? scheme(uri) : null);

  // The query is kept in the address, so going back to the folder restores it
  // and opening the folder from a menu or tile starts without one.
  if (s.uri !== uri || s.query.trim() !== q) {
    clearSearch(s);
    s.uri = uri;
    s.query = q;
  }
  s.source = scheme(uri);

  let timer;
  onDestroy(() => clearTimeout(timer));
  onLeave((main) => (s.scroll = s.query ? main?.scrollTop || 0 : 0));
  onMount(() => {
    if (s.scroll) document.querySelector('main')?.scrollTo({ top: s.scroll });
  });

  function syncUrl() {
    history.replaceState(null, '', href('/browse', { uri, name, q: s.query.trim() }));
  }

  function run(force = false) {
    if (source) runSearch(s, [source], force);
    syncUrl();
  }

  function typed() {
    clearTimeout(timer);
    if (!s.query.trim()) return clear();
    timer = setTimeout(run, 500);
  }

  function clear() {
    clearTimeout(timer);
    clearSearch(s);
    syncUrl();
  }

  $effect(() => {
    // Opened with a query in the address, e.g. after a reload.
    if (source) untrack(() => s.query && run());
  });

  // Another source: the same search, on the Browse & Search page.
  function pick(x) {
    if (x === source) return run(true);
    syncUrl();
    navigate('/search', { q: s.query.trim(), source: x === 'all' ? null : x });
  }

  const filter = $derived(s.query.trim().toLowerCase());
  // Entries of the folder that the search found too are listed only once.
  const found = $derived(
    new Set(
      Object.values(s.results).flatMap((r) =>
        [...(r.artists || []), ...(r.albums || []), ...(r.tracks || [])].map((x) => x.uri)
      )
    )
  );

  /** The folder's entries matching the search field, by kind. */
  function matches(refs) {
    const hits = refs.filter((r) => (r.name || '').toLowerCase().includes(filter) && !found.has(r.uri));
    const kinds = { artist: 'artists', album: 'albums', track: 'tracks' };
    const groups = { artists: [], albums: [], tracks: [], other: [] };
    for (const r of hits) groups[kinds[r.type] || 'other'].push(r);
    return { ...groups, count: hits.length };
  }
</script>

<div class="page">
  <div class="page-header">
    <button class="icon-btn" onclick={() => history.back()} aria-label="Back"><Icon name="back" /></button>
    <h1>{name}</h1>
  </div>
  <SearchField
    bind:value={s.query}
    placeholder={source ? `Search ${sourceName(source)}` : 'Filter'}
    loading={isLoading(s)}
    oninput={typed}
    onsubmit={() => run(true)}
    onclear={clear}
  />

  {#if filter}
    <SearchResults search={s} onpick={pick} />
  {/if}

  {#await refsPromise}
    <div class="spinner"></div>
  {:then refs}
    {#if refs && filter}
      {@const m = matches(refs)}
      {#if m.count}
        <h2 class="section-title">In this folder</h2>
        {#if m.other.length}<RefList refs={m.other} />{/if}
        {#each ['artists', 'albums', 'tracks'] as kind (kind)}
          {#if m[kind].length}<ResultRows {kind} items={m[kind].slice(0, 100)} />{/if}
        {/each}
      {:else if source ? foundNothing(s) : true}
        <div class="empty"><Icon name="search" size={48} /><div>No results for “{s.query.trim()}”</div></div>
      {/if}
    {:else if refs}
      {@const albums = refs.filter((r) => r.type === 'album')}
      {@const artists = refs.filter((r) => r.type === 'artist')}
      {@const rest = refs.filter((r) => r.type !== 'album' && r.type !== 'artist')}
      {#if artists.length}
        {#if albums.length || rest.length}<h2 class="section-title">Artists</h2>{/if}
        <div class="grid">
          {#each artists as a (a.uri)}
            <Card
              href={href('/artist', { uri: a.uri, name: a.name })}
              image={artUrl(a.uri, { kind: 'artist', artist: a.name })}
              title={a.name}
              round
              icon="artist"
              onplay={() => playArtist(a.uri)}
              sheet={() => collectionSheet({ uri: a.uri, name: a.name, kind: 'artist' })}
            />
          {/each}
        </div>
      {/if}
      {#if albums.length}
        {#if artists.length || rest.length}<h2 class="section-title">Albums</h2>{/if}
        <div class="grid">
          {#each albums as a (a.uri)}
            <Card
              href={href('/album', { uri: a.uri, name: a.name })}
              image={artUrl(a.uri, { kind: 'album', album: a.name })}
              title={a.name}
              onplay={() => playUris([a.uri])}
              sheet={() => collectionSheet({ uri: a.uri, name: a.name })}
            />
          {/each}
        </div>
      {/if}
      {#if rest.length}
        {#if artists.length || albums.length}<div style="height:24px"></div>{/if}
        <RefList refs={rest} images={rest.length <= 200 && rest.some((r) => r.type === 'track')} />
      {/if}
      {#if !refs.length}
        <div class="empty"><Icon name="folder" size={48} /><div>This folder is empty</div></div>
      {/if}
    {/if}
  {:catch e}
    <div class="empty">Could not browse: {e.message}</div>
  {/await}
</div>
