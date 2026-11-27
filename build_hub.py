#!/usr/bin/env python3
"""Build the multi-day Daily Video Ideas Hub page from format-scout/data/*.json.

Outputs:
  - /Users/ritavdas/Downloads/grok/format-scout/index.html           (T3 inline-renderable + local browser hub)
  - /Users/ritavdas/Downloads/grok/format-scout/hub-standalone.html  (Single-file portable HTML with base64 frames)
"""
import argparse
import base64
import html
import json
from pathlib import Path


def esc(s: str) -> str:
    return html.escape(str(s or ""), quote=True)


def jpeg_orientation(fpath: Path) -> str:
    raw = fpath.read_bytes()
    w = h = 0
    i = 2
    while i + 9 < len(raw):
        if raw[i] != 0xFF:
            break
        marker = raw[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            h = int.from_bytes(raw[i + 5 : i + 7], "big")
            w = int.from_bytes(raw[i + 7 : i + 9], "big")
            break
        seg_len = int.from_bytes(raw[i + 2 : i + 4], "big")
        i += 2 + seg_len
    if w == 0 or h == 0:
        return "square"
    ratio = w / h
    if ratio > 1.15:
        return "landscape"
    if ratio < 0.85:
        return "portrait"
    return "square"


def infer_effort(pick: dict) -> str:
    if pick.get("effort"):
        return pick["effort"]
    fam = (pick.get("format_family") or "").lower()
    if "photo-roman" in fam or "still" in fam:
        return "Still Panels"
    if "code" in fam or "ui" in fam or "marquee" in fam:
        return "Zero-Camera"
    if "rig" in fam:
        return "Camera Rig"
    return "Physical Craft"


def img_src(fpath: Path, mode: str) -> str:
    if mode == "standalone":
        raw = fpath.read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"
    if mode == "web":
        return f"frames/{fpath.name}"
    return str(fpath.resolve())


def build_hub(days: list[dict], base_dir: Path, mode: str) -> str:
    days_sorted = sorted(days, key=lambda d: d.get("date", ""), reverse=True)
    latest = days_sorted[0]
    latest_date = latest["date"]
    bot = latest.get("grok_bot", {}) or {}
    bot_url = esc(bot.get("url", ""))
    bot_name = esc(bot.get("name", "Format Scout"))
    bot_sched = esc(bot.get("schedule", "Daily 8:00 PM IST"))
    bot_status = esc(bot.get("status", "Live"))

    total_visual = sum(len(d.get("picks", [])) for d in days_sorted)
    total_bot = sum(len(d.get("grok_bot_picks", [])) for d in days_sorted)

    day_pills = []
    for idx, d in enumerate(days_sorted):
        dt = esc(d["date"])
        cnt = len(d.get("picks", [])) + len(d.get("grok_bot_picks", []))
        active = "active" if idx == 0 else ""
        day_pills.append(
            f'<button type="button" class="day-pill {active}" data-day="{dt}" onclick="selectDay(\'{dt}\')">'
            f'<span class="day-date">{dt}</span><span class="day-count">{cnt} ideas</span></button>'
        )

    day_sections = []
    for idx, d in enumerate(days_sorted):
        dt = esc(d["date"])
        hidden_cls = "" if idx == 0 else "hidden"
        picks = d.get("picks", [])
        bot_picks = d.get("grok_bot_picks", [])

        card_blocks = []
        for p in picks:
            pid = esc(p["id"])
            plat = p["platform"]
            plat_label = "Instagram Reels" if plat == "instagram_reels" else "YouTube Shorts"
            plat_cls = "plat-ig" if plat == "instagram_reels" else "plat-yt"
            effort = infer_effort(p)
            featured = bool(p.get("featured"))
            source_tag = p.get("source_tag") or ("Muse Deep-Dive" if p.get("muse_url") else "Visual Scout")
            dur = f"{int(round(p['duration_sec']))}s"
            creator = esc(p["creator"])
            url = esc(p["url"])
            fmt_name = esc(p["format_name"])
            fmt_fam = esc(p["format_family"])
            title = esc(p["title"])
            muse_url = esc(p.get("muse_url", ""))

            orientations = []
            frames_html = []
            for fr in p["frames"]:
                fpath = Path(fr["path"])
                if not fpath.is_absolute():
                    fpath = (base_dir / fpath).resolve()
                orientations.append(jpeg_orientation(fpath))
                src = img_src(fpath, mode=mode)
                ts = esc(fr.get("ts", ""))
                lbl = esc(fr.get("label", ""))
                frames_html.append(
                    f'''<figure class="frame" onclick="openLightbox(this)">
                      <img src="{src}" alt="{fmt_name} — {lbl} ({ts})" />
                      <figcaption><span class="ts">{ts}</span><span>{lbl}</span></figcaption>
                    </figure>'''
                )
            strip_orient = orientations[0] if orientations else "portrait"

            ver = p.get("verification", {})
            ver_parts = []
            if ver.get("url_verified"):
                ver_parts.append("URL live")
            if ver.get("frames_extracted_from_video"):
                ver_parts.append("3 real frames")
            if ver.get("views_label"):
                ver_parts.append(esc(ver["views_label"]))

            extra_links = []
            if muse_url:
                extra_links.append(f'<a class="link-pill muse" href="{muse_url}" target="_blank" rel="noopener noreferrer">Muse notes ↗</a>')
            extra_links.append(f'<a class="link-pill" href="{url}" target="_blank" rel="noopener noreferrer">Watch original ↗</a>')

            search_blob = esc(
                f"{p['format_name']} {p['format_family']} {p['creator']} {p['title']} {p['why_different']} {p['experiment_recipe']} {effort} {source_tag}".lower()
            )
            feat_cls = "featured" if featured else ""
            feat_badge = '<span class="pill feat-pill">Featured · Muse</span>' if featured else ""

            card_blocks.append(f'''
            <article class="card {feat_cls}" data-day="{dt}" data-id="{pid}" data-platform="{esc(plat)}" data-effort="{esc(effort)}" data-search="{search_blob}" data-kind="visual">
              <div class="card-top">
                <div class="badges">
                  {feat_badge}
                  <span class="pill {plat_cls}">{plat_label}</span>
                  <span class="pill">{esc(effort)}</span>
                  <span class="pill mono">{dur}</span>
                </div>
                <span class="ver-line">{' · '.join(ver_parts)}</span>
              </div>

              <div class="card-head">
                <div class="head-copy">
                  <h3>{fmt_name}</h3>
                  <p class="meta"><strong>{creator}</strong> · {title}</p>
                </div>
                <div class="head-links">{''.join(extra_links)}</div>
              </div>

              <div class="strip {strip_orient}">
                {''.join(frames_html)}
              </div>

              <div class="why-band">
                <span class="kicker">Why it feels different</span>
                <p>{esc(p['why_different'])}</p>
              </div>

              <div class="beats">
                <div class="beat"><span class="kicker">0–3s Open</span><p>{esc(p['mechanic_open'])}</p></div>
                <div class="beat"><span class="kicker">Middle Engine</span><p>{esc(p['mechanic_engine'])}</p></div>
                <div class="beat"><span class="kicker">Payoff / Loop</span><p>{esc(p['mechanic_ending'])}</p></div>
              </div>

              <div class="idea-footer">
                <div class="recipe-col">
                  <span class="kicker">Your 60s experiment</span>
                  <p>{esc(p['experiment_recipe'])}</p>
                  <input type="text" class="note-input" placeholder="Jot your twist (e.g. AIW EP17 5-4 vote, TV Head story...)" data-note-for="{pid}" oninput="saveNote('{pid}', this.value)" />
                </div>
                <div class="actions">
                  <button type="button" class="act-btn" data-act="queue" onclick="setStatus('{pid}','queue')">Queue</button>
                  <button type="button" class="act-btn" data-act="save" onclick="setStatus('{pid}','save')">Save</button>
                  <button type="button" class="act-btn" data-act="pass" onclick="setStatus('{pid}','pass')">Pass</button>
                </div>
              </div>
            </article>
            ''')

        bot_blocks = []
        for bp in bot_picks:
            bpid = esc(bp["id"])
            bplat = bp["platform"]
            bplat_lbl = "IG Reels" if bplat == "instagram_reels" else "YT Shorts"
            bplat_cls = "plat-ig" if bplat == "instagram_reels" else "plat-yt"
            search_blob = esc(
                f"{bp['format_name']} {bp['creator']} {bp['lane']} {bp['summary']} grok bot".lower()
            )
            bot_blocks.append(f'''
            <article class="bot-card" data-day="{dt}" data-id="{bpid}" data-platform="{esc(bplat)}" data-search="{search_blob}" data-kind="bot">
              <div class="bot-card-top">
                <span class="pill {bplat_cls}">{bplat_lbl}</span>
                <span class="pill">{esc(bp.get('lane','Experiment'))}</span>
                <span class="pill mono">{int(bp.get('duration_sec',0))}s</span>
              </div>
              <h4>{esc(bp['format_name'])}</h4>
              <p class="bot-creator">{esc(bp['creator'])}</p>
              <p class="bot-sum">{esc(bp['summary'])}</p>
              <div class="bot-foot">
                <a class="link-mini" href="{bot_url}" target="_blank" rel="noopener noreferrer">Open frames in Grok Page ↗</a>
                <div class="mini-acts">
                  <button type="button" class="act-btn sm" data-act="queue" onclick="setStatus('{bpid}','queue')">Queue</button>
                  <button type="button" class="act-btn sm" data-act="pass" onclick="setStatus('{bpid}','pass')">Pass</button>
                </div>
              </div>
            </article>
            ''')

        bot_section_html = ""
        if bot_blocks:
            bot_section_html = f'''
            <section class="bot-drop" data-bot-section="{dt}">
              <div class="section-head">
                <div>
                  <h2>Format Scout Bot Drop · {esc(bot.get('day_page_title', dt))}</h2>
                  <p class="sub">6 cloud-verified picks from your daily 8 pm IST Grok Bot (click any card to view its frames in Grok)</p>
                </div>
                <a class="link-pill" href="{bot_url}" target="_blank" rel="noopener noreferrer">Open Grok Bot Page ↗</a>
              </div>
              <div class="bot-grid">
                {''.join(bot_blocks)}
              </div>
            </section>
            '''

        day_sections.append(f'''
        <div class="day-pane {hidden_cls}" data-day-pane="{dt}">
          <div class="visual-stack">
            {''.join(card_blocks)}
          </div>
          {bot_section_html}
        </div>
        ''')

    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Daily Video Ideas · Format Studio</title>
<style>
  :root {{
    color-scheme: dark light;
    --s-card: var(--card, #15171c);
    --s-elev: var(--secondary, rgba(255,255,255,0.055));
    --s-fg: var(--foreground, #f3f4f6);
    --s-muted: var(--muted-foreground, #9ca3af);
    --s-border: var(--border, rgba(255,255,255,0.12));
    --s-primary: var(--primary, #60a5fa);
    --s-success: var(--success, #34d399);
    --s-warn: var(--warning, #fbbf24);
    --s-accent: var(--accent, #a78bfa);
    --s-radius: var(--radius, 12px);
    --s-sans: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
    --s-mono: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    font-family: var(--s-sans);
    color: var(--s-fg);
    line-height: 1.45;
    {'background: #0c0e13; min-height: 100%;' if mode == 'web' else ''}
  }}
  .hub {{
    width: 100%;
    max-width: {'920px; margin: 0 auto; padding: 24px 16px 64px;' if mode == 'web' else '100%;'}
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}
  .hero {{
    background: var(--s-card);
    border: 1px solid var(--s-border);
    border-radius: var(--s-radius);
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .hero-row {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }}
  .hero h1 {{
    margin: 0;
    font-size: 18px;
    font-weight: 750;
    letter-spacing: -0.02em;
  }}
  .sub {{
    margin: 3px 0 0;
    font-size: 12px;
    color: var(--s-muted);
  }}
  .live-chip {{
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 6px 11px;
    border-radius: 999px;
    background: var(--s-elev);
    border: 1px solid var(--s-border);
    font-size: 11.5px;
    text-decoration: none;
    color: var(--s-fg);
  }}
  .live-chip strong {{ color: var(--s-primary); }}
  .dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--s-success);
    flex-shrink: 0;
  }}

  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 8px;
  }}
  .kpi {{
    padding: 10px 12px;
    border-radius: 9px;
    background: var(--s-elev);
    border: 1px solid var(--s-border);
  }}
  .kpi-val {{
    font-size: 18px;
    font-weight: 750;
    font-family: var(--s-mono);
    line-height: 1.1;
  }}
  .kpi-lbl {{
    font-size: 11px;
    color: var(--s-muted);
    margin-top: 3px;
  }}

  .day-strip {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-top: 10px;
    border-top: 1px solid var(--s-border);
  }}
  .day-pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .day-pill {{
    appearance: none;
    border: 1px solid var(--s-border);
    background: var(--s-elev);
    color: var(--s-fg);
    padding: 5px 10px;
    border-radius: 8px;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-size: 12px;
    cursor: pointer;
  }}
  .day-pill.active {{
    border-color: var(--s-primary);
    background: rgba(96, 165, 250, 0.14);
  }}
  .day-date {{ font-family: var(--s-mono); font-weight: 650; }}
  .day-count {{ font-size: 11px; color: var(--s-muted); }}
  .next-drop {{
    font-size: 11px;
    font-family: var(--s-mono);
    color: var(--s-muted);
  }}

  .toolbar {{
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
    border: 1px solid var(--s-border);
    background: var(--s-card);
    color: var(--s-fg);
    padding: 6px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }}
  .tab.active {{
    background: var(--s-primary);
    color: #0b0d12;
    border-color: transparent;
  }}
  .tool-right {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .search {{
    background: var(--s-card);
    border: 1px solid var(--s-border);
    color: var(--s-fg);
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    width: 175px;
    font-family: var(--s-sans);
  }}
  .export-btn {{
    appearance: none;
    border: 1px solid var(--s-border);
    background: var(--s-elev);
    color: var(--s-fg);
    padding: 6px 10px;
    border-radius: 8px;
    font-size: 11.5px;
    font-family: var(--s-mono);
    cursor: pointer;
  }}
  .toast {{
    font-size: 11.5px;
    font-family: var(--s-mono);
    color: var(--s-success);
    min-height: 15px;
  }}

  .visual-stack {{
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}
  .card {{
    background: var(--s-card);
    border: 1px solid var(--s-border);
    border-radius: var(--s-radius);
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 11px;
  }}
  .card.featured {{
    border-color: rgba(251, 191, 36, 0.55);
  }}
  .hidden {{ display: none !important; }}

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
    padding: 2.5px 8px;
    border-radius: 999px;
    border: 1px solid var(--s-border);
    background: var(--s-elev);
  }}
  .pill.mono {{ font-family: var(--s-mono); color: var(--s-muted); }}
  .feat-pill {{
    background: rgba(251, 191, 36, 0.16);
    border-color: rgba(251, 191, 36, 0.5);
    color: var(--s-warn);
  }}
  .plat-ig {{ border-color: rgba(244, 114, 182, 0.45); color: #f472b6; }}
  .plat-yt {{ border-color: rgba(248, 113, 113, 0.45); color: #f87171; }}
  .ver-line {{
    font-size: 11px;
    font-family: var(--s-mono);
    color: var(--s-success);
  }}

  .card-head {{
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 8px;
  }}
  .card-head h3 {{
    margin: 0;
    font-size: 16px;
    font-weight: 720;
    letter-spacing: -0.01em;
  }}
  .meta {{
    margin: 2px 0 0;
    font-size: 12px;
    color: var(--s-muted);
  }}
  .head-links {{
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }}
  .link-pill {{
    font-size: 11.5px;
    font-weight: 600;
    color: var(--s-primary);
    text-decoration: none;
    padding: 5px 9px;
    border-radius: 8px;
    border: 1px solid var(--s-border);
    background: var(--s-elev);
    white-space: nowrap;
  }}
  .link-pill.muse {{
    color: var(--s-warn);
    border-color: rgba(251, 191, 36, 0.4);
  }}
  .link-pill:hover {{ text-decoration: underline; }}

  .strip {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
  }}
  .frame {{
    margin: 0;
    border-radius: 8px;
    overflow: hidden;
    border: 1px solid var(--s-border);
    background: #0c0e13;
    cursor: zoom-in;
    display: flex;
    flex-direction: column;
  }}
  .strip.portrait .frame img {{ width: 100%; aspect-ratio: 9 / 14; object-fit: cover; display: block; }}
  .strip.landscape .frame img {{ width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; }}
  .strip.square .frame img {{ width: 100%; aspect-ratio: 1 / 1; object-fit: cover; display: block; }}
  .frame figcaption {{
    display: flex;
    justify-content: space-between;
    gap: 6px;
    padding: 5px 7px;
    font-size: 10.5px;
    color: var(--s-muted);
    border-top: 1px solid var(--s-border);
  }}
  .frame .ts {{ font-family: var(--s-mono); color: var(--s-fg); font-weight: 650; }}

  .kicker {{
    display: block;
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--s-muted);
    margin-bottom: 3px;
  }}
  .why-band {{
    padding: 10px 12px;
    border-radius: 8px;
    background: var(--s-elev);
    border: 1px solid var(--s-border);
  }}
  .why-band p, .beat p, .recipe-col p {{ margin: 0; font-size: 12.5px; }}
  .beats {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
  }}
  .beat {{
    padding: 9px 10px;
    border-radius: 8px;
    border: 1px solid var(--s-border);
  }}

  .idea-footer {{
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 10px;
    padding-top: 9px;
    border-top: 1px solid var(--s-border);
  }}
  .recipe-col {{
    flex: 1 1 360px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .note-input {{
    width: 100%;
    padding: 6px 9px;
    border-radius: 7px;
    border: 1px solid var(--s-border);
    background: var(--s-elev);
    color: var(--s-fg);
    font-size: 12px;
    font-family: var(--s-sans);
  }}
  .actions {{
    display: flex;
    gap: 6px;
    flex-shrink: 0;
  }}
  .act-btn {{
    appearance: none;
    border: 1px solid var(--s-border);
    background: var(--s-elev);
    color: var(--s-fg);
    padding: 6px 11px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }}
  .act-btn.sm {{ padding: 4px 8px; font-size: 11px; }}
  .act-btn.selected[data-act="queue"] {{ background: var(--s-success); color: #0b0d12; border-color: transparent; }}
  .act-btn.selected[data-act="save"] {{ background: var(--s-primary); color: #0b0d12; border-color: transparent; }}
  .act-btn.selected[data-act="pass"] {{ background: var(--s-warn); color: #0b0d12; border-color: transparent; }}

  .bot-drop {{
    margin-top: 16px;
    padding: 16px;
    background: var(--s-card);
    border: 1px solid var(--s-border);
    border-radius: var(--s-radius);
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .section-head {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }}
  .section-head h2 {{
    margin: 0;
    font-size: 15px;
    font-weight: 700;
  }}
  .bot-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }}
  .bot-card {{
    padding: 12px;
    border-radius: 9px;
    background: var(--s-elev);
    border: 1px solid var(--s-border);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .bot-card-top {{ display: flex; flex-wrap: wrap; gap: 5px; }}
  .bot-card h4 {{ margin: 2px 0 0; font-size: 14px; font-weight: 700; }}
  .bot-creator {{ margin: 0; font-size: 11.5px; color: var(--s-muted); font-family: var(--s-mono); }}
  .bot-sum {{ margin: 0; font-size: 12px; flex: 1; }}
  .bot-foot {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-top: 4px;
    padding-top: 6px;
    border-top: 1px solid var(--s-border);
  }}
  .link-mini {{ font-size: 11px; color: var(--s-primary); text-decoration: none; font-weight: 600; }}
  .link-mini:hover {{ text-decoration: underline; }}
  .mini-acts {{ display: flex; gap: 4px; }}

  .empty-state {{
    padding: 28px 16px;
    text-align: center;
    background: var(--s-card);
    border: 1px dashed var(--s-border);
    border-radius: var(--s-radius);
    color: var(--s-muted);
    font-size: 13px;
  }}

  .lightbox {{
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.86);
    display: none;
    align-items: center;
    justify-content: center;
    padding: 20px;
    z-index: 9999;
    cursor: zoom-out;
  }}
  .lightbox.open {{ display: flex; }}
  .lightbox-inner {{
    max-width: 92%;
    max-height: 90%;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
  }}
  .lightbox img {{
    max-width: 100%;
    max-height: 560px;
    border-radius: 10px;
    border: 1px solid rgba(255,255,255,0.2);
  }}
  .lightbox-cap {{
    font-size: 12px;
    color: #e5e7eb;
    font-family: var(--s-mono);
  }}

  @media (max-width: 560px) {{
    .kpi-row {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .beats {{ grid-template-columns: 1fr; }}
    .bot-grid {{ grid-template-columns: 1fr; }}
    .search {{ width: 100%; }}
  }}
</style>
</head>
<body>
<div class="hub">
  <header class="hero">
    <div class="hero-row">
      <div>
        <h1>Daily Video Ideas Studio</h1>
        <p class="sub">Real frame-verified creative formats from Instagram Reels, YouTube Shorts, Muse deep-dives, and Format Scout Bot</p>
      </div>
      <a class="live-chip" href="{bot_url}" target="_blank" rel="noopener noreferrer">
        <span class="dot"></span>
        <strong>{bot_name} ↗</strong>
        <span>· {bot_sched}</span>
      </a>
    </div>

    <div class="kpi-row">
      <div class="kpi">
        <div class="kpi-val">{total_visual}</div>
        <div class="kpi-lbl">Visual strips ({total_visual * 3} frames)</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">{total_bot}</div>
        <div class="kpi-lbl">Grok Bot cloud picks</div>
      </div>
      <div class="kpi">
        <div class="kpi-val" id="kpi-queued">0</div>
        <div class="kpi-lbl">Queued to shoot</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">{len(days_sorted)}</div>
        <div class="kpi-lbl">Daily drops archived</div>
      </div>
    </div>

    <div class="day-strip">
      <div class="day-pills">
        {''.join(day_pills)}
      </div>
      <span class="next-drop">Next auto drop: tomorrow 8:00 PM IST · {bot_status}</span>
    </div>
  </header>

  <div class="toolbar">
    <div class="tabs" role="tablist">
      <button type="button" class="tab active" data-filter="all" onclick="setFilter('all')">All ({total_visual + total_bot})</button>
      <button type="button" class="tab" data-filter="instagram_reels" onclick="setFilter('instagram_reels')">IG Reels</button>
      <button type="button" class="tab" data-filter="youtube_shorts" onclick="setFilter('youtube_shorts')">YT Shorts</button>
      <button type="button" class="tab" data-filter="bot" onclick="setFilter('bot')">Bot Drop ({total_bot})</button>
      <button type="button" class="tab" data-filter="queue" onclick="setFilter('queue')">Shoot Queue (<span id="tab-q">0</span>)</button>
    </div>
    <div class="tool-right">
      <input type="search" class="search" id="search" placeholder="Filter formats, tools..." oninput="applyFilters()" />
      <button type="button" class="export-btn" onclick="copyShootList()">Copy Shoot Queue</button>
    </div>
  </div>
  <div id="toast" class="toast" aria-live="polite"></div>

  {''.join(day_sections)}
  <div id="empty" class="empty-state hidden">No video ideas match this filter yet. Click "Queue" on any card to build your shoot list.</div>
</div>

<div class="lightbox" id="lightbox" onclick="closeLightbox()">
  <div class="lightbox-inner">
    <img id="lb-img" src="" alt="" />
    <div class="lightbox-cap" id="lb-cap"></div>
  </div>
</div>

<script>
  const STATE_KEY = 'format_studio_state_v1';
  let activeDay = '{esc(latest_date)}';
  let activeFilter = 'all';

  function loadState() {{
    try {{ return JSON.parse(localStorage.getItem(STATE_KEY) || '{{"status":{{}},"notes":{{}}}}'); }}
    catch {{ return {{ status: {{}}, notes: {{}} }}; }}
  }}
  function saveState(st) {{
    try {{ localStorage.setItem(STATE_KEY, JSON.stringify(st)); }} catch {{}}
  }}

  function syncUI() {{
    const st = loadState();
    let qCount = 0;
    document.querySelectorAll('[data-id]').forEach(el => {{
      const id = el.dataset.id;
      const cur = st.status[id] || '';
      if (cur === 'queue') qCount++;
      el.dataset.status = cur;
      el.querySelectorAll('.act-btn').forEach(b => b.classList.toggle('selected', b.dataset.act === cur));
    }});
    document.querySelectorAll('.note-input').forEach(inp => {{
      const id = inp.dataset.noteFor;
      if (document.activeElement !== inp) inp.value = st.notes[id] || '';
    }});
    document.getElementById('kpi-queued').textContent = qCount;
    document.getElementById('tab-q').textContent = qCount;
    applyFilters();
  }}

  function setStatus(id, val) {{
    const st = loadState();
    if (st.status[id] === val) delete st.status[id];
    else st.status[id] = val;
    saveState(st);
    syncUI();
  }}

  function saveNote(id, val) {{
    const st = loadState();
    if (!val.trim()) delete st.notes[id];
    else st.notes[id] = val;
    saveState(st);
  }}

  function selectDay(day) {{
    activeDay = day;
    document.querySelectorAll('.day-pill').forEach(p => p.classList.toggle('active', p.dataset.day === day));
    document.querySelectorAll('.day-pane').forEach(p => p.classList.toggle('hidden', p.dataset.dayPane !== day));
    applyFilters();
  }}

  function setFilter(f) {{
    activeFilter = f;
    document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.filter === f));
    applyFilters();
  }}

  function applyFilters() {{
    const q = (document.getElementById('search').value || '').trim().toLowerCase();
    const pane = document.querySelector(`.day-pane[data-day-pane="${{activeDay}}"]`);
    if (!pane) return;

    let visibleCount = 0;
    let visibleBot = 0;

    pane.querySelectorAll('[data-id]').forEach(el => {{
      const kind = el.dataset.kind;
      const plat = el.dataset.platform;
      const st = el.dataset.status || '';
      const blob = el.dataset.search || '';
      let ok = true;
      if (activeFilter === 'instagram_reels' || activeFilter === 'youtube_shorts') ok = plat === activeFilter;
      else if (activeFilter === 'bot') ok = kind === 'bot';
      else if (activeFilter === 'queue') ok = st === 'queue';
      if (ok && q) ok = blob.includes(q);
      el.classList.toggle('hidden', !ok);
      if (ok) {{
        visibleCount++;
        if (kind === 'bot') visibleBot++;
      }}
    }});

    const botSec = pane.querySelector('[data-bot-section]');
    if (botSec) botSec.classList.toggle('hidden', visibleBot === 0);
    document.getElementById('empty').classList.toggle('hidden', visibleCount > 0);
  }}

  function copyShootList() {{
    const st = loadState();
    const lines = ['# Video Shoot Queue (' + activeDay + ')'];
    document.querySelectorAll('[data-id]').forEach(el => {{
      const id = el.dataset.id;
      if (st.status[id] === 'queue') {{
        const titleEl = el.querySelector('h3, h4');
        const name = titleEl ? titleEl.textContent.trim() : id;
        const note = st.notes[id] ? ' — Twist: ' + st.notes[id] : '';
        lines.push('- ' + name + note);
      }}
    }});
    const text = lines.length > 1 ? lines.join('\\n') : 'No formats queued yet. Click Queue on any card first.';
    const toast = document.getElementById('toast');
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(text).then(() => {{
        toast.textContent = lines.length > 1 ? 'Copied shoot queue (' + (lines.length - 1) + ' ideas) to clipboard.' : text;
        setTimeout(() => toast.textContent = '', 3000);
      }}).catch(() => {{ toast.textContent = text; }});
    }} else {{
      toast.textContent = text;
    }}
  }}

  function openLightbox(fig) {{
    const img = fig.querySelector('img');
    const cap = fig.querySelector('figcaption');
    document.getElementById('lb-img').src = img.src;
    document.getElementById('lb-cap').textContent = img.alt + (cap ? ' · ' + cap.innerText : '');
    document.getElementById('lightbox').classList.add('open');
  }}
  function closeLightbox() {{
    document.getElementById('lightbox').classList.remove('open');
  }}
  document.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeLightbox(); }});

  syncUI();
</script>
</body>
</html>'''


def main() -> int:
    import shutil
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, default=here / "data")
    ap.add_argument("--out", type=Path, default=here / "index.html")
    ap.add_argument("--web-dir", type=Path, default=here / "docs")
    args = ap.parse_args()

    import re
    files = sorted(f for f in args.data_dir.glob("*.json") if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", f.name))
    if not files:
        raise SystemExit(f"No daily JSON files found in {args.data_dir}")
    days = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    base_dir = args.data_dir.resolve().parent

    inline_html = build_hub(days, base_dir=base_dir, mode="inline")
    args.out.write_text(inline_html, encoding="utf-8")

    standalone_path = args.out.with_name("hub-standalone.html")
    standalone_html = build_hub(days, base_dir=base_dir, mode="standalone")
    standalone_path.write_text(standalone_html, encoding="utf-8")

    args.web_dir.mkdir(parents=True, exist_ok=True)
    web_frames = args.web_dir / "frames"
    web_frames.mkdir(parents=True, exist_ok=True)
    for d in days:
        for p in d.get("picks", []):
            for fr in p.get("frames", []):
                src_p = Path(fr["path"])
                if not src_p.is_absolute():
                    src_p = (base_dir / src_p).resolve()
                shutil.copy2(src_p, web_frames / src_p.name)
    web_html = build_hub(days, base_dir=base_dir, mode="web")
    (args.web_dir / "index.html").write_text(web_html, encoding="utf-8")
    (args.web_dir / ".nojekyll").write_text("", encoding="utf-8")

    print(f"Wrote {args.out} ({len(inline_html)} chars, {len(days)} day(s))")
    print(f"Wrote {standalone_path} ({len(standalone_html)} chars)")
    print(f"Wrote {args.web_dir / 'index.html'} ({len(web_html)} chars) + {len(list(web_frames.glob('*.jpg')))} web frames")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
