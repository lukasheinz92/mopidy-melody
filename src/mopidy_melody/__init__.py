from __future__ import annotations

import pathlib
import re
from importlib.metadata import version
from typing import TYPE_CHECKING, Any

from mopidy import config, ext

if TYPE_CHECKING:
    from mopidy.core import CoreProxy

__version__ = version("mopidy-melody")

ART_SOURCES = ("embedded", "folder", "backend", "jellyfin", "deezer", "musicbrainz")

SEARCH_KINDS = ("artists", "albums", "tracks")
# Per-source search limits, e.g. invidious_search_tracks = 20.
_SEARCH_OVERRIDE = re.compile(r"^([a-z][a-z0-9-]*)_search_(artists|albums|tracks)$")


class MelodySchema(config.ConfigSchema):
    """[melody] schema that also accepts <source>_search_<kind> keys.

    Their source names (URI schemes) can't be listed upfront, and Mopidy
    disables an extension whose section has unknown keys. They are collected
    into "search_overrides": {scheme: {kind: n}}.
    """

    _limit = config.Integer(minimum=1, maximum=100)

    def deserialize(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        rest: dict[str, Any] = {}
        overrides: dict[str, dict[str, int]] = {}
        errors: dict[str, Any] = {}
        for key, value in values.items():
            m = _SEARCH_OVERRIDE.match(key)
            if not m or key in self:
                rest[key] = value
                continue
            try:
                overrides.setdefault(m[1], {})[m[2]] = self._limit.deserialize(value)
            except ValueError as e:
                errors[key] = str(e)
        result, base_errors = super().deserialize(rest)
        result["search_overrides"] = overrides
        return result, {**base_errors, **errors}

    def serialize(
        self, values: dict[str, Any], display: bool = False
    ) -> dict[str, Any]:
        result = super().serialize(values, display)
        for scheme, limits in (values.get("search_overrides") or {}).items():
            for kind, n in limits.items():
                result[f"{scheme}_search_{kind}"] = self._limit.serialize(n, display)
        return result


class Extension(ext.Extension):
    dist_name = "mopidy-melody"
    ext_name = "melody"
    version = __version__

    def get_default_config(self) -> str:
        return config.read(pathlib.Path(__file__).parent / "ext.conf")

    def get_config_schema(self) -> config.ConfigSchema:
        schema = MelodySchema(self.ext_name, dict(super().get_config_schema()))
        schema["title"] = config.String()
        schema["album_uris"] = config.List(optional=True)
        schema["artist_uris"] = config.List(optional=True)
        for key in ("art_local", "art_jellyfin", "art_other", "art_web"):
            schema[key] = config.List(optional=True)
        for kind in SEARCH_KINDS:
            schema[f"search_{kind}"] = config.Integer(minimum=1, maximum=100)
        schema["art_size"] = config.Integer(minimum=128, maximum=4096)
        schema["art_timeout"] = config.Integer(minimum=1, maximum=60)
        schema["art_cache_dir"] = config.Path(optional=True)
        schema["jellyfin_url"] = config.String(optional=True)
        schema["jellyfin_token"] = config.Secret(optional=True)
        schema["snapcast_url"] = config.String(optional=True)
        return schema

    def setup(self, registry: ext.Registry) -> None:
        from .frontend import HealthFrontend

        registry.add("http:app", {"name": self.ext_name, "factory": factory})
        registry.add("frontend", HealthFrontend)


def factory(config: dict[str, Any], core: CoreProxy) -> list[tuple]:
    from . import health
    from .art import ArtResolver
    from .scan import LocalScanner
    from .web import Prefs, make_handlers

    # User choices (covers, menu) live in the data dir so they survive cache
    # clears; mount it as a volume in Docker.
    data_dir = Extension.get_data_dir(config)
    resolver = ArtResolver(
        config, core, Extension.get_cache_dir(config), data_dir / "covers"
    )
    local = config.get("local") or {}
    scanner = LocalScanner() if local.get("enabled") else None
    return make_handlers(
        config,
        core,
        resolver,
        Prefs(data_dir / "prefs.json"),
        scanner,
        # The frontend actor may start after the web app; look it up per request.
        health.instance,
    )
