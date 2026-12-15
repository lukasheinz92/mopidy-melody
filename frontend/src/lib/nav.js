import { prefs } from './prefs.svelte.js';

// Every menu entry; the default order is the order here.
export const NAV_ITEMS = [
  // One page: search field on top, browse sources below while it's empty.
  { id: 'browse', path: '/browse', icon: 'search', label: 'Browse & Search', short: 'Browse', match: ['/browse', '/search'] },
  { id: 'artists', path: '/artists', icon: 'artist', label: 'Artists', match: ['/artists', '/artist'] },
  { id: 'albums', path: '/albums', icon: 'album', label: 'Albums', match: ['/albums', '/album'] },
  { id: 'playlists', path: '/playlists', icon: 'playlist', label: 'Playlists', match: ['/playlists', '/playlist'] },
  { id: 'queue', path: '/queue', icon: 'queue', label: 'Queue' },
  { id: 'rooms', path: '/rooms', icon: 'speaker', label: 'Rooms', snapcast: true },
  { id: 'settings', path: '/settings', icon: 'settings', label: 'Settings', required: true },
];

/** Bottom tab bar (phones): at most this many items, then "More" for the rest. */
export const TAB_COUNT = 4;
/** Tabs until the user picks their own in Settings (prefs.tabs). */
export const DEFAULT_TABS = ['browse', 'artists', 'rooms', 'queue'];

/** All items available on this server, in the user's order. */
export function orderedItems(config) {
  const available = NAV_ITEMS.filter((i) => !i.snapcast || config?.snapcast);
  const rank = (i) => {
    const r = prefs.nav.order.indexOf(i.id);
    return r < 0 ? prefs.nav.order.length + NAV_ITEMS.indexOf(i) : r;
  };
  return [...available].sort((a, b) => rank(a) - rank(b));
}

export const isHidden = (item) => !item.required && prefs.nav.hidden.includes(item.id);

export function navItems(config) {
  return orderedItems(config).filter((i) => !isHidden(i));
}

/** Ids of the tab bar items: the user's choice, or the defaults topped up
 *  from the menu when one isn't available (e.g. Rooms without Snapcast). */
export function tabIds(config) {
  const available = orderedItems(config).map((i) => i.id);
  const chosen = (prefs.tabs ?? DEFAULT_TABS).filter((id) => available.includes(id));
  if (!prefs.tabs) {
    for (const item of navItems(config)) {
      if (chosen.length >= TAB_COUNT) break;
      if (!chosen.includes(item.id)) chosen.push(item.id);
    }
  }
  return chosen.slice(0, TAB_COUNT);
}

/** { tabs, more }: the chosen tabs, the other menu items behind "More". */
export function tabItems(config) {
  const ids = tabIds(config);
  const all = orderedItems(config);
  return {
    tabs: ids.map((id) => all.find((i) => i.id === id)),
    more: navItems(config).filter((i) => !ids.includes(i.id)),
  };
}

export function isActive(item, path) {
  return (item.match || [item.path]).includes(path);
}
