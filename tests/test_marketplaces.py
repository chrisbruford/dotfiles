#!/usr/bin/env python3
"""The plugin manifest and the settings template must agree on marketplace repos.

setup-claude-plugins.sh installs from plugins.json, and merge-claude-settings.py
enforces extraKnownMarketplaces from settings.json on every run, so a mismatch
repoints an installed marketplace at the other repo.

    python3 -m unittest discover -s tests -v
"""
import json
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLUGINS_MANIFEST = REPO / "config" / "claude" / "plugins.json"
SETTINGS_TEMPLATE = REPO / "config" / "claude" / "settings.json"


def manifest_sources():
    manifest = json.loads(PLUGINS_MANIFEST.read_text())
    return {m["name"]: m["source"] for m in manifest["marketplaces"]}


class MarketplaceTests(unittest.TestCase):
    def test_settings_and_plugin_manifest_name_the_same_marketplace_repos(self):
        settings = json.loads(SETTINGS_TEMPLATE.read_text())
        sources = manifest_sources()

        for name, entry in settings["extraKnownMarketplaces"].items():
            self.assertEqual(entry["source"]["repo"], sources[name], name)

    def test_spec_deliver_comes_from_the_personal_repo(self):
        self.assertEqual(manifest_sources()["spec-deliver"], "chrisbruford/spec-deliver")


if __name__ == "__main__":
    unittest.main()
