"""Mopidy frontend actor: feeds core events into the queue health checker."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pykka
from mopidy.core import CoreListener

from . import health

if TYPE_CHECKING:
    from mopidy.core import CoreProxy
    from mopidy.models import TlTrack


class HealthFrontend(pykka.ThreadingActor, CoreListener):
    def __init__(self, config: dict, core: CoreProxy) -> None:
        super().__init__()
        self.health = health.QueueHealth(core)

    def on_start(self) -> None:
        health.set_instance(self.health)
        self.health.install()
        self.health.on_tracklist_changed()

    def on_stop(self) -> None:
        self.health.uninstall()
        health.set_instance(None)

    def tracklist_changed(self) -> None:
        self.health.on_tracklist_changed()

    def track_playback_started(self, tl_track: TlTrack) -> None:
        self.health.on_track_started(tl_track)
