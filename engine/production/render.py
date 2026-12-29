"""Render a scene blueprint to a narrated MP4.

Example:
  python -m engine.production.render examples/columbus_blueprint.json narration.mp3 output.mp4 --music music.mp3
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .video_export import assemble_video


def main() -> None:
    parser=argparse.ArgumentParser(description="Render a narrated Stickman story video.")
    parser.add_argument("blueprint",type=Path)
    parser.add_argument("narration",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--music",type=Path)
    parser.add_argument("--effects",type=Path,help="Optional effects/ambience audio bed")
    parser.add_argument("--format",choices=("short","long"))
    parser.add_argument("--fps",type=int,default=30)
    args=parser.parse_args()
    blueprint=json.loads(args.blueprint.read_text(encoding="utf-8"))
    result=assemble_video(
        blueprint,args.narration,args.output,music_audio=args.music,
        effects_audio=args.effects,video_format=args.format,fps=args.fps,
    )
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
