<script>
  // One line of text. When it doesn't fit: wait, scroll to its end, wait,
  // jump back to the start and repeat (one direction only). Hovering pauses
  // it; "reduce motion" turns it off (WCAG 2.2.2: moving content must be stoppable).
  let { text = '', children } = $props(); // children: rich content (links); text drives re-measuring

  const WAIT = 2500; // ms still at the start and at the end
  const SPEED = 35; // px per second

  let box = $state();
  let inner = $state();
  let overflow = $state(0);
  let anim = null;

  const reduced = matchMedia('(prefers-reduced-motion: reduce)');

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

  $effect(() => {
    if (!overflow || !inner || reduced.matches) return;
    const scroll = (overflow / SPEED) * 1000;
    const total = WAIT + scroll + WAIT;
    anim = inner.animate(
      [
        { transform: 'translateX(0)', offset: 0 },
        { transform: 'translateX(0)', offset: WAIT / total, easing: 'linear' },
        { transform: `translateX(-${overflow}px)`, offset: (WAIT + scroll) / total },
        { transform: `translateX(-${overflow}px)`, offset: 1 },
      ],
      { duration: total, iterations: Infinity }
    );
    return () => {
      anim?.cancel();
      anim = null;
    };
  });
</script>

<span
  class="marquee"
  class:moving={overflow > 0}
  bind:this={box}
  title={overflow ? text : null}
  role="presentation"
  onmouseenter={() => anim?.pause()}
  onmouseleave={() => anim?.play()}
>
  {#key text}
    <span class="inner" bind:this={inner}>{#if children}{@render children()}{:else}{text}{/if}</span>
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
    mask-image: linear-gradient(90deg, #000 calc(100% - 14px), transparent);
  }
  .moving .inner {
    padding-right: 14px; /* clear the fade at the right edge at the scroll end */
    will-change: transform;
  }
  @media (prefers-reduced-motion: reduce) {
    .moving {
      text-overflow: ellipsis;
      mask-image: none;
    }
  }
</style>
