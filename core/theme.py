"""Look & feel: CSS injected once, plus small HTML components and formatters."""
from __future__ import annotations

import html
from datetime import date

import streamlit as st

PRIMARY = "#7fb8b3"   # pastel teal (from projeto-sala-de-som)
ACCENT = "#f6a55c"    # warm orange used for chart highlights
VIOLET = "#b39ddb"
TEAL_SOFT = "#cfe6e3"
VIOLET_SOFT = "#e5dbf3"
YELLOW = "#f6d78a"
YELLOW_SOFT = "#fbecc4"
BG = "#faf7f0"
CARD = "#FFFFFF"
TEXT = "#2d2a26"
MUTED = "#857d72"

PRIORITY_STYLE = {
    "Must have": ("#FBE7E1", "#A8452B"),
    "Want": ("#cfe6e3", "#2f5f5b"),
    "Nice to have": ("#e5dbf3", "#5b4a86"),
}
STATUS_STYLE = {
    "Wishlist": ("#F1EFEA", "#6B6459"),
    "Planned": ("#E6EEF8", "#3D5F8C"),
    "Saving": ("#fbecc4", "#7d5c0c"),
    "Bought": ("#E2F2E4", "#2E7A3B"),
    "Dropped": ("#EFEFEF", "#8A8A8A"),
}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
.stApp, .stMarkdown, .stApp button, .stApp input, .stApp textarea {{ font-family: 'Inter', system-ui, sans-serif; }}
h1, h2, h3, h4 {{ font-family: 'Inter', system-ui, sans-serif !important; font-weight: 700 !important; letter-spacing: -0.02em; color: {TEXT}; }}
.stApp {{ background-color: {BG}; }}
.block-container {{ padding-top: 2.2rem; padding-bottom: 4rem; max-width: 1320px; }}
section[data-testid="stSidebar"] {{ background: #f2ecdd; border-right: 1px solid #e6dcc7; }}
section[data-testid="stSidebar"] .block-container {{ padding-top: 1.5rem; }}

/* tabs */
[role="tablist"] {{ gap: 4px; background: {YELLOW_SOFT}; padding: 6px; border-radius: 14px; border: none !important; width: fit-content; }}
[role="tablist"] [role="tab"] {{ background: transparent; border-radius: 10px; padding: 8px 18px; color: {TEXT} !important; }}
[role="tablist"] [role="tab"][aria-selected="true"] {{ background: #fff !important; box-shadow: 0 1px 3px rgba(45,42,38,.10); }}
[role="tablist"] [role="tab"] p {{ font-weight: 500; color: {TEXT} !important; }}
[role="tablist"] .react-aria-SelectionIndicator, .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none !important; }}

/* buttons */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button, .stLinkButton > a, [data-testid="stPopover"] button {{
  border-radius: 10px; font-weight: 500; }}
.stButton > button[kind="secondary"], .stDownloadButton > button, .stLinkButton > a, [data-testid="stPopover"] > div > button {{
  background: {VIOLET_SOFT}; color: {TEXT}; border: 1px solid {VIOLET}; }}
.stButton > button[kind="secondary"]:hover, .stDownloadButton > button:hover, .stLinkButton > a:hover {{ background: {VIOLET}; color: {TEXT}; border-color: {VIOLET}; }}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{ background: {PRIMARY}; border: 1px solid {PRIMARY}; color: {TEXT}; font-weight: 600; }}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{ background: #6aa8a2; border-color: #6aa8a2; color: {TEXT}; }}
div[data-testid="stAlert"] {{ border-radius: 12px; }}

/* product card */
.wl-card {{ background: {CARD}; border-radius: 18px; box-shadow: 0 1px 2px rgba(45,42,38,.04), 0 6px 22px rgba(45,42,38,.06); border:1px solid #efe8da;
           overflow: hidden; transition: transform .18s ease, box-shadow .18s ease; margin-bottom: .35rem; }}
.wl-card:hover {{ transform: translateY(-3px); box-shadow: 0 2px 4px rgba(36,39,43,.05), 0 14px 32px rgba(36,39,43,.10); }}
.wl-img {{ position: relative; aspect-ratio: 4 / 3; background: linear-gradient(135deg,{TEAL_SOFT},{VIOLET_SOFT}); }}
.wl-img .ph {{ position:absolute; inset:0; display:flex; align-items:center; justify-content:center; font-size: 2.6rem; opacity:.55; }}
.wl-img .pic {{ position:absolute; inset:10px; background-size: contain; background-repeat: no-repeat; background-position: center; border-radius: 10px; }}
.wl-rank {{ position:absolute; top:12px; left:12px; z-index:2; background:{YELLOW}; color:{TEXT}; font-weight:700; font-size:.85rem;
           border-radius: 999px; min-width: 30px; height: 30px; display:flex; align-items:center; justify-content:center; padding: 0 8px;
           box-shadow: 0 2px 6px rgba(0,0,0,.15); }}
.wl-cheap {{ position:absolute; top:12px; right:12px; z-index:2; background:#fff; color:#2f5f5b; font-size:.72rem; font-weight:600;
            border-radius:999px; padding: 4px 10px; box-shadow: 0 1px 4px rgba(0,0,0,.12); }}
.wl-body {{ padding: 16px 18px 18px; }}
.wl-brand {{ color:{MUTED}; font-size:.75rem; text-transform: uppercase; letter-spacing:.08em; font-weight:600; min-height: 1em; }}
.wl-name {{ font-weight: 600; font-size: 1.02rem; color:{TEXT}; line-height:1.3; margin: 2px 0 8px;
           display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient: vertical; overflow:hidden; min-height: 2.6em; }}
.wl-price {{ font-size: 1.4rem; font-weight: 700; color:{TEXT}; }}
.wl-note {{ color:{MUTED}; font-size:.78rem; margin-left:.4rem; }}
.wl-chips {{ margin: 10px 0 8px; display:flex; flex-wrap:wrap; gap:6px; }}
.wl-chip {{ font-size:.72rem; font-weight:600; padding: 3px 10px; border-radius: 999px; }}
.wl-specs {{ border-top: 1px solid #F0ECE5; margin-top: 8px; padding-top: 10px; font-size: .82rem; }}
.wl-spec {{ display:flex; justify-content:space-between; gap: 10px; padding: 2px 0; }}
.wl-spec span:first-child {{ color:{MUTED}; }}
.wl-spec span:last-child {{ color:{TEXT}; text-align:right; font-weight:500; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; max-width: 60%; }}
.wl-progress {{ height: 6px; background:#F0ECE5; border-radius:999px; overflow:hidden; margin-top: 10px; }}
.wl-progress div {{ height:100%; background:linear-gradient(90deg,{PRIMARY},{VIOLET}); border-radius:999px; }}

/* section header */
.wl-section {{ display:flex; align-items: baseline; gap: .8rem; margin: 1.6rem 0 .9rem; }}
.wl-section h3 {{ margin:0 !important; padding:0 !important; font-size: 1.5rem; }}
.wl-section .meta {{ color:{MUTED}; font-size: .9rem; }}

/* stat tiles */
.wl-stat {{ background:{TEAL_SOFT}; border:1px solid rgba(127,184,179,.5); border-radius:14px; padding: 14px 18px; }}
.wl-stat.violet {{ background:{VIOLET_SOFT}; border-color: rgba(179,157,219,.5); }}
div[data-testid="stColumn"]:nth-child(4n+2) .wl-stat {{ background:{VIOLET_SOFT}; border-color: rgba(179,157,219,.5); }}
div[data-testid="stColumn"]:nth-child(4n+3) .wl-stat {{ background:{YELLOW_SOFT}; border-color: rgba(246,215,138,.6); }}
.wl-stat.yellow {{ background:{YELLOW_SOFT}; border-color: rgba(246,215,138,.6); }}
.wl-stat .lbl {{ color:{TEXT}; opacity:.75; font-size:.78rem; }}
.wl-stat .val {{ font-size:1.35rem; font-weight:700; color:{TEXT}; margin-top: 4px; line-height:1.15; white-space:nowrap; }}
.wl-stat .sub {{ color:{TEXT}; opacity:.6; font-size:.72rem; margin-top:2px; }}
.wl-good {{ color:#2e7a3b !important; }} .wl-bad {{ color:#b0442a !important; }}

/* login */
.wl-login {{ text-align:center; margin-top: 8vh; }}
.wl-login .logo {{ font-size: 3.2rem; }}
.wl-login h1 {{ font-size: 2.6rem; margin: .3rem 0 .2rem; }}
.wl-login p {{ color:{MUTED}; }}
.wl-empty {{ background:{CARD}; border: 1.5px dashed #DDD5C8; border-radius: 18px; padding: 2.4rem; text-align:center; color:{MUTED}; }}
.wl-empty .big {{ font-size: 2.4rem; }}
.wl-banner {{ background:{YELLOW_SOFT}; color:#7A5410; border-radius:12px; padding:.6rem 1rem; font-size:.85rem; margin-bottom: 1rem; }}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


def eur(v: float | None, decimals: int | None = None) -> str:
    """Portuguese format: 1 234,56 €"""
    if v is None:
        return "—"
    v = float(v)
    d = decimals if decimals is not None else (0 if abs(v - round(v)) < 0.005 else 2)
    s = f"{v:,.{d}f}".replace(",", " ").replace(".", ",")
    return f"{s} €"


def fmt_date(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"


MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def fmt_month(d: date | None) -> str:
    return f"{MONTHS[d.month - 1]} {d.year}" if d else "—"


def chip(text: str, style: tuple[str, str]) -> str:
    bg, fg = style
    return f'<span class="wl-chip" style="background:{bg};color:{fg}">{esc(text)}</span>'


def img_div(url: str) -> str:
    """Image as a CSS background: if it fails to load, the placeholder underneath simply shows."""
    if not url:
        return ""
    safe = url.strip().replace('"', "%22").replace("'", "%27").replace("(", "%28").replace(")", "%29").replace(" ", "%20")
    return f'<div class="pic" style="background-image:url(&quot;{esc(safe)}&quot;)"></div>'


def _flat(html_str: str) -> str:
    """Markdown treats indented lines as code blocks; collapse the HTML to one line."""
    return "".join(line.strip() for line in html_str.splitlines())


def card_html(item: dict, icon: str, spec_fields: list[str], cheapest: bool = False) -> str:
    img = item.get("image") or ""
    img_tag = img_div(img)
    specs = item.get("specs") or {}
    keys = [k for k in spec_fields if specs.get(k)] + [k for k in specs if k not in spec_fields and specs.get(k)]
    spec_rows = "".join(f'<div class="wl-spec"><span>{esc(k)}</span><span title="{esc(specs[k])}">{esc(specs[k])}</span></div>'
                        for k in keys[:4])
    price = float(item.get("price") or 0)
    saved = float(item.get("saved_so_far") or 0)
    progress = ""
    if saved > 0 and price > 0 and item.get("status") not in ("Bought", "Dropped"):
        pct = min(100, saved / price * 100)
        progress = f'<div class="wl-progress" title="{eur(saved)} saved"><div style="width:{pct:.0f}%"></div></div>'
    rank = "" if item.get("status") in ("Bought", "Dropped") else f'<div class="wl-rank">#{item.get("rank", "")}</div>'
    return _flat(f"""
<div class="wl-card">
  <div class="wl-img">{rank}{'<div class="wl-cheap">Lowest price</div>' if cheapest else ''}
    <div class="ph">{esc(icon)}</div>{img_tag}</div>
  <div class="wl-body">
    <div class="wl-brand">{esc(item.get('brand'))}</div>
    <div class="wl-name" title="{esc(item.get('name'))}">{esc(item.get('name') or 'Untitled')}</div>
    <div><span class="wl-price">{eur(price) if price else '—'}</span><span class="wl-note">{esc(item.get('price_note'))}</span></div>
    <div class="wl-chips">{chip(item.get('priority', 'Want'), PRIORITY_STYLE.get(item.get('priority'), PRIORITY_STYLE['Want']))}
      {chip(item.get('status', 'Wishlist'), STATUS_STYLE.get(item.get('status'), STATUS_STYLE['Wishlist']))}</div>
    {progress}
    {'<div class="wl-specs">' + spec_rows + '</div>' if spec_rows else ''}
  </div>
</div>""")


def stat(label: str, value: str, sub: str = "", cls: str = "", tone: str = "") -> str:
    return (f'<div class="wl-stat {tone}"><div class="lbl">{esc(label)}</div>'
            f'<div class="val {cls}">{esc(value)}</div><div class="sub">{esc(sub)}</div></div>')


def section(title: str, meta: str = "") -> None:
    st.markdown(f'<div class="wl-section"><h3>{esc(title)}</h3><span class="meta">{esc(meta)}</span></div>',
                unsafe_allow_html=True)


def empty_state(icon: str, title: str, sub: str = "") -> None:
    st.markdown(f'<div class="wl-empty"><div class="big">{esc(icon)}</div><div style="font-weight:600;color:{TEXT};margin:.4rem 0">'
                f'{esc(title)}</div><div>{esc(sub)}</div></div>', unsafe_allow_html=True)
