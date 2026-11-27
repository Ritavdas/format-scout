# Format Scout

Daily creative short-form format scouting across YouTube Shorts and Instagram Reels.

## Live Grok Bot
- Bot: **Format Scout** (`https://grok.com/bot/96eed523-adda-403c-90d1-df82b5f85a4b`)
- Routine: `Daily formats` — runs daily around 8:00 PM IST (weekends included) and publishes a viewable Grok Bot Page.

## Local Visual Swipe-Board Lever
Use this whenever you want real extracted 3-frame video strips (including signed-in Instagram Reels via Aside) and deterministic verification:

1. Extract 3 real frames from any downloaded clip (`nice -n 10 ffmpeg`):
   ```bash
   python3 extract_frames.py <video.mp4> --slug <id> --out-dir artifacts/frames
   ```
2. Compile the daily JSON into both T3-inline and portable single-file HTML boards:
   ```bash
   python3 build_board.py data/2026-11-27.json --out artifacts/2026-11-27.html
   ```
3. Verify schema, platform balance, zero duplicates, real frame files, and live URLs:
   ```bash
   python3 verify_board.py data/2026-11-27.json --html artifacts/2026-11-27.html --live-http
   ```
