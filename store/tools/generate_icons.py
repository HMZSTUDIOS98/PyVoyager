"""Generate the PyVoyager Store SVG icon set using Python's standard library."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "icons"
SHAPES = {
    "notes": '<path d="M5 19h14M6 14l-1 4 4-1L20 6l-3-3zM14 6l4 4"/>',
    "sparkle": '<path d="m12 2 2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5z"/>',
    "timer": '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 3"/>',
    "reading": '<path d="M5 4h14v16H5zM8 8h8M8 12h8M8 16h5"/>',
    "tabs": '<rect x="3" y="5" width="18" height="15" rx="3"/><path d="M3 10h18M7 8h2"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 5v7l-4 4"/>',
    "extension": '<path d="M4 5h6a3 3 0 1 1 5 0h5v6a3 3 0 1 0 0 5v4H4v-6a3 3 0 1 0 0-5z"/>',
}
COLORS = [("#393164", "#c1b9ff"), ("#193e49", "#67e1e3"), ("#493354", "#e6a9ff")]
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for i, (name, shape) in enumerate(SHAPES.items()):
        bg, fg = COLORS[i % len(COLORS)]
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
               f'<rect width="64" height="64" rx="18" fill="{bg}"/>'
               f'<g transform="translate(14 14) scale(1.5)" fill="none" stroke="{fg}" '
               f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{shape}</g></svg>')
        (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
if __name__ == "__main__":
    main()
