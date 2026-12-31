# Mopidy-Melody

A modern, responsive web client for [Mopidy](https://mopidy.com) 4, written from
scratch in the spirit of Mopidy-Mobile (it uses the same JSON-RPC core API calls),
with server-side cover-art resolution and Snapcast multiroom control.

Open it at `http://<mopidy-host>:6680/melody/`.

> **Note:** This is a personal hobby project, built for a self-hosted home setup
> and intended for private, non-commercial use. It is provided as is, without
> warranty or support.

## Features

- **Responsive layout**: sidebar and full player bar (optional queue side panel)
  on desktop; bottom tab bar, mini-player and swipe-down full-screen player on mobile
- **Library**: album and artist grids (Local, Jellyfin, ... as source chips),
  album/artist/playlist pages, a generic browser for every backend (radio,
  YouTube, folders)
- **Browse & Search** (one page): the backends' browse tiles, and a search across all
  backends in parallel above them; results appear per source as each backend answers
  (Jellyfin, Local, Invidious, YouTube, Radio, then the rest; songs first for the video
  sites), and stay there when you leave the page and come back (✕ clears them).
  Playing a song plays just that song (the queue is kept); each result has
  a play button, and tapping a song opens its menu. Opening a source first (e.g. Jellyfin)
  and searching there gives the same results as searching first and then picking the source
- **Menu**: Settings → Menu reorders and hides the sidebar items; Settings → Phone tab
  bar picks up to 4 bottom tabs and their order (default Browse, Artists, Rooms,
  Queue), the rest sit under "More". Both are shared by all clients, stored on the server
- **Player**: tap play/pause, press and hold it to stop (a ring fills while held);
  titles too long for their space scroll slowly
- **Queue**: drag & drop reordering (mouse and touch), remove, shuffle, clear,
  save as an m3u playlist, repeat/single/random/consume modes
- **Unplayable tracks**: the next tracks in the queue are checked ahead of time
  (stream resolved and requested, for YouTube/Invidious/SoundCloud), and a track
  whose stream fails while playing (e.g. HTTP 403) is skipped instead of leaving
  playback stuck. Failed tracks get a yellow "!" in the queue with the error, and
  can be retried or removed. Needs no configuration (a Mopidy frontend in the extension)
- **Playlists**: create, add tracks to, remove tracks from, delete (m3u)
- **Cover art**: resolved and cached on the server, see [Cover art](#cover-art)
- **Rooms**: Snapcast per-client volume/mute, group mute, stream selection, renaming
- **Themes**: system/light/dark, accent colour, lock-screen controls (Media Session),
  installable as an app (PWA manifest), keyboard shortcuts (space, shift+←/→, `/`)

## Requirements

- Mopidy >= 4.0 (with Mopidy-HTTP enabled), Python >= 3.13
- Optional: Mopidy-Local (local library and [scan](#local-library-scan)),
  Mopidy-Jellyfin, a Snapcast server (Rooms view)

## Installation

```sh
pip install mopidy-melody
# or the latest development version from GitHub
pip install git+https://github.com/lukasheinz92/mopidy-melody
# or from a local checkout
pip install /path/to/mopidy-melody
```

For Docker, `pip install` it the same way in your Mopidy image's `Dockerfile`.
The compiled frontend is committed in `src/mopidy_melody/www`, so the image
needs no Node.js.

## Configuration

```ini
[melody]
enabled = true
title = Melody
album_uris =
    local:directory?type=album
    jellyfin:albums
artist_uris =
    local:directory?type=artist&role=albumartist
    jellyfin:artists
art_local = embedded, folder, backend
art_jellyfin = jellyfin, backend
art_other = backend
art_web = deezer, musicbrainz
# Browse & Search: items per source shown before "Show all"
search_artists = 5
search_albums = 5
search_tracks = 10
# optional per source (URI scheme): <source>_search_<artists|albums|tracks>
# invidious_search_tracks = 20
art_size = 1024
art_timeout = 8
art_cache_dir =
# Defaults to the [jellyfin] section's hostname/token
jellyfin_url =
jellyfin_token =
# e.g. http://snapserver:1780 - empty hides the Rooms view
snapcast_url =
```

## Cover art

`/melody/api/art?uri=...` resolves images on the server, caches them as scaled
JPEGs (`art_size`, plus 256/512 px variants), and remembers misses for 24 hours.
Sources are tried in order, depending on where the item comes from:

| Item             | Config key     | Default                     |
|------------------|----------------|-----------------------------|
| `local:`/`file:` | `art_local`    | `embedded, folder, backend` |
| `jellyfin:`      | `art_jellyfin` | `jellyfin, backend`         |
| anything else    | `art_other`    | `backend`                   |
| then, for all    | `art_web`      | `deezer, musicbrainz`       |

- `embedded`: pictures in the file's tags (ID3 APIC, FLAC/Ogg pictures, MP4 `covr`)
- `folder`: `cover.*`, `folder.*`, `front.*`, ... next to the file (`artist.*` for artists)
- `backend`: whatever the Mopidy backend reports via `core.library.get_images`
- `jellyfin`: the Jellyfin image API (tracks fall back to their album)
- `deezer`: Deezer search API (albums, tracks and artist photos, no key needed)
- `musicbrainz`: MusicBrainz release-group search + Cover Art Archive (rate-limited to 1 request/s)

Settings → "Cover art cache → Clear" drops the cache.

Wrong or missing cover? "Change cover…" (or "Change picture…" for artists) in a
track's, album's or artist's menu lets you pick a Deezer/MusicBrainz result, paste
an image URL or upload a file. Picked covers win over every source, survive
clearing the cache and can be undone from the same dialog ("Restore automatic").

## Local library scan

With Mopidy-Local enabled, Settings → Library → "Local files" runs
`mopidy local scan` (or `--force` for a full rescan) on the server in the
background at low CPU priority and shows its progress; only one scan runs at a
time. Mopidy-Local reads its database on every query, so no restart is needed.

## Persistent data

Picked covers (`covers/`) and the shared UI preferences (`prefs.json`) are stored
in Mopidy's data dir under `melody/` (in Docker:
`/home/mopidy/.local/share/mopidy/melody`). Mount that directory, or the whole
`/home/mopidy/.local/share/mopidy` (Mopidy-Local's library lives there too),
as a volume so they survive container rebuilds.

## Development

```sh
# Python side
uv venv --python 3.13 && uv pip install -e ".[dev]"
pytest && ruff check src tests

# Frontend (Svelte 5 + Vite), against a running Mopidy with Melody installed
cd frontend
npm install
MOPIDY_URL=http://<mopidy-host>:6680 npm run dev
npm run build        # writes ../src/mopidy_melody/www
```

PyGObject doesn't build on Windows; install Mopidy there with
`uv pip install --no-deps mopidy` plus its other dependencies. The tests never
touch GStreamer.

## License

Apache-2.0
