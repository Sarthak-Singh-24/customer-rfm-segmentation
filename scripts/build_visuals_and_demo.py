"""Generate star-schema diagrams, charts, interactive HTML dashboard, and demo video."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rfm.demo_video import build_demo_video
from rfm.visuals import main as build_visuals


def main() -> None:
    build_visuals()
    mp4_path = build_demo_video()
    print(f"Walkthrough video generated at {mp4_path}")


if __name__ == "__main__":
    main()
