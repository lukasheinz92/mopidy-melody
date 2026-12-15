// Tiny hash router: #/album?uri=local:album:...

function parse() {
  // '/' (no hash) is redirected to the first menu item by App.svelte.
  const hash = location.hash.replace(/^#/, '') || '/';
  const [path, query = ''] = hash.split('?');
  return { path, params: Object.fromEntries(new URLSearchParams(query)) };
}

export const route = $state(parse());

// Called once when the current page is left, before the next page shows and
// the scroll position is reset (see onLeave).
let leaving = null;

window.addEventListener('hashchange', () => {
  const main = document.querySelector('main');
  const fn = leaving;
  leaving = null;
  fn?.(main);
  Object.assign(route, parse());
  main?.scrollTo({ top: 0 });
});

/** Run `fn(main)` when the page is left, e.g. to remember its scroll position. */
export function onLeave(fn) {
  leaving = fn;
}

export function href(path, params = {}) {
  const clean = Object.fromEntries(Object.entries(params).filter(([, v]) => v != null && v !== ''));
  const query = new URLSearchParams(clean).toString();
  return '#' + path + (query ? '?' + query : '');
}

export function navigate(path, params) {
  location.hash = href(path, params).slice(1);
}
