"""Queue health: test upcoming tracks before they play, and skip tracks whose
stream fails.

Mopidy skips a track by itself only when its backend refuses it. A stream that
fails inside GStreamer (e.g. a YouTube URL answering 403 Forbidden) just stops
the audio while core keeps reporting "playing" at 0:00, so the queue hangs.
This module

- probes the next few tracks in the queue (resolves the stream URL through the
  backend and requests its first bytes) and remembers failures per tlid,
- watches Mopidy's log for "GStreamer error: ..." and "Track is not playable"
  and then marks the failed track and plays the next healthy one,
- skips a marked track when playback reaches it anyway.

The web UI reads the marks from /melody/api/queue/health and shows them in the
queue.
"""

from __future__ import annotations

import logging
import pathlib
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import Executor, ThreadPoolExecutor
from typing import TYPE_CHECKING, Any

import httpx
import pykka

if TYPE_CHECKING:
    from collections.abc import Callable

    from mopidy.models import TlTrack

logger = logging.getLogger(__name__)

# How many upcoming tracks are probed. Remote stream URLs expire after a few
# hours, and resolving a YouTube track downloads it, so not the whole queue.
LOOKAHEAD = 2
RESOLVE_TIMEOUT = 90
PROBE_TIMEOUT = 10
# A track that passed the probe is probed again after this many seconds.
OK_TTL = 30 * 60
# A GStreamer error this close to the end of the current track (ms) is blamed on
# the next track, which Mopidy is preparing then (gapless playback).
PRELOAD_WINDOW = 20000
# Remote schemes whose tracks are worth probing; local files rarely fail.
PROBE_SCHEMES = frozenset({"youtube", "yt", "invidious", "ytmusic", "soundcloud"})


class _Sync(Executor):
    """Runs submitted work at once (tests)."""

    def submit(self, fn, /, *args, **kwargs):  # type: ignore[override]
        fn(*args, **kwargs)


def probe_url(url: str, timeout: float = PROBE_TIMEOUT) -> str | None:
    """Request the first bytes of a stream. Returns an error message or None."""
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme in ("http", "https"):
        try:
            with httpx.stream(
                "GET",
                url,
                headers={"Range": "bytes=0-1023"},
                follow_redirects=True,
                timeout=timeout,
            ) as resp:
                if resp.status_code >= 400:
                    return f"HTTP {resp.status_code} {resp.reason_phrase}".strip()
        except httpx.HTTPError as e:
            return f"Stream unreachable: {e}" if str(e) else "Stream unreachable"
        return None
    if parsed.scheme == "file" or not parsed.scheme or len(parsed.scheme) == 1:
        path = (
            urllib.request.url2pathname(parsed.path) if parsed.scheme == "file" else url
        )
        if not pathlib.Path(path).exists():
            return "File not found"
    return None


