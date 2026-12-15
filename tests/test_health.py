from __future__ import annotations

import logging

from mopidy.models import TlTrack, Track

from mopidy_melody.health import QueueHealth, _Sync, probe_url

from .conftest import Future


def tl(tlid: int, uri: str, length: int | None = 200000) -> TlTrack:
    return TlTrack(tlid=tlid, track=Track(uri=uri, name=uri, length=length))


class FakeTranslate:
    def __init__(self, urls: dict[str, str | None]) -> None:
        self.urls = urls
        self.calls: list[str] = []

    def translate_uri(self, uri):
        self.calls.append(uri)
        return Future(self.urls.get(uri))


class FakeBackend:
    def __init__(self, urls):
        self.playback = FakeTranslate(urls)


class FakeBackends(list):
    def __init__(self, urls):
        super().__init__()
        backend = FakeBackend(urls)
        self.with_playback = {"youtube": backend, "invidious": backend}


class FakeTracklist:
    def __init__(self, tracks):
        self.tracks = tracks
        self.eot = None
        self.repeat = False

    def get_tl_tracks(self):
        return Future(list(self.tracks))

    def get_eot_tlid(self):
        return Future(self.eot)

    def get_repeat(self):
        return Future(self.repeat)


class FakePlayback:
    def __init__(self):
        self.current = None
        self.position = 0
        self.played: list[int | None] = []

    def get_current_tl_track(self):
        return Future(self.current)

    def get_time_position(self):
        return Future(self.position)

    def play(self, tlid=None):
        self.played.append(tlid)
        return Future(None)

    def stop(self):
        self.played.append(None)
        return Future(None)


class FakeCore:
    def __init__(self, tracks, urls=None):
        self.tracklist = FakeTracklist(tracks)
        self.playback = FakePlayback()
        self.backends = Future(FakeBackends(urls or {}))


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def make(tracks, urls=None, probe=lambda url: None):
    core = FakeCore(tracks, urls)
    clock = Clock()
    health = QueueHealth(core, _Sync(), _Sync(), probe=probe, clock=clock)
    return core, health, clock


def states(health):
    return {int(k): v["state"] for k, v in health.snapshot()["tracks"].items()}


def test_probes_the_next_remote_tracks_only():
    tracks = [
        tl(1, "youtube:video:a"),
        tl(2, "local:track:b"),
        tl(3, "youtube:video:c"),
        tl(4, "youtube:video:d"),
    ]
    urls = {"youtube:video:a": "https://x/a", "youtube:video:c": "https://x/c"}
    probed = []
    core, health, _ = make(tracks, urls, probe=lambda u: probed.append(u))
    core.playback.current = tracks[0]
    health.on_tracklist_changed()
    # Lookahead 2 after the current one: b (local, skipped) and c.
    assert probed == ["https://x/c"]
    assert states(health) == {3: "ok"}


def test_failed_probe_marks_track_and_it_is_skipped_when_reached():
    tracks = [tl(1, "local:track:a"), tl(2, "youtube:video:b"), tl(3, "local:track:c")]
    urls = {"youtube:video:b": "https://x/b"}
    core, health, _ = make(tracks, urls, probe=lambda u: "HTTP 403 Forbidden")
    core.playback.current = tracks[0]
    health.on_tracklist_changed()
    snap = health.snapshot()["tracks"]
    assert snap["2"] == {"state": "error", "error": "HTTP 403 Forbidden"}

    health.on_track_started(tracks[1])
    assert core.playback.played == [3]


def test_unresolvable_track_is_marked():
    tracks = [tl(1, "invidious:video:a")]
    _core, health, _ = make(tracks, {"invidious:video:a": None})
    health.on_tracklist_changed()
    assert health.snapshot()["tracks"]["1"]["state"] == "error"


def test_gst_error_near_end_blames_the_preloaded_track():
    tracks = [tl(1, "invidious:video:a"), tl(2, "youtube:video:b"), tl(3, "local:c")]
    core, health, clock = make(tracks)
    health.on_track_started(tracks[0])
    clock.now += 195
    core.playback.current = tracks[0]
    core.playback.position = 197000  # 3 s before the end of a 200 s track
    core.tracklist.eot = 2
    health.on_gst_error("GStreamer error: Forbidden")
    assert health.snapshot()["tracks"]["2"] == {"state": "error", "error": "Forbidden"}
    assert core.playback.played == [3]


def test_gst_error_at_start_blames_the_current_track():
    tracks = [tl(1, "youtube:video:a"), tl(2, "youtube:video:b")]
    urls = {"youtube:video:a": "https://x/a", "youtube:video:b": "https://x/b"}
    core, health, _clock = make(tracks, urls)
    health.on_track_started(tracks[0])
    core.playback.current = tracks[0]
    core.playback.position = 0
    health.on_gst_error("GStreamer error: Forbidden")
    assert states(health)[1] == "error"
    assert core.playback.played == [2]


def test_gst_error_on_last_track_stops_unless_repeat():
    tracks = [tl(1, "youtube:video:a")]
    core, health, _ = make(tracks)
    core.playback.current = tracks[0]
    health.on_gst_error("GStreamer error: Forbidden")
    assert core.playback.played == [None]


def test_log_handler_turns_log_lines_into_events():
    tracks = [tl(1, "youtube:video:a"), tl(2, "youtube:video:b")]
    core, health, _ = make(tracks)
    core.playback.current = tracks[0]
    health.install()
    try:
        logging.getLogger("mopidy.core._tracklist").warning(
            "Track is not playable: %s", "youtube:video:b"
        )
        logging.getLogger("mopidy.audio.gst").error("GStreamer error: Forbidden")
    finally:
        health.uninstall()
    assert states(health) == {1: "error", 2: "error"}


def test_retry_and_pruning():
    tracks = [tl(1, "youtube:video:a"), tl(2, "youtube:video:b")]
    results = iter(["HTTP 403 Forbidden", None])
    core, health, _ = make(
        tracks,
        {"youtube:video:a": "https://x/a", "youtube:video:b": "https://x/b"},
        probe=lambda u: next(results) if u.endswith("/a") else None,
    )
    health.on_tracklist_changed()
    assert states(health) == {1: "error", 2: "ok"}
    health.retry(1)
    assert states(health) == {1: "ok", 2: "ok"}
    core.tracklist.tracks = [tracks[1]]
    health.on_tracklist_changed()
    assert states(health) == {2: "ok"}


def test_probe_url_files(tmp_path):
    f = tmp_path / "a.webm"
    f.write_bytes(b"x")
    assert probe_url(str(f)) is None
    assert probe_url(f.as_uri()) is None
    assert probe_url((tmp_path / "missing.webm").as_uri()) == "File not found"
    assert probe_url("appsrc://") is None
