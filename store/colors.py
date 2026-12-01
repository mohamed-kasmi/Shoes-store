"""Color helpers for rendering product color swatches."""
# Common color names -> hex values. Unknown names fall back to CSS color names.
COLOR_HEX = {
    "black": "#1E1E1E",
    "white": "#FFFFFF",
    "brown": "#6F4E37",
    "beige": "#E6D5B8",
    "navy": "#1B2A4A",
    "gray": "#8A8A8A",
    "grey": "#8A8A8A",
    "red": "#C0392B",
    "green": "#2E7D32",
    "blue": "#2C6FB7",
    "tan": "#D2B48C",
    "cream": "#F3EFE8",
    "olive": "#6B7A3A",
    "burgundy": "#6E1E2A",
    "pink": "#E6B9A6",
    "yellow": "#E3B23C",
}


def color_hex(name):
    """Return a hex color for a given color name (falls back to the name itself)."""
    return COLOR_HEX.get((name or "").strip().lower(), (name or "#CCCCCC").strip())


def color_options(color_names):
    """Build a list of {name, hex} dicts for swatch rendering."""
    return [{"name": c, "hex": color_hex(c)} for c in color_names]