# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 291 (pro-social screen catalog & callable resolution)."""
from __future__ import annotations

import census
from census import get_prosocial_screen, list_prosocial_screens


def test_prosocial_screen_catalog_all_entries_resolve_and_are_exported():
    entries = list_prosocial_screens()
    assert len(entries) >= 50
    names = [e["name"] for e in entries]
    assert len(names) == len(set(names)), "duplicate names in PROSOCIAL_SCREEN_CATALOG"

    for entry in entries:
        fn = get_prosocial_screen(entry["name"])
        assert callable(fn)
        assert hasattr(census, entry["name"]), f"{entry['name']} not exported in census.__init__"

    epi = list_prosocial_screens(category="epidemiology")
    assert len(epi) >= 5
