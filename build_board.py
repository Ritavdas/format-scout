#!/usr/bin/env python3
"""Compile a Format Scout daily JSON dataset into two viewable HTML artifacts:
  1. <out>.html          -> T3 inline-renderable HTML (references absolute frame paths; fits html_render rules)
  2. <out>-standalone.html -> Single-file portable HTML with base64-inlined JPEG frames for browser/sharing
"""
import argparse
import base64
import html
import json
from pathlib import Path


def esc(s: str) -> str:
    return html.escape(str(s or ""), quote=True)


def img_src(frame_path: Path, inline_base64: bool) -> str:
    if inline_base64:
        raw = frame_path.read_bytes()
        ext = frame_path.suffix.lstrip(".").lower()
        mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
        b64 = base64.b64encode(raw).decode("ascii")
        return f"data:{mime};base64,{b64}"
    return str(frame_path.resolve())


def build_html(report: dict, base_dir: Path, inline_base64: bool) -> str:
    date_str = esc(report.get("date", ""))
    bot = report.get("grok_bot", {}) or {}
    bot_name = esc(bot.get("name", "Format Scout"))
    bot_url = esc(bot.get("url", ""))
    bot_schedule = esc(bot.get("schedule", "Daily 8:00 PM IST"))
    bot_status = esc(bot.get("status", "Active"))
    picks = report.get("picks", [])

    yt_count = sum(1 for p in picks if p.get("platform") == "youtube_shorts")
    ig_count = sum(1 for p in picks if p.get("platform") == "instagram_reels")

    cards_html = []
    for p in picks:
        pid = esc(p["id"])
        platform = p["platform"]
        plat_label = "YouTube Shorts" if platform == "youtube_shorts" else "Instagram Reels"
        plat_cls = "plat-yt" if platform == "youtube_shorts" else "plat-ig"
        dur = f"{int(round(p['duration_sec']))}s"
        creator = esc(p["creator"])
        url = esc(p["url"])
        fmt_name = esc(p["format_name"])
        fmt_fam = esc(p["format_family"])
        title = esc(p["title"])

        frames_markup = []
        is_landscape = False
        for fr in p["frames"]:
            fpath = Path(fr["path"])
            if not fpath.is_absolute():
                fpath = (base_dir / fpath).resolve()
            # Detect JPEG dimensions from SOF header so landscape frames never get center-cropped
            raw_bytes = fpath.read_bytes()
            w = h = 0
            i = 2
            while i + 9 < len(raw_bytes):
                if raw_bytes[i] != 0xFF:
                    break
                marker = raw_bytes[i + 1]
                if marker in (0xC0, 0xC1, 0xC2):
                    h = int.from_bytes(raw_bytes[i + 5:i + 7], "big")
                    w = int.from_bytes(raw_bytes[i + 7:i + 9], "big")
                    break
                seg_len = int.from_bytes(raw_bytes[i + 2:i + 4], "big")
                i += 2 + seg_len
            if w > h:
                is_landscape = True
            ts = esc(fr.get("ts", ""))
            lbl = esc(fr.get("label", ""))
            src = img_src(fpath, inline_base64=inline_base64)
            frames_markup.append(
                f'''<figure class="frame">
                  <img src="{src}" alt="{fmt_name} frame at {ts}" loading="lazy" />
                  <figcaption><span class="ts">{ts}</span><span>{lbl}</span></figcaption>
                </figure>'''
            )
        strip_cls = "strip landscape" if is_landscape else "strip portrait"

        ver = p.get("verification", {})
        ver_bits = []
        if ver.get("url_verified"):
            ver_bits.append("URL live")
        if ver.get("frames_extracted_from_video"):
            ver_bits.append("3 real frames")
        if ver.get("audio_checked"):
            ver_bits.append("Audio checked")
        else:
            ver_bits.append("Visual + metadata")
        if ver.get("views_label"):
            ver_bits.append(esc(ver["views_label"]))
        ver_str = " · ".join(ver_bits)

        cards_html.append(f'''
        <article class="card" data-platform="{esc(platform)}" data-family="{esc(fmt_fam.lower())}" data-id="{pid}">
          <div class="card-top">
            <div class="badges">
              <span class="pill {plat_cls}">{plat_label}</span>
              <span class="pill fam">{fmt_fam}</span>
              <span class="pill dur">{dur}</span>
            </div>
            <div class="ver-badge" title="Verified against real video">{ver_str}</div>
          </div>

          <div class="card-head">
            <div>
              <h2>{fmt_name}</h2>
              <p class="meta"><strong>{creator}</strong> · {title}</p>
            </div>
            <a class="open-link" href="{url}" target="_blank" rel="noopener noreferrer">Open original ↗</a>
          </div>

          <div class="{strip_cls}">
            {''.join(frames_markup)}
          </div>

          <div class="why-box">
            <span class="kicker">Why it is weird / different</span>
            <p>{esc(p["why_different"])}</p>
          </div>

          <div class="mech-grid">
            <div class="mech">
              <span class="kicker">0–3s open</span>
              <p>{esc(p["mechanic_open"])}</p>
            </div>
            <div class="mech">
              <span class="kicker">Middle engine</span>
              <p>{esc(p["mechanic_engine"])}</p>
            </div>
            <div class="mech">
              <span class="kicker">Payoff / loop</span>
              <p>{esc(p["mechanic_ending"])}</p>
            </div>
          </div>

          <div class="recipe-row">
            <div class="recipe">
              <span class="kicker">60s experiment for Ritav</span>
              <p>{esc(p["experiment_recipe"])}</p>
            </div>
            <div class="vote-bar" role="group" aria-label="Taste rating">
              <button type="button" class="vote-btn" data-vote="try" onclick="setVote('{pid}','try')">Try</button>
              <button type="button" class="vote-btn" data-vote="save" onclick="setVote('{pid}','save')">Save</button>
              <button type="button" class="vote-btn" data-vote="pass" onclick="setVote('{pid}','pass')">Pass</button>
            </div>
          </div>
        </article>
        ''')

    bot_link_html = (
        f'<a class="bot-link" href="{bot_url}" target="_blank" rel="noopener noreferrer">{bot_name} ↗</a>'
        if bot_url
        else f'<span>{bot_name}</span>'
    )

    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Format Scout — {date_str}</title>
