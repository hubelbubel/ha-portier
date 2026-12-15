#!/usr/bin/env python3
"""Zeichen der Integration. Die Zeichnung in svg() für jede Integration neu gestalten.

Erzeugt docs/logo.svg, docs/logo-dark.svg und brand/icon.png, dark_icon.png (+@2x).
Aufruf: python dev/brand.py  (Playwright + Chrome/Chromium)
"""

from __future__ import annotations

from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

DOMAIN = "portier"
LIGHT = {"ink": "#1b1a17", "accent": "#94702f"}
DARK = {"ink": "#ece8e1", "accent": "#d6b370"}


RINGE = (
    "M112.6 152.4A24 24 0 1 1 143.4 152.4",
    "M102.8 171.3A45 45 0 0 1 102.8 96.7",
    "M114.1 91.2A45 45 0 0 1 153.2 171.3",
    "M95.0 191.2A66 66 0 0 1 66.0 111.4",
    "M74.6 95.2A66 66 0 0 1 177.0 89.8",
    "M187.3 105.1A66 66 0 0 1 161.0 191.2",
    "M87.2 210.8A87 87 0 0 1 41.8 146.1",
    "M41.8 121.9A87 87 0 0 1 149.0 49.6",
    "M171.5 58.7A87 87 0 0 1 214.2 146.1",
    "M207.5 169.4A87 87 0 0 1 168.8 210.8",
    "M70.8 225.6A108 108 0 0 1 38.5 73.6",
    "M58.6 51.3A108 108 0 0 1 185.2 42.4",
    "M208.3 61.7A108 108 0 0 1 185.2 225.6",
)


def svg(c: dict[str, str], size: int = 256) -> str:
    """Fingerabdruck aus fünf gleichmäßig runden Linien mit Unterbrechungen, innen ein Schlüsselloch."""
    pfade = "".join(f'<path d="{d}"/>' for d in RINGE)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="{size}" height="{size}">'
        f'<g fill="none" stroke="{c["accent"]}" stroke-width="12" stroke-linecap="round">{pfade}</g>'
        f'<circle cx="128" cy="128" r="9" fill="{c["ink"]}"/>'
        f'<path d="M128 133v14" stroke="{c["ink"]}" stroke-width="8" stroke-linecap="round"/></svg>'
    )


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    out = root / "custom_components" / DOMAIN / "brand"
    out.mkdir(parents=True, exist_ok=True)
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "logo.svg").write_text(svg(LIGHT) + "\n")
    (root / "docs" / "logo-dark.svg").write_text(svg(DARK) + "\n")
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch()
        for name, palette in (("icon", LIGHT), ("dark_icon", DARK)):
            for px, suffix in ((256, ""), (512, "@2x")):
                page = browser.new_page(viewport={"width": px, "height": px})
                page.set_content(f'<body style="margin:0;background:transparent">{svg(palette, px)}</body>')
                page.screenshot(
                    path=str(out / f"{name}{suffix}.png"),
                    omit_background=True,
                    clip={"x": 0, "y": 0, "width": px, "height": px},
                )
                page.close()
        browser.close()
    print("ok")


if __name__ == "__main__":
    main()
