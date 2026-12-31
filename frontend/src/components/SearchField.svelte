<script>
  // The search field of Browse & Search and of the browse folders.
  import Icon from './Icon.svelte';

  let { value = $bindable(''), placeholder, loading = false, oninput, onsubmit, onclear } = $props();

  let input = $state();
  export function focus() {
    input?.focus();
  }
</script>

<form class="field big" onsubmit={(e) => { e.preventDefault(); onsubmit?.(); }}>
  <Icon name="search" size={22} />
  <input bind:this={input} bind:value {oninput} {placeholder} enterkeyhint="search" type="search" />
  {#if loading}<span class="mini-spin"></span>{/if}
  {#if value}
    <button
      type="button"
      class="clear"
      onclick={() => { onclear(); focus(); }}
      aria-label="Clear search"
      title="Clear search"
    >
      <Icon name="close" size={20} />
    </button>
  {/if}
</form>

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
</style>
