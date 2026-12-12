#!/usr/bin/env python3
"""Write the iTerm "Herdr" dynamic profile. iTerm reloads it as soon as the file changes."""
import json, os

PROFILE = os.path.expanduser("~/Library/Application Support/iTerm2/DynamicProfiles/herdr.json")
GUID = "6B1F3C2E-8E57-4C1A-9D1E-48A1D5C0B7E1"

# Herdr's built-in "graphite" theme, read from the running app's theme() on 2026-12-12.
PAL = {
    "background": "#17191d", "foreground": "#d2d4d9", "cursor": "#d2d4d9", "selection": "#394454",
    "ansi": ["#45484f", "#dc8c95", "#a6bd91", "#d8be87", "#96b2d7", "#b5a2ce", "#8cbdc3", "#d2d4d9",
             "#818793", "#f0a5ad", "#bad5a2", "#ead2a1", "#b0cbef", "#cbb7e6", "#a4d5db", "#f0f0f2"],
}


def color(hexstr):
    r, g, b = (int(hexstr[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return {"Red Component": r, "Green Component": g, "Blue Component": b, "Alpha Component": 1, "Color Space": "sRGB"}


def build(pal):
    p = {
        "Name": "Herdr",
        "Guid": GUID,
        "Dynamic Profile Parent Name": "Default",   # keep the Default profile's keys and other settings
        "Custom Command": "Yes",
        "Command": os.path.expanduser("~/.config/iterm2/herdr-tab"),
        # Herdr defaults: JetBrains Mono 14, weight 500, bold 700, no ligatures, line height and cell width 1.
        "Normal Font": "JetBrainsMono-Medium 14",
        "Use Non-ASCII Font": True,
        "Non Ascii Font": "MesloLGS-NF-Regular 14",  # Nerd Font glyphs for the prompt
        "Use Bold Font": True,
        "Use Bright Bold": False,
        "ASCII Ligatures": False,
        "Non-ASCII Ligatures": False,
        "Horizontal Spacing": 1,
        "Vertical Spacing": 1,
        "Minimum Contrast": 0,
        # Herdr main layout terminal_padding [6, 18]: 6 px top/bottom, 18 px sides.
        "Top/Bottom Margins": 6,
        "Side Margins": 18,
        "Background Color": color(pal["background"]),
        "Foreground Color": color(pal["foreground"]),
        "Bold Color": color(pal["foreground"]),
        "Cursor Color": color(pal["cursor"]),
        "Cursor Text Color": color(pal["background"]),
        "Selection Color": color(pal["selection"]),
        "Selected Text Color": color(pal["foreground"]),
        "Link Color": color(pal["ansi"][4]),
        # Hotkey window: Shift + the key left of 1 (ISO § key, key code 10; ± with Shift) slides a
        # chromeless full-width window down from the top of the screen with the cursor, and back up.
        # Window Type applies to every Herdr window, not only the hotkey one.
        "Has Hotkey": True,
        "HotKey Key Code": 10,
        "HotKey Modifier Flags": 131072,  # Shift
        "HotKey Characters": "±",
        "HotKey Characters Ignoring Modifiers": "±",
        "HotKey Activated By Modifier": False,
        "HotKey Modifier Activation": 0,
        "HotKey Alternate Shortcuts": [],
        "HotKey Window Animates": True,
        "HotKey Window AutoHides": True,   # hide when it loses focus
        "HotKey Window Floats": True,      # above other apps' windows
        "HotKey Window Reopens On Activation": False,
        "HotKey Window Dock Click Action": 0,
        "Window Type": 2,                  # full-width, top of screen
        "Screen": -2,                      # the screen with the cursor
    }
    for i, c in enumerate(pal["ansi"]):
        p[f"Ansi {i} Color"] = color(c)
    return {"Profiles": [p]}


if __name__ == "__main__":
    os.makedirs(os.path.dirname(PROFILE), exist_ok=True)
    with open(PROFILE, "w") as f:
        json.dump(build(PAL), f, indent=2)
    print(f"Wrote {PROFILE}")
