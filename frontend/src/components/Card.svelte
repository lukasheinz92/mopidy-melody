<script>
  import Marquee from './Marquee.svelte';
  // Album / artist / playlist tile with hover play button.
  import Cover from './Cover.svelte';
  import Icon from './Icon.svelte';
  import { openSheet } from '../lib/ui.svelte.js';

  let {
    href,
    image,
    title,
    subtitle = '',
    round = false,
    icon = 'album',
    onplay,
    sheet,
    quick = false, // search: a tap opens the menu, the play button is always shown
  } = $props();

  let busy = $state(false);

  function context(e) {
    if (!sheet) return;
    e.preventDefault();
    openSheet(sheet());
  }

  function click(e) {
    // Ctrl/middle click still opens the link (new tab).
    if (quick && sheet && !(e.ctrlKey || e.metaKey || e.shiftKey || e.button)) context(e);
  }

  async function play(e) {
    e.preventDefault();
    e.stopPropagation();
    if (busy) return;
    busy = true;
    try {
      await onplay();
    } finally {
      busy = false;
    }
  }
</script>

<a class="card" class:quick {href} onclick={click} oncontextmenu={context}>
  <div class="art" class:round-art={round}>
    <Cover src={image} {round} {icon} alt={title} />
    {#if onplay}
      <button class="play" class:busy aria-label="Play {title}" title="Play" onclick={play}>
        {#if busy}<span class="mini-spin"></span>{:else}<Icon name="play" size={26} />{/if}
      </button>
    {/if}
  </div>
  <div class="title" class:center={round}><Marquee text={title} /></div>
  {#if subtitle}
    <div class="subtitle" class:center={round}><Marquee text={subtitle} /></div>
  {/if}
</a>

<style>
  .card {
    display: block;
    padding: 10px;
    margin: -10px;
    border-radius: var(--radius);
    transition: background 0.2s;
    min-width: 0;
  }
  .card:hover {
    background: var(--surface-hover);
  }
  .art {
    position: relative;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.25);
    border-radius: var(--radius-sm);
  }
  .art.round-art {
    border-radius: 50%;
  }
  .play {
    position: absolute;
    right: 8px;
    bottom: 8px;
    width: 46px;
    height: 46px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--accent);
    color: #fff;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.4);
    opacity: 0;
    transform: translateY(8px);
    transition:
      opacity 0.2s,
      transform 0.25s var(--ease);
  }
  .card:hover .play,
  .play:focus-visible {
    opacity: 1;
    transform: none;
  }
  .play:hover {
    transform: scale(1.06) !important;
  }
  @media (hover: none) {
    .card:not(.quick) .play {
      display: none;
    }
  }
  .quick .play,
  .play.busy {
    opacity: 1;
    transform: none;
  }
  .play.busy {
    cursor: progress;
  }
  .mini-spin {
    width: 20px;
    height: 20px;
    border-radius: 50%;
    border: 2px solid rgba(255, 255, 255, 0.35);
    border-top-color: #fff;
    animation: spin 0.8s linear infinite;
  }
  .title {
    margin-top: 10px;
    font-weight: 600;
    font-size: 14.5px;
  }
  .subtitle {
    margin-top: 2px;
    font-size: 13px;
    color: var(--text-2);
  }
  .center {
    text-align: center;
  }
</style>
