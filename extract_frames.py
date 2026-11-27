#!/usr/bin/env python3
"""Extract 3 real frames (hook, mid, payoff) from a downloaded short-form video using nice -n 10 ffmpeg.

Prints JSON: {"duration_sec": float, "frames": [{"path": str, "ts": str, "label": str}, ...]}
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def probe_duration(video: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video),
        ],
        text=True,
    ).strip()
    return float(out)


def fmt_ts(sec: float) -> str:
    s = max(0, int(round(sec)))
    return f"{s // 60}:{s % 60:02d}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--timestamps", help="Optional comma-separated 3 timestamps in seconds, e.g. 1.5,14,32")
    args = ap.parse_args()

    dur = probe_duration(args.video)
    if args.timestamps:
        pts = [float(x.strip()) for x in args.timestamps.split(",")]
        if len(pts) != 3:
            raise SystemExit("--timestamps must have exactly 3 values")
    else:
        pts = [
            min(max(0.8, dur * 0.08), max(0.5, dur - 2.0)),
            dur * 0.48,
            max(1.0, dur * 0.86),
        ]

    labels = ["Hook", "Turn", "Payoff"]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for idx, (sec, lbl) in enumerate(zip(pts, labels), start=1):
        out_jpg = args.out_dir / f"{args.slug}-f{idx}.jpg"
        cmd = [
            "nice",
            "-n",
            "10",
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            f"{sec:.2f}",
            "-i",
            str(args.video),
            "-frames:v",
            "1",
            "-vf",
            "scale=360:-2",
            "-q:v",
            "4",
            str(out_jpg),
        ]
        subprocess.run(cmd, check=True)
        if not out_jpg.exists() or out_jpg.stat().st_size < 1024:
            raise SystemExit(f"Frame extraction failed or empty: {out_jpg}")
        frames.append({"path": str(out_jpg.resolve()), "ts": fmt_ts(sec), "label": lbl})

    print(json.dumps({"duration_sec": round(dur, 1), "frames": frames}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
