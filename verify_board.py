#!/usr/bin/env python3
"""Deterministic verifier for Format Scout daily JSON data and compiled HTML board.

Exit 0 = VERIFIED. Non-zero = NOT VERIFIED (prints every failed predicate).
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

YT_SHORT_RE = re.compile(r"^https://(www\.)?youtube\.com/shorts/[A-Za-z0-9_-]{8,}$")
IG_REEL_RE = re.compile(r"^https://(www\.)?instagram\.com/(reel|reels|[^/]+/reel)/[A-Za-z0-9_-]{6,}/?(\?.*)?$")
FORBIDDEN_WORDS = ("TODO", "TBD", "example.com", "placeholder.com", "lorem ipsum")


def check_live_url(url: str, timeout: int = 10) -> tuple[bool, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return (200 <= resp.status < 400), f"HTTP {resp.status}"
    except Exception as e:
        return False, str(e)


def verify(data_path: Path, html_path: Path | None, live_http: bool = False) -> list[str]:
    errors: list[str] = []

    if not data_path.exists():
        return [f"Missing data JSON: {data_path}"]

    try:
        report = json.loads(data_path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"Invalid JSON in {data_path}: {e}"]

    for key in ("date", "grok_bot", "picks"):
        if key not in report:
            errors.append(f"Missing top-level field: {key}")

    picks = report.get("picks", [])
    if not isinstance(picks, list):
        return errors + ["'picks' must be a list"]

    if len(picks) < 6:
        errors.append(f"Expected at least 6 picks, found {len(picks)}")

    yt_count = sum(1 for p in picks if p.get("platform") == "youtube_shorts")
    ig_count = sum(1 for p in picks if p.get("platform") == "instagram_reels")
    if yt_count < 3:
        errors.append(f"Expected at least 3 youtube_shorts picks, found {yt_count}")
    if ig_count < 3:
        errors.append(f"Expected at least 3 instagram_reels picks, found {ig_count}")

    seen_urls: set[str] = set()
    seen_creators: set[str] = set()
    seen_families: set[str] = set()

    required_fields = (
        "id",
        "platform",
        "format_name",
        "format_family",
        "title",
        "creator",
        "url",
        "duration_sec",
        "mechanic_open",
        "mechanic_engine",
        "mechanic_ending",
        "why_different",
        "experiment_recipe",
        "frames",
        "verification",
    )

    for idx, p in enumerate(picks):
        label = f"pick[{idx}] ({p.get('id', '?')})"
        for f in required_fields:
            val = p.get(f)
            if val is None or (isinstance(val, str) and not val.strip()):
                errors.append(f"{label}: missing or empty '{f}'")

        url = str(p.get("url", "")).strip()
        platform = p.get("platform")
        if platform == "youtube_shorts" and not YT_SHORT_RE.match(url):
            errors.append(f"{label}: invalid YouTube Shorts URL: {url}")
        elif platform == "instagram_reels" and not IG_REEL_RE.match(url):
            errors.append(f"{label}: invalid Instagram Reel URL: {url}")
        elif platform not in ("youtube_shorts", "instagram_reels"):
            errors.append(f"{label}: unknown platform '{platform}'")

        norm_url = url.split("?")[0].rstrip("/")
        if norm_url in seen_urls:
            errors.append(f"{label}: duplicate URL {norm_url}")
        seen_urls.add(norm_url)

        creator = str(p.get("creator", "")).strip().lower()
        if creator in seen_creators:
            errors.append(f"{label}: duplicate creator {creator}")
        seen_creators.add(creator)

        family = str(p.get("format_family", "")).strip().lower()
        if family in seen_families:
            errors.append(f"{label}: duplicate format_family '{family}'")
        seen_families.add(family)

        dur = p.get("duration_sec")
        if not isinstance(dur, (int, float)) or dur <= 0 or dur > 180:
            errors.append(f"{label}: duration_sec out of short-form range (1-180s): {dur}")

        frames = p.get("frames", [])
        if not isinstance(frames, list) or len(frames) != 3:
            errors.append(f"{label}: expected exactly 3 real extracted frames, got {len(frames) if isinstance(frames, list) else type(frames)}")
        else:
            for fi, fr in enumerate(frames):
                fpath = Path(fr.get("path", "")) if isinstance(fr, dict) else Path(str(fr))
                if not fpath.is_absolute():
                    fpath = (data_path.parent.parent / fpath).resolve()
                if not fpath.exists():
                    errors.append(f"{label}: frame[{fi}] missing on disk: {fpath}")
                elif fpath.stat().st_size < 1024:
                    errors.append(f"{label}: frame[{fi}] suspiciously small ({fpath.stat().st_size} bytes): {fpath}")

        ver = p.get("verification", {})
        if not isinstance(ver, dict) or not ver.get("url_verified"):
            errors.append(f"{label}: verification.url_verified must be true")
        if not isinstance(ver, dict) or not ver.get("frames_extracted_from_video"):
            errors.append(f"{label}: verification.frames_extracted_from_video must be true")

        if live_http and url:
            ok, msg = check_live_url(url)
            if not ok:
                errors.append(f"{label}: live HTTP check failed ({msg}) for {url}")

        blob = json.dumps(p).lower()
        for bad in FORBIDDEN_WORDS:
            if bad.lower() in blob:
                errors.append(f"{label}: forbidden placeholder token '{bad}' found")

    if html_path is not None:
        if not html_path.exists():
            errors.append(f"Missing HTML artifact: {html_path}")
        else:
            html_text = html_path.read_text(encoding="utf-8")
            size = len(html_text.encode("utf-8"))
            if size < 4000:
                errors.append(f"HTML artifact too small ({size} bytes)")
            for p in picks:
                if p.get("url", "") not in html_text:
                    errors.append(f"HTML artifact missing pick URL: {p.get('url')}")
                if p.get("format_name", "") not in html_text:
                    errors.append(f"HTML artifact missing format_name: {p.get('format_name')}")
            stripped_html = re.sub(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]+", "", html_text)
            for bad in FORBIDDEN_WORDS:
                if re.search(rf"\b{re.escape(bad)}\b", stripped_html, flags=re.IGNORECASE):
                    errors.append(f"HTML artifact contains forbidden placeholder token '{bad}'")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data_json", type=Path)
    ap.add_argument("--html", type=Path, default=None)
    ap.add_argument("--live-http", action="store_true")
    args = ap.parse_args()

    errs = verify(args.data_json, args.html, live_http=args.live_http)
    if errs:
        print(f"NOT VERIFIED ({len(errs)} issues):")
        for e in errs:
            print(f"  - {e}")
        return 1

    data = json.loads(args.data_json.read_text(encoding="utf-8"))
    picks = data["picks"]
    yt = sum(1 for p in picks if p["platform"] == "youtube_shorts")
    ig = sum(1 for p in picks if p["platform"] == "instagram_reels")
    print(f"VERIFIED: {len(picks)} distinct creative formats ({yt} YouTube Shorts, {ig} Instagram Reels), {len(picks)*3} real video frames on disk, zero duplicates.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