<style>
  :root {{
    color-scheme: dark light;
    --fs-card: var(--card, #16181d);
    --fs-fg: var(--foreground, #f3f4f6);
    --fs-muted: var(--muted-foreground, #9ca3af);
    --fs-border: var(--border, rgba(255,255,255,0.12));
    --fs-sec: var(--secondary, rgba(255,255,255,0.06));
    --fs-primary: var(--primary, #60a5fa);
    --fs-success: var(--success, #34d399);
    --fs-warning: var(--warning, #fbbf24);
    --fs-radius: var(--radius, 12px);
    --fs-sans: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
    --fs-mono: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    font-family: var(--fs-sans);
    color: var(--fs-fg);
    line-height: 1.45;
  }}
  .wrap {{
    width: 100%;
    max-width: 100%;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}
  .topbar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 14px 16px;
    background: var(--fs-card);
    border: 1px solid var(--fs-border);
    border-radius: var(--fs-radius);
  }}
  .topbar h1 {{
    margin: 0;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }}
  .sub {{
    margin: 3px 0 0;
    font-size: 12px;
    color: var(--fs-muted);
  }}
  .bot-chip {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 10px;
    border-radius: 999px;
    background: var(--fs-sec);
    border: 1px solid var(--fs-border);
    font-size: 12px;
  }}
  .dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--fs-success);
    flex-shrink: 0;
  }}
  .bot-link {{
    color: var(--fs-primary);
    text-decoration: none;
    font-weight: 600;
  }}
  .bot-link:hover {{ text-decoration: underline; }}

  .controls {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }}
  .tabs {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}
  .tab {{
    appearance: none;
    border: 1px solid var(--fs-border);
    background: var(--fs-card);
    color: var(--fs-fg);
    padding: 6px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }}
  .tab.active {{
    background: var(--fs-primary);
    color: #0b0d12;
    border-color: transparent;
  }}
  .export-btn {{
    appearance: none;
    border: 1px solid var(--fs-border);
    background: var(--fs-sec);
    color: var(--fs-fg);
    padding: 6px 10px;
    border-radius: 8px;
    font-size: 12px;
    font-family: var(--fs-mono);
    cursor: pointer;
  }}

  .cards {{
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}
  .card {{
    background: var(--fs-card);
    border: 1px solid var(--fs-border);
    border-radius: var(--fs-radius);
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .card.hidden {{ display: none; }}
  .card-top {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }}
  .badges {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}
  .pill {{
    font-size: 11px;
    font-weight: 600;
    padding: 3px 8px;
    border-radius: 999px;
    border: 1px solid var(--fs-border);
    background: var(--fs-sec);
  }}
  .plat-yt {{
    border-color: rgba(239, 68, 68, 0.45);
    color: #f87171;
  }}
  .plat-ig {{
    border-color: rgba(236, 72, 153, 0.45);
    color: #f472b6;
  }}
  .dur {{
    font-family: var(--fs-mono);
    color: var(--fs-muted);
  }}
  .ver-badge {{
    font-size: 11px;
    font-family: var(--fs-mono);
    color: var(--fs-success);
  }}
  .card-head {{
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 8px;
  }}
  .card-head h2 {{
    margin: 0;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }}
  .meta {{
    margin: 2px 0 0;
    font-size: 12px;
    color: var(--fs-muted);
  }}
  .open-link {{
    font-size: 12px;
    font-weight: 600;
    color: var(--fs-primary);
    text-decoration: none;
    white-space: nowrap;
    padding: 5px 10px;
    border-radius: 8px;
    border: 1px solid var(--fs-border);
    background: var(--fs-sec);
  }}
  .open-link:hover {{ text-decoration: underline; }}

  .strip {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
  }}
  .frame {{
    margin: 0;
    background: rgba(0,0,0,0.28);
    border: 1px solid var(--fs-border);
    border-radius: 8px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .strip.portrait .frame img {{
    width: 100%;
    aspect-ratio: 9 / 14;
    object-fit: cover;
    display: block;
    background: #0d0f14;
  }}
  .strip.landscape .frame img {{
    width: 100%;
    aspect-ratio: 16 / 9;
    object-fit: cover;
    display: block;
    background: #0d0f14;
  }}
  .frame figcaption {{
    display: flex;
    justify-content: space-between;
    gap: 6px;
    padding: 5px 7px;
    font-size: 10.5px;
    color: var(--fs-muted);
    border-top: 1px solid var(--fs-border);
  }}
  .frame .ts {{
    font-family: var(--fs-mono);
    color: var(--fs-fg);
    font-weight: 600;
    flex-shrink: 0;
  }}

  .kicker {{
    display: block;
    font-size: 10.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--fs-muted);
    margin-bottom: 4px;
  }}
  .why-box {{
    padding: 10px 12px;
    border-radius: 8px;
    background: var(--fs-sec);
    border: 1px solid var(--fs-border);
  }}
  .why-box p, .mech p, .recipe p {{
    margin: 0;
    font-size: 12.5px;
  }}
  .mech-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
  }}
  .mech {{
    padding: 10px;
    border-radius: 8px;
    border: 1px solid var(--fs-border);
  }}
  .recipe-row {{
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 10px;
    padding-top: 8px;
    border-top: 1px solid var(--fs-border);
  }}
  .recipe {{ flex: 1 1 360px; }}
  .vote-bar {{
    display: flex;
    gap: 6px;
    flex-shrink: 0;
  }}
  .vote-btn {{
    appearance: none;
    border: 1px solid var(--fs-border);
    background: var(--fs-sec);
    color: var(--fs-fg);
    padding: 5px 10px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }}
  .vote-btn.selected[data-vote="try"] {{
    background: var(--fs-success);
    color: #0b0d12;
    border-color: transparent;
  }}
  .vote-btn.selected[data-vote="save"] {{
    background: var(--fs-primary);
    color: #0b0d12;
    border-color: transparent;
  }}
  .vote-btn.selected[data-vote="pass"] {{
    background: var(--fs-warning);
    color: #0b0d12;
    border-color: transparent;
  }}
  .toast {{
    font-size: 11.5px;
    font-family: var(--fs-mono);
    color: var(--fs-success);
    min-height: 16px;
  }}
  @media (max-width: 560px) {{
    .mech-grid {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header class="topbar">
    <div>
      <h1>Format Scout · {date_str}</h1>
      <p class="sub">{len(picks)} distinct creative formats verified from real video frames ({yt_count} YouTube Shorts · {ig_count} Instagram Reels)</p>
    </div>
    <div class="bot-chip">
      <span class="dot"></span>
      {bot_link_html}
      <span style="color:var(--fs-muted)">· {bot_schedule} · {bot_status}</span>
    </div>
  </header>

  <div class="controls">
    <div class="tabs" role="tablist">
      <button type="button" class="tab active" data-filter="all" onclick="filterCards('all')">All ({len(picks)})</button>
      <button type="button" class="tab" data-filter="youtube_shorts" onclick="filterCards('youtube_shorts')">YouTube Shorts ({yt_count})</button>
      <button type="button" class="tab" data-filter="instagram_reels" onclick="filterCards('instagram_reels')">Instagram Reels ({ig_count})</button>
      <button type="button" class="tab" data-filter="try" onclick="filterCards('try')">Marked Try</button>
    </div>
    <button type="button" class="export-btn" onclick="copyVotes()">Copy taste votes JSON</button>
  </div>
  <div id="toast" class="toast" aria-live="polite"></div>

  <section class="cards" id="cards">
    {''.join(cards_html)}
  </section>
</div>

<script>
  const STORE_KEY = 'format_scout_votes_{date_str}';
  function loadVotes() {{
    try {{ return JSON.parse(localStorage.getItem(STORE_KEY) || '{{}}'); }} catch {{ return {{}}; }}
  }}
  function saveVotes(v) {{
    try {{ localStorage.setItem(STORE_KEY, JSON.stringify(v)); }} catch {{}}
  }}
  function renderVotes() {{
    const votes = loadVotes();
    document.querySelectorAll('.card').forEach(card => {{
      const id = card.dataset.id;
      const cur = votes[id] || '';
      card.dataset.vote = cur;
      card.querySelectorAll('.vote-btn').forEach(btn => {{
        btn.classList.toggle('selected', btn.dataset.vote === cur);
      }});
    }});
  }}
  function setVote(id, val) {{
    const votes = loadVotes();
    if (votes[id] === val) delete votes[id]; else votes[id] = val;
    saveVotes(votes);
    renderVotes();
  }}
  function filterCards(mode) {{
    document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.filter === mode));
    document.querySelectorAll('.card').forEach(card => {{
      let show = true;
      if (mode === 'youtube_shorts' || mode === 'instagram_reels') show = card.dataset.platform === mode;
      else if (mode === 'try') show = card.dataset.vote === 'try';
      card.classList.toggle('hidden', !show);
    }});
  }}
  function copyVotes() {{
    const payload = JSON.stringify({{ date: '{date_str}', votes: loadVotes() }}, null, 2);
    const toast = document.getElementById('toast');
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(payload).then(() => {{
        toast.textContent = 'Copied taste votes JSON to clipboard.';
        setTimeout(() => toast.textContent = '', 2500);
      }}).catch(() => {{ toast.textContent = payload; }});
    }} else {{
      toast.textContent = payload;
    }}
  }}
  renderVotes();
</script>
</body>
</html>'''


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data_json", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    report = json.loads(args.data_json.read_text(encoding="utf-8"))
    base_dir = args.data_json.resolve().parent.parent
    args.out.parent.mkdir(parents=True, exist_ok=True)

    inline_html = build_html(report, base_dir=base_dir, inline_base64=False)
    args.out.write_text(inline_html, encoding="utf-8")

    standalone_path = args.out.with_name(args.out.stem + "-standalone.html")
    standalone_html = build_html(report, base_dir=base_dir, inline_base64=True)
    standalone_path.write_text(standalone_html, encoding="utf-8")

    print(f"Wrote {args.out} ({len(inline_html)} chars)")
    print(f"Wrote {standalone_path} ({len(standalone_html)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
