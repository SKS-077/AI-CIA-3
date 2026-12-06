"""Visual identity: custom CSS, glass components and consistent charts.

The whole look is driven from here so every page inherits the same dark
futuristic system: midnight background, violet/cyan neon accents, glassmorphism
cards and restrained motion.
"""

from __future__ import annotations

import base64
import html as _html
from functools import lru_cache

import plotly.graph_objects as go
import streamlit as st

import config
from agent.personality_analyzer import DIMENSIONS

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
BG = "#05060F"
PANEL = "rgba(16,20,40,0.72)"
VIOLET = "#8B5CF6"
VIOLET_LIGHT = "#A78BFA"
CYAN = "#38BDF8"
PINK = "#F472B6"
GREEN = "#34D399"
AMBER = "#FBBF24"
TEXT = "#E8EBFF"
MUTED = "#9AA3C7"

COLORWAY = [VIOLET, CYAN, PINK, GREEN, AMBER]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@300;400;500;600;700&family=Inter:wght@300;400;500;600&display=swap');

:root {
  --ay-bg: #05060F;
  --ay-panel: rgba(16,20,40,0.72);
  --ay-stroke: rgba(124,88,255,0.22);
  --ay-stroke-strong: rgba(139,92,246,0.55);
  --ay-violet: #8B5CF6;
  --ay-violet-light: #A78BFA;
  --ay-cyan: #38BDF8;
  --ay-text: #E8EBFF;
  --ay-muted: #9AA3C7;
}

html, body, [class*="st-"], .stApp, .stMarkdown, p, span, div, label, input, textarea {
  font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
}

.stApp {
  background:
    radial-gradient(1100px 560px at 12% -12%, rgba(139,92,246,0.22), transparent 62%),
    radial-gradient(900px 520px at 92% -6%, rgba(56,189,248,0.16), transparent 58%),
    radial-gradient(800px 600px at 50% 110%, rgba(99,102,241,0.14), transparent 60%),
    #05060F;
  color: var(--ay-text);
}

header[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"] { right: 0.6rem; }
#MainMenu, footer { visibility: hidden; }
[data-testid="stDecoration"] { display: none; }

/* ---------- Sidebar ---------- */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, rgba(11,15,32,0.97), rgba(7,9,20,0.99));
  border-right: 1px solid rgba(124,88,255,0.16);
}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 0.55rem; }
[data-testid="stSidebarNav"] { padding-top: 0.25rem; }
[data-testid="stSidebarNav"] ul { gap: 0.15rem; }
[data-testid="stSidebarNav"] a {
  border-radius: 12px;
  padding: 0.42rem 0.7rem;
  margin: 0.08rem 0.35rem;
  border: 1px solid transparent;
  transition: all 0.18s ease;
}
[data-testid="stSidebarNav"] a:hover {
  background: rgba(124,88,255,0.14);
  border-color: rgba(124,88,255,0.32);
  transform: translateX(2px);
}
[data-testid="stSidebarNav"] a[aria-current="page"] {
  background: linear-gradient(90deg, rgba(139,92,246,0.30), rgba(56,189,248,0.10));
  border-color: rgba(139,92,246,0.5);
  box-shadow: 0 0 18px rgba(139,92,246,0.22);
}
[data-testid="stSidebarNav"] span { font-weight: 500; letter-spacing: 0.01em; }

