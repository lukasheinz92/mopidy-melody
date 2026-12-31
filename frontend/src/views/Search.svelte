<script>
  // Browse & Search: searches every backend in parallel and shows results per
  // source as they arrive; with an empty search field it shows the browse
  // sources. The search survives leaving the page (lib/search.svelte.js).
  import BrowseRoots from '../components/BrowseRoots.svelte';
  import Icon from '../components/Icon.svelte';
  import SearchField from '../components/SearchField.svelte';
  import SearchResults from '../components/SearchResults.svelte';
  import { href, route, onLeave } from '../lib/router.svelte.js';
  import {
    searchState as s,
    searchSchemes,
    runSearch,
    clearSearch,
    isLoading,
    foundNothing,
  } from '../lib/search.svelte.js';

  import { onDestroy, onMount, untrack } from 'svelte';

  let field = $state();
  let timer;
  onDestroy(() => clearTimeout(timer));

  const schemes = $derived(searchSchemes());

  // A #/search?q= link wins over the remembered search; otherwise put the
  // remembered one back into the address bar.
  const linked = { q: route.params.q, source: route.params.source || 'all' };
  if (linked.q && (linked.q !== s.query.trim() || linked.source !== s.source)) {
    s.query = linked.q;
    s.source = linked.source;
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
    if (runSearch(s, schemes, force)) syncUrl();
  }

  function typed() {
    clearTimeout(timer);
    if (!s.query.trim()) return clear(); // back to browsing
    timer = setTimeout(run, 500);
  }

  function clear() {
    clearTimeout(timer);
    clearSearch(s);
    syncUrl();
  }

  $effect(() => {
    // Run once schemes are known (e.g. when opening a shared #/search?q= link).
    if (schemes.length) untrack(() => s.query && run());
  });

  // Focus only when search was asked for (the "/" shortcut, a #/search link);
  // opening the page on a phone shouldn't pop up the keyboard.
  $effect(() => {
    if (!s.query && route.path === '/search') field?.focus();
  });

  function pick(source) {
    s.source = source;
    run(true);
    document.querySelector('main')?.scrollTo({ top: 0 });
  }
</script>

<div class="page">
  <div class="page-header"><h1>Browse & Search</h1></div>
  <SearchField
    bind:this={field}
    bind:value={s.query}
    placeholder="Artists, albums, songs, radio…"
    loading={isLoading(s)}
    oninput={typed}
    onsubmit={() => run(true)}
    onclear={clear}
  />

  <SearchResults search={s} onpick={pick} />

  {#if foundNothing(s)}
    <div class="empty"><Icon name="search" size={48} /><div>No results for “{s.query}”</div></div>
  {:else if !Object.keys(s.results).length}
    <BrowseRoots />
  {/if}
</div>
