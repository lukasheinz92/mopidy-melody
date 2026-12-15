<script>
  // One line of text; when it doesn't fit, it slowly scrolls to its end and
  // back, pausing at both ends.
  let { text = '', children } = $props(); // children: rich content (links); text drives re-measuring

  let box = $state();
  let inner = $state();
  let overflow = $state(0);

  function measure() {
    if (!box || !inner) return;
    const o = Math.ceil(inner.scrollWidth - box.clientWidth);
    overflow = o > 2 ? o : 0;
  }

  $effect(() => {
    text; // re-measure when the text changes
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(box);
    ro.observe(inner);
    return () => ro.disconnect();
  });

  // ~30 px/s, plus time to rest at each end (the keyframes hold 15% each).
  const seconds = $derived(Math.max(4, overflow / 30) / 0.7);
</script>

<span class="marquee" class:moving={overflow > 0} bind:this={box} title={overflow ? text : null}>
  {#key text}
    <span
      class="inner"
      bind:this={inner}
      style:--dist="-{overflow}px"
      style:animation-duration="{seconds}s">{#if children}{@render children()}{:else}{text}{/if}</span
    >
  {/key}
</span>

<style>
  .marquee {
    display: block;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .inner {
    display: inline-block;
    vertical-align: top;
  }
  .moving {
    text-overflow: clip;
    mask-image: linear-gradient(90deg, transparent, #000 6px, #000 calc(100% - 10px), transparent);
  }
  .moving .inner {
    padding-right: 12px; /* clear the fade at the right edge at the scroll end */
    animation: marquee linear infinite alternate;
    will-change: transform;
  }
  @keyframes marquee {
    0%,
    15% {
      transform: translateX(0);
    }
    85%,
    100% {
      transform: translateX(var(--dist));
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .moving .inner {
      animation: none;
    }
    .moving {
      text-overflow: ellipsis;
      mask-image: none;
    }
  }
</style>