/* ---------- Glass cards (st.container(border=True)) ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
  background: linear-gradient(160deg, rgba(22,27,52,0.72), rgba(10,13,28,0.62));
  border: 1px solid rgba(124,88,255,0.20);
  border-radius: 18px;
  padding: 1rem 1.1rem;
  box-shadow: 0 20px 45px -30px rgba(0,0,0,0.95), inset 0 1px 0 rgba(255,255,255,0.045);
  backdrop-filter: blur(14px);
  transition: border-color 0.22s ease, box-shadow 0.22s ease, transform 0.22s ease;
}
[data-testid="stVerticalBlockBorderWrapper"]:hover {
  border-color: rgba(139,92,246,0.38);
  box-shadow: 0 26px 55px -32px rgba(88,28,235,0.55), inset 0 1px 0 rgba(255,255,255,0.06);
}

/* ---------- Buttons ---------- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  background: linear-gradient(135deg, rgba(139,92,246,0.95), rgba(79,70,229,0.95));
  color: #FFFFFF;
  border: 1px solid rgba(167,139,250,0.5);
  border-radius: 12px;
  padding: 0.5rem 1.05rem;
  font-weight: 600;
  letter-spacing: 0.01em;
  transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
  box-shadow: 0 12px 26px -16px rgba(139,92,246,0.95);
}
.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
  transform: translateY(-1px);
  filter: brightness(1.07);
  border-color: rgba(196,181,253,0.8);
  box-shadow: 0 16px 32px -14px rgba(139,92,246,0.9);
}
.stButton > button:active { transform: translateY(0); }
.stButton > button[kind="secondary"] {
  background: rgba(16,20,40,0.8);
  border-color: rgba(124,88,255,0.3);
  color: #DDE2FF;
  box-shadow: none;
}

/* ---------- Inputs ---------- */
.stTextInput input, .stNumberInput input, .stTextArea textarea,
[data-baseweb="select"] > div, [data-baseweb="base-input"] {
  background: rgba(9,12,26,0.82) !important;
  border-radius: 12px !important;
  border-color: rgba(124,88,255,0.22) !important;
  color: var(--ay-text) !important;
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
}
.stTextInput input:focus, .stNumberInput input:focus, .stTextArea textarea:focus {
  border-color: rgba(139,92,246,0.75) !important;
  box-shadow: 0 0 0 3px rgba(139,92,246,0.16) !important;
}
[data-baseweb="select"] span { color: var(--ay-text); }
.stMultiSelect [data-baseweb="tag"] {
  background: rgba(139,92,246,0.24) !important;
  border: 1px solid rgba(139,92,246,0.45);
  color: #E9E4FF !important;
}
.stSlider [data-baseweb="slider"] div[role="slider"] {
  box-shadow: 0 0 12px rgba(139,92,246,0.75);
}

/* ---------- Tabs / expanders / forms ---------- */
.stTabs [data-baseweb="tab-list"] {
  gap: 0.4rem;
  background: rgba(13,17,34,0.7);
  padding: 0.3rem;
  border-radius: 14px;
  border: 1px solid rgba(124,88,255,0.16);
}
.stTabs [data-baseweb="tab"] {
  border-radius: 10px;
  padding: 0.35rem 0.9rem;
  color: var(--ay-muted);
  transition: all 0.18s ease;
}
.stTabs [aria-selected="true"] {
  background: linear-gradient(135deg, rgba(139,92,246,0.35), rgba(56,189,248,0.16));
  color: #FFFFFF !important;
}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

[data-testid="stExpander"] {
  background: rgba(12,16,32,0.62);
  border: 1px solid rgba(124,88,255,0.16);
  border-radius: 14px;
  overflow: hidden;
}
[data-testid="stExpander"] summary { font-weight: 500; }
[data-testid="stExpander"] summary:hover { color: var(--ay-violet-light); }

[data-testid="stMetric"] {
  background: linear-gradient(160deg, rgba(22,27,52,0.7), rgba(10,13,28,0.5));
  border: 1px solid rgba(124,88,255,0.18);
  border-radius: 16px;
  padding: 0.85rem 1rem;
}
[data-testid="stMetricLabel"] p { color: var(--ay-muted) !important; font-size: 0.8rem; letter-spacing: 0.04em; text-transform: uppercase; }
[data-testid="stMetricValue"] { color: var(--ay-text); font-weight: 600; }

[data-testid="stDataFrame"], [data-testid="stTable"] {
  border-radius: 14px;
  border: 1px solid rgba(124,88,255,0.18);
  overflow: hidden;
}

/* ---------- Chat ---------- */
[data-testid="stChatMessage"] {
  background: linear-gradient(160deg, rgba(20,25,48,0.72), rgba(10,13,28,0.6));
  border: 1px solid rgba(124,88,255,0.18);
  border-radius: 16px;
  padding: 0.85rem 1rem;
  animation: ay-fade 0.35s ease both;
}
[data-testid="stChatInput"] textarea {
  background: rgba(9,12,26,0.92) !important;
  border-radius: 14px !important;
}

