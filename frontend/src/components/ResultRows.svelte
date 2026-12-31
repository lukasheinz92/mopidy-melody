<script>
  // Rows for one kind of search hit ("artists", "albums" or "tracks"): a play
  // button on each; tapping a song opens its menu, an artist/album its page.
  import ItemList from './ItemList.svelte';
  import TrackList from './TrackList.svelte';
  import { playUris, playNow, playArtist } from '../lib/library.js';
  import { artUrl } from '../lib/art.svelte.js';
  import { href } from '../lib/router.svelte.js';
  import { artistNames, year } from '../lib/format.js';
  import { collectionSheet } from '../lib/actions.js';

  let { kind, items } = $props();
</script>

{#if kind === 'artists'}
  <ItemList
    round
    icon="artist"
    items={items.map((a) => ({
      uri: a.uri,
      href: href('/artist', { uri: a.uri, name: a.name }),
      image: artUrl(a.uri, { kind: 'artist', artist: a.name }),
      title: a.name,
      subtitle: 'Artist',
    }))}
    onplay={(a) => playArtist(a.uri)}
    sheet={(a) => collectionSheet({ uri: a.uri, name: a.title, kind: 'artist' })}
  />
{:else if kind === 'albums'}
  <ItemList
    items={items.map((a) => ({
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
  <!-- Play plays just that song: queueing the whole result list means a
       slow lookup for every hit on remote backends (YouTube, Invidious). -->
  <TrackList tracks={items} quick ontap={(t) => playNow([t.uri])} />
{/if}
