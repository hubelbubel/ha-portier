#!/usr/bin/env python3
"""Erzeugt den Alarmton der Alarmanlage: frontend/alarm.mp3, 60 s Zweiton-Sirene.

Aufruf (im Hauptordner, braucht ffmpeg):  python dev/ton.py
"""

from __future__ import annotations

from pathlib import Path
import subprocess

ZIEL = Path(__file__).parents[1] / "custom_components" / "portier" / "frontend" / "alarm.mp3"
SEKUNDEN = 60
# Auf- und absteigender Ton 700–1500 Hz, dreimal je Sekunde; Obertöne machen ihn lauter
PHASE = "2*PI*(1100*t-400/(2*PI*3)*cos(2*PI*3*t))"
TON = f"0.6*sin({PHASE})+0.25*sin(2*{PHASE})+0.12*sin(3*{PHASE})"

if __name__ == "__main__":
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc='{TON}':s=44100:d={SEKUNDEN}",
         "-map_metadata", "-1", "-ac", "2", "-b:a", "64k", str(ZIEL)],
        check=True,
    )
    print(ZIEL, ZIEL.stat().st_size)
