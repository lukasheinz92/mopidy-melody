<script>
  // Play/pause; press and hold to stop. A ring fills around the button while
  // held, playback stops when it closes.
  import Icon from './Icon.svelte';
  import { player, controls } from '../lib/player.svelte.js';

  let { size = 42, iconSize = 26, class: cls = '' } = $props();

  const HOLD_MS = 900;

  let holding = $state(false);
  let timer = null;
  let stopped = false; // the hold stopped playback: swallow the click

  const canStop = $derived(player.state !== 'stopped');
  const r = $derived(size / 2 + 3);
  const circumference = $derived(2 * Math.PI * r);

  function down(e) {
    stopped = false; // a hold that ended without a click (touch) must not swallow the next tap
    if (e.button !== 0 || !canStop) return;
    // Keep receiving this pointer even if the finger drifts off the button.
    e.currentTarget.setPointerCapture?.(e.pointerId);
    stopped = false;
    holding = true;
    clearTimeout(timer);
    timer = setTimeout(() => {
      holding = false;
      stopped = true;
      navigator.vibrate?.(30);
      controls.stop();
    }, HOLD_MS);
  }

  function cancel() {
    clearTimeout(timer);
    holding = false;
  }

  function click(e) {
    e.stopPropagation();
    if (stopped) {
      stopped = false;
      return;
    }
    controls.toggle();
  }
</script>

<span class="wrap {cls}" style:--size="{size}px">
  <button
    class="play"
    onpointerdown={down}
    onpointerup={cancel}
    onpointerleave={cancel}
    onpointercancel={cancel}
    oncontextmenu={(e) => e.preventDefault()}
    onclick={click}
    aria-label={player.state === 'playing' ? 'Pause (hold to stop)' : 'Play'}
    title={canStop ? 'Play/Pause · hold to stop' : 'Play'}
  >
    <Icon name={player.state === 'playing' ? 'pause' : 'play'} size={iconSize} />
  </button>
  <svg class="ring" class:holding viewBox="0 0 {2 * r + 4} {2 * r + 4}" aria-hidden="true">
    <circle
      cx={r + 2}
      cy={r + 2}
      {r}
      style:stroke-dasharray={circumference}
      style:stroke-dashoffset={holding ? 0 : circumference}
      style:transition-duration={holding ? HOLD_MS + 'ms' : '150ms'}
    />
  </svg>
</span>

<style>
  .wrap {
    position: relative;
    display: inline-grid;
    place-items: center;
    width: var(--size);
    height: var(--size);
    flex-shrink: 0;
  }
  .play {
    display: grid;
    place-items: center;
    width: 100%;
    height: 100%;
    border-radius: 50%;
    background: var(--play-bg, var(--text));
    color: var(--play-fg, var(--bg));
    transition: transform 0.15s var(--ease);
    touch-action: none;
    -webkit-touch-callout: none;
    user-select: none;
  }
  .play:hover {
    transform: scale(1.06);
  }
  .play:active {
    transform: scale(0.94);
  }
  .ring {
    position: absolute;
    inset: -5px;
    width: calc(100% + 10px);
    height: calc(100% + 10px);
    pointer-events: none;
    transform: rotate(-90deg);
    opacity: 0;
    transition: opacity 0.15s;
  }
  .ring.holding {
    opacity: 1;
  }
  circle {
    fill: none;
    stroke: var(--ring, var(--accent));
    stroke-width: 3;
    stroke-linecap: round;
    transition-property: stroke-dashoffset;
    transition-timing-function: linear;
  }
</style>
