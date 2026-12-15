<script>
  // Albums, artists, … as rows that look like the song rows of a search:
  // cover, title, subtitle and a play button. A tap opens the item;
  // right-click / long-press opens its menu.
  import Marquee from './Marquee.svelte';
  import Cover from './Cover.svelte';
  import Icon from './Icon.svelte';
  import { openSheet } from '../lib/ui.svelte.js';

  let {
    items = [], // [{ uri, href, image, title, subtitle }]
    onplay, // (item) => Promise
    sheet, // (item) => sheet
    round = false, // round covers (artists)
    icon = 'album', // placeholder icon
  } = $props();

  let busy = $state({});

  async function play(e, item) {
    e.preventDefault();
    e.stopPropagation();
    if (busy[item.uri]) return;
    busy[item.uri] = true;
    try {
      await onplay(item);
    } finally {
      delete busy[item.uri];
    }
  }

  function more(e, item) {
    if (!sheet) return;
    e.preventDefault();
    openSheet(sheet(item));
  }
</script>

<div class="albums">
  {#each items as item (item.uri)}
    <a class="row" href={item.href} oncontextmenu={(e) => more(e, item)}>
      <div class="thumb" class:round><Cover src={item.image} {round} {icon} /></div>
      <div class="meta">
        <div class="name"><Marquee text={item.title} /></div>
        {#if item.subtitle}<div class="sub"><Marquee text={item.subtitle} /></div>{/if}
      </div>
      <div class="btns">
        {#if busy[item.uri]}
          <span class="mini-spin" aria-label="Working…"></span>
        {:else}
          <button class="icon-btn" title="Play" aria-label="Play {item.title}" onclick={(e) => play(e, item)}>
            <Icon name="play" size={24} />
          </button>
        {/if}
      </div>
    </a>
  {/each}
</div>

<style>
  .albums {
    display: flex;
    flex-direction: column;
  }
  .row {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 14px;
    padding: 6px 4px 6px 12px;
    border-radius: var(--radius-sm);
    min-height: 56px;
    color: inherit;
    transition: background 0.12s;
  }
  .row:hover {
    background: var(--surface-hover);
  }
  .thumb {
    width: 44px;
  }
  .thumb:not(.round) :global(.cover) {
    border-radius: 6px;
  }
  .meta {
    min-width: 0;
  }
  .name {
    font-weight: 550;
  }
  .sub {
    color: var(--text-2);
    font-size: 13.5px;
    margin-top: 2px;
  }
  .btns {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    min-width: 44px;
  }
  .btns .icon-btn {
    color: var(--text-2);
  }
  .mini-spin {
    width: 18px;
    height: 18px;
    margin-right: 11px;
    border-radius: 50%;
    border: 2px solid var(--surface);
    border-top-color: var(--accent);
    animation: spin 0.8s linear infinite;
  }
  @media (max-width: 799px) {
    .row {
      gap: 8px;
      padding-left: 6px;
    }
    .btns .icon-btn {
      width: 44px;
      height: 44px;
    }
  }
</style>
