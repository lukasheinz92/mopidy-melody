from mopidy_melody import Extension


def deserialize(**values: str):
    schema = Extension().get_config_schema()
    base = {
        "enabled": "true",
        "title": "Melody",
        "album_uris": "",
        "artist_uris": "",
        "art_local": "",
        "art_jellyfin": "",
        "art_other": "",
        "art_web": "",
        "search_artists": "5",
        "search_albums": "5",
        "search_tracks": "10",
        "art_size": "1024",
        "art_timeout": "8",
        "art_cache_dir": "",
        "jellyfin_url": "",
        "jellyfin_token": "",
        "snapcast_url": "",
    }
    return schema.deserialize({**base, **values})


def test_defaults_have_no_overrides():
    result, errors = deserialize()
    assert errors == {}
    assert result["search_tracks"] == 10
    assert result["search_overrides"] == {}


def test_per_source_overrides():
    result, errors = deserialize(
        invidious_search_tracks="20",
        invidious_search_albums="3",
        youtube_search_artists="1",
    )
    assert errors == {}
    assert result["search_overrides"] == {
        "invidious": {"tracks": 20, "albums": 3},
        "youtube": {"artists": 1},
    }
    shown = Extension().get_config_schema().serialize(result)
    assert shown["invidious_search_tracks"] == "20"


def test_bad_override_and_unknown_key_are_errors():
    _, errors = deserialize(invidious_search_tracks="0", invidious_search_songs="5")
    assert "invidious_search_tracks" in errors
    assert "unknown config key" in errors["invidious_search_songs"]