class QueueHealth:
    def __init__(
        self,
        core: Any,
        executor: Executor | None = None,
        checker: Executor | None = None,
        probe: Callable[[str], str | None] = probe_url,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.core = core
        # Events and recovery; probes (which can take a minute) run apart so a
        # slow resolve never delays skipping a failed track.
        self.executor = executor or ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="melody-health"
        )
        self.checker = checker or ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="melody-probe"
        )
        self.probe = probe
        self.clock = clock
        self.lock = threading.Lock()
        # tlid -> {"state": "checking" | "ok" | "error", "error": str, "at": float}
        self.status: dict[int, dict[str, Any]] = {}
        self.version = 0
        self.started_at = 0.0
        self.error_seq = 0
        self.log_handler = _LogHandler(self)

    # ------------------------------------------------------------ public

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            tracks = {
                str(tlid): {"state": s["state"], "error": s.get("error")}
                for tlid, s in self.status.items()
            }
            return {"version": self.version, "tracks": tracks}

    def retry(self, tlid: int) -> None:
        """Forget a track's result so it is probed (and played) again."""
        with self.lock:
            if self.status.pop(tlid, None) is not None:
                self.version += 1
        self.checker.submit(self._check_upcoming, [tlid])

    def install(self) -> None:
        logging.getLogger("mopidy.audio.gst").addHandler(self.log_handler)
        logging.getLogger("mopidy.core").addHandler(self.log_handler)

    def uninstall(self) -> None:
        logging.getLogger("mopidy.audio.gst").removeHandler(self.log_handler)
        logging.getLogger("mopidy.core").removeHandler(self.log_handler)

    # ------------------------------------------------------------ events

    def on_tracklist_changed(self) -> None:
        self.executor.submit(self._tracklist_changed)

    def on_track_started(self, tl_track: TlTrack) -> None:
        self.started_at = self.clock()
        if self._state(tl_track.tlid) == "error":
            # Mopidy got to a track that already failed: don't hang on it.
            self.executor.submit(self._skip_from, tl_track.tlid)
        else:
            self.checker.submit(self._check_upcoming)

    def on_gst_error(self, message: str) -> None:
        with self.lock:
            self.error_seq += 1
            seq = self.error_seq
        self.executor.submit(self._recover, seq, message)

    def on_not_playable(self, uri: str) -> None:
        self.executor.submit(self._mark_uri, uri, "Not playable: the source refused it")

    # ------------------------------------------------------------ work

    def _get(self, future: Any, timeout: float = 10) -> Any:
        return future.get(timeout=timeout) if hasattr(future, "get") else future

    def _state(self, tlid: int) -> str | None:
        with self.lock:
            s = self.status.get(tlid)
            return s["state"] if s else None

    def _set(self, tlid: int, state: str, error: str | None = None) -> None:
        with self.lock:
            old = self.status.get(tlid)
            if old and old["state"] == state and old.get("error") == error:
                return
            self.status[tlid] = {"state": state, "error": error, "at": self.clock()}
            self.version += 1

    def _tracklist_changed(self) -> None:
        tl_tracks = self._get(self.core.tracklist.get_tl_tracks())
        alive = {t.tlid for t in tl_tracks}
        with self.lock:
            gone = [tlid for tlid in self.status if tlid not in alive]
            for tlid in gone:
                del self.status[tlid]
            if gone:
                self.version += 1
        self.checker.submit(self._check_upcoming)

    def _upcoming(self, tl_tracks: list[TlTrack]) -> list[TlTrack]:
        current = self._get(self.core.playback.get_current_tl_track())
        tlids = [t.tlid for t in tl_tracks]
        start = (
            tlids.index(current.tlid) + 1 if current and current.tlid in tlids else 0
        )
        return tl_tracks[start : start + LOOKAHEAD]

    def _check_upcoming(self, extra: list[int] | None = None) -> None:
        try:
            tl_tracks = self._get(self.core.tracklist.get_tl_tracks())
            targets = self._upcoming(tl_tracks)
            if extra:
                targets += [
                    t for t in tl_tracks if t.tlid in extra and t not in targets
                ]
            now = self.clock()
            for tl in targets:
                if tl.track.uri.split(":", 1)[0] not in PROBE_SCHEMES:
                    continue
                with self.lock:
                    s = self.status.get(tl.tlid)
                if s and (s["state"] == "error" or now - s["at"] < OK_TTL):
                    continue
                self._check(tl)
        except Exception:
            logger.exception("Melody: checking the queue failed")

    def _check(self, tl: TlTrack) -> None:
        self._set(tl.tlid, "checking")
        error = self._resolve_and_probe(tl.track.uri)
        # The track may have been removed or retried meanwhile.
        if self._state(tl.tlid) != "checking":
            return
        if error:
            logger.warning("Melody: %s is not playable: %s", tl.track.uri, error)
            self._set(tl.tlid, "error", error)
        else:
            self._set(tl.tlid, "ok")

    def _resolve_and_probe(self, uri: str) -> str | None:
        backends = self._get(getattr(self.core, "backends", None))
        backend = getattr(backends, "with_playback", {}).get(uri.split(":", 1)[0])
        if backend is None:
            return None  # can't tell; let playback decide
        try:
            url = backend.playback.translate_uri(uri).get(timeout=RESOLVE_TIMEOUT)
        except pykka.Timeout:
            return "Timed out resolving the stream"
        except Exception as e:
            return f"Could not resolve the stream: {e}"
        if not url:
            return "Not playable: no stream found"
        return self.probe(url)

    def _mark_uri(self, uri: str, error: str) -> None:
        current = self._get(self.core.playback.get_current_tl_track())
        tl_tracks = self._get(self.core.tracklist.get_tl_tracks())
        # Mopidy logs the track it gave up on; prefer the one at/after current.
        tlids = [t.tlid for t in tl_tracks]
        start = tlids.index(current.tlid) if current and current.tlid in tlids else 0
        for tl in tl_tracks[start:] + tl_tracks[:start]:
            if tl.track.uri == uri:
                self._set(tl.tlid, "error", error)
                return

    def _recover(self, seq: int, message: str) -> None:
        """A stream failed in GStreamer: mark the track, play the next one."""
        if seq != self.error_seq:
            return  # a newer error is queued; handle that one
        try:
            current = self._get(self.core.playback.get_current_tl_track())
            if current is None:
                return
            position = self._get(self.core.playback.get_time_position()) or 0
            length = current.track.length
            failed = current
            if (
                length
                and position > length - PRELOAD_WINDOW
                and self.clock() - self.started_at > PRELOAD_WINDOW / 1000
            ):
                # Gapless: Mopidy was switching to the next track when it failed.
                eot = self._get(self.core.tracklist.get_eot_tlid())
                tl_tracks = self._get(self.core.tracklist.get_tl_tracks())
                failed = next((t for t in tl_tracks if t.tlid == eot), current)
            error = message.removeprefix("GStreamer error: ") or "Playback failed"
            logger.warning("Melody: skipping %s (%s)", failed.track.uri, error)
            self._set(failed.tlid, "error", error)
            self._skip_from(failed.tlid)
        except Exception:
            logger.exception("Melody: recovering from a playback error failed")

    def _skip_from(self, tlid: int) -> None:
        """Play the first track after `tlid` that isn't marked as failed."""
        tl_tracks = self._get(self.core.tracklist.get_tl_tracks())
        tlids = [t.tlid for t in tl_tracks]
        if tlid not in tlids:
            return
        i = tlids.index(tlid)
        after = tl_tracks[i + 1 :]
        if self._get(self.core.tracklist.get_repeat()):
            after += tl_tracks[: i + 1]
        for tl in after:
            if self._state(tl.tlid) != "error":
                self._get(self.core.playback.play(tlid=tl.tlid))
                return
        self._get(self.core.playback.stop())


class _LogHandler(logging.Handler):
    """Turns Mopidy's own error log lines into events (they aren't events)."""

    def __init__(self, health: QueueHealth) -> None:
        super().__init__(logging.WARNING)
        self.health = health

    def emit(self, record: logging.LogRecord) -> None:
        try:
            if record.name == "mopidy.audio.gst" and record.levelno >= logging.ERROR:
                self.health.on_gst_error(record.getMessage())
            elif (
                record.name.startswith("mopidy.core")
                and isinstance(record.msg, str)
                and record.msg.startswith("Track is not playable")
                and record.args
            ):
                self.health.on_not_playable(str(record.args[0]))
        except Exception:
            self.handleError(record)


# Set by the frontend actor, read by the web handlers (same process).
_instance: QueueHealth | None = None


def instance() -> QueueHealth | None:
    return _instance


def set_instance(value: QueueHealth | None) -> None:
    global _instance
    _instance = value