/* ---------- Custom classes ---------- */
.ay-logo-wrap { display: flex; align-items: center; gap: 0.65rem; }
.ay-logo-badge {
  width: 42px; height: 42px; border-radius: 13px;
  background: radial-gradient(circle at 30% 25%, rgba(167,139,250,0.95), rgba(76,29,149,0.95) 55%, rgba(8,10,20,1));
  border: 1px solid rgba(196,181,253,0.5);
  box-shadow: 0 0 24px rgba(139,92,246,0.55), inset 0 0 18px rgba(56,189,248,0.35);
  display: flex; align-items: center; justify-content: center;
  font-family: 'Sora', sans-serif; font-weight: 700; font-size: 0.95rem; color: #F5F3FF;
  animation: ay-pulse 4s ease-in-out infinite;
}
.ay-wordmark { font-family: 'Sora', sans-serif; font-weight: 700; font-size: 1.02rem; letter-spacing: 0.16em; color: #F3F1FF; line-height: 1.1; }
.ay-wordmark small { display: block; font-family: 'Inter', sans-serif; font-weight: 400; font-size: 0.62rem; letter-spacing: 0.22em; color: #8E97BD; margin-top: 2px; }

.ay-eyebrow {
  display: inline-block; padding: 0.28rem 0.7rem; border-radius: 999px;
  border: 1px solid rgba(139,92,246,0.4);
  background: rgba(139,92,246,0.12);
  color: #C4B5FD; font-size: 0.7rem; letter-spacing: 0.16em; text-transform: uppercase; font-weight: 600;
}
.ay-hero-title {
  font-family: 'Sora', sans-serif; font-size: clamp(2.1rem, 4.6vw, 3.6rem); font-weight: 700;
  line-height: 1.03; margin: 0.55rem 0 0.5rem 0; letter-spacing: -0.02em; color: #F6F5FF;
}
.ay-grad {
  background: linear-gradient(100deg, #A78BFA 0%, #38BDF8 45%, #F472B6 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.ay-tagline { color: #B7BEDB; font-size: 1.02rem; line-height: 1.55; max-width: 44ch; }
.ay-muted { color: var(--ay-muted); font-size: 0.86rem; line-height: 1.55; }
.ay-small { color: var(--ay-muted); font-size: 0.76rem; letter-spacing: 0.02em; }

.ay-grid { display: grid; gap: 0.7rem; }
.ay-grid-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.ay-grid-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.ay-grid-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
@media (max-width: 900px) {
  .ay-grid-2, .ay-grid-3, .ay-grid-4 { grid-template-columns: 1fr; }
}

.ay-stat {
  position: relative; padding: 0.9rem 1rem; border-radius: 16px;
  background: linear-gradient(158deg, rgba(24,29,56,0.78), rgba(10,13,28,0.6));
  border: 1px solid rgba(124,88,255,0.2);
  display: flex; flex-direction: column; gap: 0.18rem;
  transition: transform 0.2s ease, border-color 0.2s ease;
  overflow: hidden;
}
.ay-stat:hover { transform: translateY(-2px); border-color: rgba(139,92,246,0.42); }
.ay-stat::after {
  content: ''; position: absolute; inset: auto -20% -60% -20%; height: 90px;
  background: radial-gradient(closest-side, rgba(139,92,246,0.28), transparent);
  pointer-events: none;
}
.ay-stat-label { font-size: 0.68rem; letter-spacing: 0.14em; text-transform: uppercase; color: #8E97BD; font-weight: 600; }
.ay-stat-value { font-family: 'Sora', sans-serif; font-size: 1.55rem; font-weight: 600; color: #F5F4FF; }
.ay-stat-note { font-size: 0.74rem; color: #9AA3C7; }

.ay-card {
  padding: 1rem 1.1rem; border-radius: 18px;
  background: linear-gradient(158deg, rgba(22,27,52,0.7), rgba(10,13,28,0.55));
  border: 1px solid rgba(124,88,255,0.2);
  backdrop-filter: blur(12px);
}
.ay-card h3, .ay-card h4 { font-family: 'Sora', sans-serif; margin: 0 0 0.35rem 0; color: #F1F0FF; font-size: 1rem; }
.ay-card p { margin: 0; color: #A8B0D0; font-size: 0.87rem; line-height: 1.55; }

.ay-chip {
  display: inline-flex; align-items: center; gap: 0.3rem;
  padding: 0.24rem 0.62rem; margin: 0.14rem 0.18rem 0.14rem 0;
  border-radius: 999px; font-size: 0.74rem;
  background: rgba(124,88,255,0.14); border: 1px solid rgba(139,92,246,0.34); color: #D8D2FF;
}
.ay-chip.cyan { background: rgba(56,189,248,0.12); border-color: rgba(56,189,248,0.35); color: #BAE6FD; }
.ay-chip.green { background: rgba(52,211,153,0.12); border-color: rgba(52,211,153,0.35); color: #A7F3D0; }
.ay-chip.amber { background: rgba(251,191,36,0.12); border-color: rgba(251,191,36,0.35); color: #FDE68A; }

.ay-avatar {
  width: 74px; height: 74px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-family: 'Sora', sans-serif; font-weight: 700; font-size: 1.4rem; color: #F8F5FF;
  background: radial-gradient(circle at 32% 28%, rgba(167,139,250,0.95), rgba(49,46,129,0.95) 60%, rgba(6,8,18,1));
  border: 1px solid rgba(196,181,253,0.55);
  box-shadow: 0 0 30px rgba(139,92,246,0.45), inset 0 0 22px rgba(56,189,248,0.28);
  padding: 0; overflow: hidden;
}
.ay-avatar img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; display: block; }

.ay-divider { height: 1px; margin: 1.1rem 0; background: linear-gradient(90deg, transparent, rgba(139,92,246,0.34), transparent); }
.ay-hero-wrap { animation: ay-fade 0.5s ease both; }
.ay-reveal { animation: ay-fade 0.45s ease both; }
.ay-ring { display:inline-flex; align-items:center; gap:0.4rem; font-size:0.76rem; color:#9AA3C7; }

@keyframes ay-fade {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}
@keyframes ay-pulse {
  0%, 100% { box-shadow: 0 0 22px rgba(139,92,246,0.5), inset 0 0 18px rgba(56,189,248,0.3); }
  50% { box-shadow: 0 0 32px rgba(139,92,246,0.75), inset 0 0 22px rgba(56,189,248,0.45); }
}

::-webkit-scrollbar { width: 9px; height: 9px; }
::-webkit-scrollbar-track { background: rgba(8,10,20,0.7); }
::-webkit-scrollbar-thumb { background: linear-gradient(180deg, #6D28D9, #2563EB); border-radius: 999px; }

hr { border-color: rgba(124,88,255,0.18); }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(value) -> str:
    return _html.escape(str(value if value is not None else ""))


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Reusable HTML components
# ---------------------------------------------------------------------------
def brand_block(subtitle: str = "AI DIGITAL TWIN") -> None:
    html(
        '<div class="ay-logo-wrap">'
        '<div class="ay-logo-badge">AY</div>'
        f'<div class="ay-wordmark">APP YOURSELF<small>{esc(subtitle)}</small></div>'
        "</div>"
    )


def page_header(eyebrow: str, title: str, subtitle: str = "") -> None:
    html(
        '<div class="ay-reveal">'
        f'<span class="ay-eyebrow">{esc(eyebrow)}</span>'
        f'<h2 style="font-family:Sora,sans-serif;font-size:1.85rem;margin:.55rem 0 .3rem 0;'
        f'font-weight:600;letter-spacing:-.01em;color:#F4F3FF;">{title}</h2>'
        + (f'<p class="ay-muted" style="max-width:72ch;">{subtitle}</p>' if subtitle else "")
        + "</div>"
    )


def hero(title_html: str, tagline: str, eyebrow: str = "") -> None:
    html(
        '<div class="ay-hero-wrap">'
        + (f'<span class="ay-eyebrow">{esc(eyebrow)}</span>' if eyebrow else "")
        + f'<div class="ay-hero-title">{title_html}</div>'
        + f'<p class="ay-tagline">{tagline}</p>'
        + "</div>"
    )


def grid(items: list[str], columns: int = 3) -> None:
    html(f'<div class="ay-grid ay-grid-{columns}">' + "".join(items) + "</div>")


def stat_cards(items: list[dict], columns: int = 4) -> None:
    cells = []
    for item in items:
        cells.append(
            '<div class="ay-stat">'
            f'<span class="ay-stat-label">{esc(item.get("label"))}</span>'
            f'<span class="ay-stat-value">{esc(item.get("value"))}</span>'
            f'<span class="ay-stat-note">{esc(item.get("note", ""))}</span>'
            "</div>"
        )
    grid(cells, columns=columns)


def info_card(title: str, body: str, extra_html: str = "") -> str:
    return (
        '<div class="ay-card">'
        f"<h3>{esc(title)}</h3>"
        f"<p>{body}</p>"
        f"{extra_html}"
        "</div>"
    )


def chips(values: list[str], tone: str = "") -> str:
    return "".join(f'<span class="ay-chip {tone}">{esc(value)}</span>' for value in values)


@lru_cache(maxsize=1)
def avatar_data_uri() -> str:
    """Inline the (small) avatar image so it renders inside custom HTML blocks."""
    try:
        encoded = base64.b64encode(config.TWIN_AVATAR_PATH.read_bytes()).decode("ascii")
    except OSError:
        return ""
    return f"data:image/png;base64,{encoded}"


def avatar_image_html(size: int, alt: str = "avatar") -> str:
    uri = avatar_data_uri()
    if not uri:
        return ""
    return (
        f'<img src="{uri}" alt="{esc(alt)}" style="width:{size}px;height:{size}px;'
        'border-radius:50%;object-fit:cover;display:block;" />'
    )


def avatar(initials: str, size: int = 74) -> None:
    """Human avatar when the asset exists, initials as the fallback."""
    uri = avatar_data_uri()
    if uri:
        html(
            f'<div class="ay-avatar" style="width:{size}px;height:{size}px;">'
            f'<img src="{uri}" alt="{esc(initials)} avatar" /></div>'
        )
    else:
        html(f'<div class="ay-avatar">{esc(initials)}</div>')


def divider() -> None:
    html('<div class="ay-divider"></div>')


def note(text: str) -> None:
    html(f'<p class="ay-small">{esc(text)}</p>')


def badge_row(items: list[tuple[str, str]]) -> None:
    """items = [(label, tone)] rendered as a chip row."""
    html(
        "".join(
            f'<span class="ay-chip {tone}">{esc(label)}</span>' for label, tone in items
        )
    )


# ---------------------------------------------------------------------------
# Chart helpers
# ---------------------------------------------------------------------------
def style_fig(fig: go.Figure, height: int | None = None) -> go.Figure:
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", color="#C9D0EE", size=12),
        margin=dict(l=8, r=8, t=42, b=8),
        colorway=COLORWAY,
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            orientation="h",
            yanchor="bottom",
            y=1.02,
            x=0,
            font=dict(size=11, color="#9AA3C7"),
        ),
        hoverlabel=dict(
            bgcolor="#12162B",
            bordercolor="rgba(139,92,246,0.5)",
            font=dict(color="#E8EBFF", size=12),
        ),
    )
    fig.update_xaxes(gridcolor="rgba(255,255,255,0.06)", zerolinecolor="rgba(255,255,255,0.1)")
    fig.update_yaxes(gridcolor="rgba(255,255,255,0.06)", zerolinecolor="rgba(255,255,255,0.1)")
    if height:
        fig.update_layout(height=height)
    return fig


def radar_figure(scores: dict[str, float], title: str = "Personality fingerprint") -> go.Figure:
    labels = [dim["label"] for dim in DIMENSIONS]
    values = [float(scores.get(dim["key"], 0.0)) for dim in DIMENSIONS]
    fig = go.Figure(
        go.Scatterpolar(
            r=values + values[:1],
            theta=labels + labels[:1],
            fill="toself",
            name="Profile",
            line=dict(color=VIOLET_LIGHT, width=2),
            fillcolor="rgba(139,92,246,0.22)",
            hovertemplate="%{theta}: %{r:.0f}/100<extra></extra>",
        )
    )
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#C9D0EE")),
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(
                range=[0, 100],
                showline=False,
                gridcolor="rgba(255,255,255,0.10)",
                tickfont=dict(size=9, color="#7C85AA"),
                tickvals=[25, 50, 75, 100],
            ),
            angularaxis=dict(
                gridcolor="rgba(255,255,255,0.10)",
                tickfont=dict(size=11, color="#C9D0EE"),
                linecolor="rgba(255,255,255,0.12)",
            ),
        ),
        showlegend=False,
        height=430,
    )
    return style_fig(fig)


def horizontal_bar(labels: list[str], values: list[float], title: str = "", height: int | None = None) -> go.Figure:
    colors = [VIOLET if index == 0 else "rgba(56,189,248,0.75)" for index in range(len(values))]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(color=colors, line=dict(width=0)),
            hovertemplate="%{y}: %{x:.0f}/100<extra></extra>",
            text=[f"{value:.0f}" for value in values],
            textposition="outside",
            textfont=dict(color="#C9D0EE", size=11),
        )
    )
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#C9D0EE")) if title else None,
        xaxis=dict(range=[0, max(105, max(values) + 10 if values else 100)], showgrid=True),
        yaxis=dict(autorange="reversed"),
        height=height or 60 + 46 * max(1, len(values)),
        margin=dict(l=8, r=24, t=42, b=8),
    )
    return style_fig(fig)


def donut(value: float, label: str, title: str = "") -> go.Figure:
    value = max(0.0, min(1.0, float(value)))
    fig = go.Figure(
        go.Pie(
            values=[value, max(0.0, 1 - value)],
            labels=[label, "remaining"],
            hole=0.72,
            sort=False,
            direction="clockwise",
            marker=dict(colors=[VIOLET, "rgba(255,255,255,0.06)"], line=dict(width=0)),
            textinfo="none",
            hoverinfo="skip",
        )
    )
    fig.add_annotation(
        text=f"<b>{round(value * 100)}%</b><br><span style='font-size:11px;color:#9AA3C7'>{esc(title)}</span>",
        showarrow=False,
        font=dict(size=22, color="#F5F4FF"),
    )
    fig.update_layout(height=230, margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
    return style_fig(fig)
