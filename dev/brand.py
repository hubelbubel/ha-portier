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


# Linien des Fingerabdrucks aus dem Panel (innen nach außen), ohne die innerste
RILLEN = (
    "M100.6 137.8A17.4 20.9 0 1 1 118.0 138.0",
    "M96.1 148.4A25.8 31.0 0 1 1 123.0 147.6",
    "M94.0 160.6A34.2 41.0 0 0 1 74.8 130.5 M74.3 124.8A34.2 41.0 0 1 1 128.1 157.1",
    "M86.6 169.4A42.6 51.1 0 0 1 92.3 77.7 M97.9 75.5A42.6 51.1 0 0 1 146.8 104.1 "
    "M148.9 110.8A42.6 51.1 0 0 1 131.1 168.2",
    "M84.0 181.3A51.0 61.2 0 0 1 57.8 140.7 M56.7 132.3A51.0 61.2 0 0 1 117.5 67.0 "
    "M124.4 69.2A51.0 61.2 0 0 1 135.4 178.2",
    "M73.9 188.0A59.4 71.3 0 0 1 48.5 141.4 M47.6 131.5A59.4 71.3 0 1 1 138.6 189.2",
    "M64.8 194.8A67.8 81.4 0 0 1 113.4 49.7 M122.7 51.6A67.8 81.4 0 0 1 145.5 197.2",
    "M62.0 207.1A76.2 91.4 0 0 1 33.8 103.3 M37.8 91.5A76.2 91.4 0 0 1 120.9 42.7 "
    "M131.1 46.1A76.2 91.4 0 0 1 153.3 204.1",
)


def svg(c: dict[str, str], size: int = 256) -> str:
    """Fingerabdruck in Messing, in der Mitte ein Schlüsselloch."""
    pfade = "".join(f'<path d="{d}"/>' for d in RILLEN)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="{size}" height="{size}">'
        '<g transform="translate(128 134) scale(1.3) translate(-110 -128)">'
        f'<g fill="none" stroke="{c["accent"]}" stroke-width="6.5" stroke-linecap="round">{pfade}</g>'
        f'<circle cx="109.5" cy="126" r="5.5" fill="{c["ink"]}"/>'
        f'<path d="M109.5 129v9" stroke="{c["ink"]}" stroke-width="5" stroke-linecap="round"/></g></svg>'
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
