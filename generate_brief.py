import html
import json
import os
import re
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import exchange_calendars as xcals
import yfinance as yf
from google import genai
from google.genai import types

# ==============================================================================
# 1. CONFIGURATION & FULL 67-STOCK PORTFOLIO DEFINITION
# ==============================================================================
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
OUTPUT_FILE = "index.html"

INDICES = [
    {"id": "SPX", "name": "S&P 500", "yf": "^GSPC"},
    {"id": "NDX", "name": "NASDAQ-100", "yf": "^NDX"},
    {"id": "STOXX", "name": "STOXX Europe 600", "yf": "^STOXX"},
    {"id": "FTSE", "name": "FTSE 100", "yf": "^FTSE"},
    {"id": "DAX", "name": "DAX 40", "yf": "^GDAXI"},
    {"id": "EURUSD", "name": "EUR / USD", "yf": "EURUSD=X"},
]

MACRO_TICKERS = {
    "US10Y": "^TNX",
    "VIX": "^VIX",
    "WTI": "CL=F",
    "BRENT": "BZ=F",
}

# Format: (Primary Ticker, Alt/EUR Ticker, Company, Watchlist, Sub-Sector, Yahoo Ticker, Currency Prefix/Suffix)
PORTFOLIO = [
    # --- Watchlist 1: EURO DivInv (49) ---
    ("MSFT", "MSF", "Microsoft", "euro", "Tech & Payments", "MSFT", "$"),
    ("MA", "M4I", "Mastercard", "euro", "Tech & Payments", "MA", "$"),
    ("COST", "CTO", "Costco Wholesale", "euro", "Staples & Retail", "COST", "$"),
    ("TGT", "DYH", "Target", "euro", "Staples & Retail", "TGT", "$"),
    ("WMT", "", "Walmart", "euro", "Staples & Retail", "WMT", "$"),
    ("TSCO", "TCOO", "Tesco", "euro", "Staples & Retail", "TSCO.L", "p"),
    ("CA", "", "Carrefour", "euro", "Staples & Retail", "CA.PA", "€"),
    ("AD", "", "Ahold Delhaize", "euro", "Staples & Retail", "AD.AS", "€"),
    ("JMT", "", "Jerónimo Martins", "euro", "Staples & Retail", "JMT.LS", "€"),
    ("KR", "KOG", "Kroger", "euro", "Staples & Retail", "KR", "$"),
    ("PEP", "", "PepsiCo", "euro", "Staples & Retail", "PEP", "$"),
    ("KO", "CCC3", "Coca-Cola", "euro", "Staples & Retail", "KO", "$"),
    ("CCH", "COQ", "Coca-Cola HBC", "euro", "Staples & Retail", "CCH.L", "p"),
    ("KDP", "DP5", "Keurig Dr Pepper", "euro", "Staples & Retail", "KDP", "$"),
    ("MDLZ", "KTF", "Mondelēz International", "euro", "Staples & Retail", "MDLZ", "$"),
    ("KHC", "KHNZ", "Kraft Heinz", "euro", "Staples & Retail", "KHC", "$"),
    ("NESN", "NESR", "Nestlé", "euro", "Staples & Retail", "NESN.SW", "CHF "),
    ("ULVR", "UNA", "Unilever", "euro", "Staples & Retail", "ULVR.L", "p"),
    ("PG", "PRG", "Procter & Gamble", "euro", "Staples & Retail", "PG", "$"),
    ("CL", "CPA", "Colgate-Palmolive", "euro", "Staples & Retail", "CL", "$"),
    ("SJM", "JM2", "J.M. Smucker", "euro", "Staples & Retail", "SJM", "$"),
    ("HSY", "", "Hershey", "euro", "Staples & Retail", "HSY", "$"),
    ("HEIA", "", "Heineken", "euro", "Staples & Retail", "HEIA.AS", "€"),
    ("ABI", "", "AB InBev", "euro", "Staples & Retail", "ABI.BR", "€"),
    ("DGE", "GUI", "Diageo", "euro", "Staples & Retail", "DGE.L", "p"),
    ("BATS", "BMT", "British American Tobacco", "euro", "Staples & Retail", "BATS.L", "p"),
    ("MO", "PHM7", "Altria Group", "euro", "Staples & Retail", "MO", "$"),
    ("HD", "HDI", "Home Depot", "euro", "Consumer Disc.", "HD", "$"),
    ("LOW", "LWE", "Lowe's", "euro", "Consumer Disc.", "LOW", "$"),
    ("MCD", "MDO", "McDonald's", "euro", "Consumer Disc.", "MCD", "$"),
    ("SBUX", "SRB", "Starbucks", "euro", "Consumer Disc.", "SBUX", "$"),
    ("DPZ", "EZV", "Domino's Pizza", "euro", "Consumer Disc.", "DPZ", "$"),
    ("JNJ", "", "Johnson & Johnson", "euro", "Healthcare", "JNJ", "$"),
    ("CVS", "", "CVS Health", "euro", "Healthcare", "CVS", "$"),
    ("XOM", "7DZ", "ExxonMobil", "euro", "Energy & Utilities", "XOM", "$"),
    ("ENI", "", "Eni", "euro", "Energy & Utilities", "ENI.MI", "€"),
    ("PBR", "PJXC", "Petrobras", "euro", "Energy & Utilities", "PBR", "$"),
    ("IBE", "", "Iberdrola", "euro", "Energy & Utilities", "IBE.MC", "€"),
    ("ENEL", "ENL", "Enel", "euro", "Energy & Utilities", "ENEL.MI", "€"),
    ("NG", "NNGF", "National Grid", "euro", "Energy & Utilities", "NG.L", "p"),
    ("DTE", "", "Deutsche Telekom", "euro", "Telecoms", "DTE.DE", "€"),
    ("TEF", "", "Telefónica", "euro", "Telecoms", "TEF.MC", "€"),
    ("TEL", "TEQ", "Telenor", "euro", "Telecoms", "TEL.OL", "NOK "),
    ("TELIA", "TLS", "Telia", "euro", "Telecoms", "TELIA.ST", "SEK "),
    ("VZ", "BAC", "Verizon", "euro", "Telecoms", "VZ", "$"),
    ("ALV", "", "Allianz", "euro", "Financials & REITs", "ALV.DE", "€"),
    ("G", "ASG", "Generali", "euro", "Financials & REITs", "G.MI", "€"),
    ("MAIN", "13M", "Main Street Capital", "euro", "Financials & REITs", "MAIN", "$"),
    ("O", "RY6", "Realty Income", "euro", "Financials & REITs", "O", "$"),
    # --- Watchlist 2: NoCompounds (18) ---
    ("NVDA", "NVD", "Nvidia", "nocomp", "AI, Semis & Cloud", "NVDA", "$"),
    ("AMD", "", "AMD", "nocomp", "AI, Semis & Cloud", "AMD", "$"),
    ("INTC", "INL", "Intel", "nocomp", "AI, Semis & Cloud", "INTC", "$"),
    ("GOOGL", "ABEA", "Alphabet", "nocomp", "AI, Semis & Cloud", "GOOGL", "$"),
    ("AMZN", "AMZ", "Amazon", "nocomp", "AI, Semis & Cloud", "AMZN", "$"),
    ("IBM", "", "IBM", "nocomp", "AI, Semis & Cloud", "IBM", "$"),
    ("MDB", "526", "MongoDB", "nocomp", "AI, Semis & Cloud", "MDB", "$"),
    ("DELL", "12DA", "Dell Technologies", "nocomp", "AI, Semis & Cloud", "DELL", "$"),
    ("HPE", "2HP", "Hewlett Packard Ent.", "nocomp", "AI, Semis & Cloud", "HPE", "$"),
    ("0992.HK", "LHL", "Lenovo Group", "nocomp", "AI, Semis & Cloud", "0992.HK", "HK$"),
    ("1810.HK", "3CP", "Xiaomi", "nocomp", "AI, Semis & Cloud", "1810.HK", "HK$"),
    ("ANT", "", "Anthropic (Private/Pre-IPO)", "nocomp", "AI, Semis & Cloud", None, "$"),
    ("TSLA", "TLO", "Tesla", "nocomp", "Autos & Cyclicals", "TSLA", "$"),
    ("MBG", "", "Mercedes-Benz Group", "nocomp", "Autos & Cyclicals", "MBG.DE", "€"),
    ("LHA", "", "Deutsche Lufthansa", "nocomp", "Autos & Cyclicals", "LHA.DE", "€"),
    ("VALE", "XVALO", "Vale", "nocomp", "Autos & Cyclicals", "VALE", "$"),
    ("BBD", "XBBDC", "Banco Bradesco", "nocomp", "Autos & Cyclicals", "BBD", "$"),
    ("SPCX", "", "SpaceX (Private/Pre-IPO)", "nocomp", "Autos & Cyclicals", None, "$"),
]


# ==============================================================================
# 2. SCHEDULE & MARKET HOLIDAY GUARD
# ==============================================================================
def should_run() -> tuple[bool, datetime]:
    ny_now = datetime.now(ZoneInfo("America/New_York"))
    force = os.getenv("FORCE_RUN", "").lower() == "true" or "--force" in sys.argv
    if force:
        return True, ny_now

    # Handle dual UTC cron triggers (20:20 & 21:20 UTC) so we run once at ~16:20 ET
    if ny_now.hour != 16 or ny_now.minute < 15:
        print(f"Skipping: NY time is {ny_now.strftime('%H:%M')} (target ~16:20 ET).")
        return False, ny_now

    xnas = xcals.get_calendar("XNAS")
    session_date = ny_now.strftime("%Y-%m-%d")
    if not xnas.is_session(session_date):
        print(f"Skipping: {session_date} is not an XNAS trading session.")
        return False, ny_now

    return True, ny_now


# ==============================================================================
# 3. FETCH EXACT PRICES VIA YFINANCE
# ==============================================================================
def fetch_prices() -> tuple[dict, dict, dict]:
    yf_symbols = (
        [i["yf"] for i in INDICES]
        + list(MACRO_TICKERS.values())
        + [item[5] for item in PORTFOLIO if item[5]]
    )

    data = yf.download(
        tickers=yf_symbols,
        period="7d",
        interval="1d",
        group_by="ticker",
        auto_adjust=False,
        progress=False,
        threads=True,
    )

    def extract_quote(sym: str) -> dict | None:
        try:
            df = data[sym] if len(yf_symbols) > 1 else data
            closes = df["Close"].dropna()
            if len(closes) < 2:
                return None
            last_px = float(closes.iloc[-1])
            prev_px = float(closes.iloc[-2])
            pct = ((last_px - prev_px) / prev_px) * 100.0
            last_date = closes.index[-1].strftime("%b %d")
            return {"price": last_px, "pct": pct, "date": last_date}
        except Exception:
            return None

    idx_quotes = {i["id"]: extract_quote(i["yf"]) for i in INDICES}
    macro_quotes = {k: extract_quote(v) for k, v in MACRO_TICKERS.items()}
    stock_quotes = {
        item[0]: extract_quote(item[5]) if item[5] else None for item in PORTFOLIO
    }
    return idx_quotes, macro_quotes, stock_quotes


def format_price(val: float | None, curr: str) -> str:
    if val is None:
        return "—"
    if curr == "p":
        return f"{val:,.2f}p" if val < 1000 else f"{val:,.0f}p"
    if curr == "RATE":
        return f"{val:.2f}%"
    if curr == "FX":
        return f"{val:.4f}"
    return f"{curr}{val:,.2f}"


# ==============================================================================
# 4. ENRICH WITH GEMINI + GOOGLE SEARCH GROUNDING
# ==============================================================================
def fetch_ai_brief(ny_now: datetime, idx_quotes: dict, stock_quotes: dict) -> dict:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    client = genai.Client(api_key=api_key)

    movers_summary = []
    all_tickers = []
    for tkr, alt, name, wl, _, _, curr in PORTFOLIO:
        q = stock_quotes.get(tkr)
        all_tickers.append(f"{tkr} ({name})")
        if q and abs(q["pct"]) >= 1.5:
            movers_summary.append(
                f"{tkr} ({name}): {format_price(q['price'], curr)} ({q['pct']:+.2f}%)"
            )

    stoxx_missing = idx_quotes.get("STOXX") is None
    stoxx_note = (
        "STOXX Europe 600 (^STOXX) returned empty from Yahoo Finance; search and include its latest close & % change in stoxx_fallback."
        if stoxx_missing
        else ""
    )

    prompt = f"""
You are a concise equity research analyst. Today is {ny_now.strftime('%A, %B %d, %Y')} after the NASDAQ close ({ny_now.strftime('%H:%M')} ET).
Use Google Search to verify today's market news, earnings, dividend announcements/ex-dates, analyst ratings, and 7-day upcoming catalysts.

Material (>1.5%) price movers detected:
{chr(10).join(movers_summary) if movers_summary else "None detected over 1.5%."}

Full watchlist to monitor for breaking news/earnings/dividends/pre-IPO updates (including ANT/Anthropic & SPCX/SpaceX):
{", ".join(all_tickers)}

{stoxx_note}

Return ONLY valid JSON matching this exact schema (no markdown fences, no commentary):
{{
  "stoxx_fallback": {{"price": "653.30", "pct": "-0.26%"}},
  "macro_driver": "1-2 concise sentences on today's primary US/EU macro driver, central banks, yields, and EUR/USD impact.",
  "holdings": {{
    "TICKER": {{
      "catalyst": "Concise 1-sentence catalyst (or earnings/dividend/rating note).",
      "is_news": true,
      "private_quote": "Optional price/pct string ONLY for ANT or SPCX if traded on pre-IPO/secondary markets"
    }}
  }},
  "spotlights": [
    {{
      "title": "TICKER ($Price) — Short Headline",
      "badge": "Badge text",
      "badge_type": "neg",
      "bull": "Concise bull catalyst summary.",
      "bear": "Concise bear risk summary."
    }}
  ],
  "upcoming_7d": [
    {{
      "date": "Thu, Dec. 10",
      "tag": "",
      "items_html": "<strong>Event:</strong> Short impact note on watchlist holdings."
    }}
  ]
}}

Rules:
- Include entries in "holdings" ONLY for stocks with material price moves (>1.5%) OR concrete news/earnings/dividends/rating changes today (plus ANT and SPCX if active). Do not invent news for quiet holdings.
- Include up to 2 spotlights (most impactful movers/inflections) and 5-7 upcoming_7d rows covering the next 7 days (Fed/ECB/BoE, CPI/PPI, earnings, ex-div dates).
- Never give personalized buy/sell advice.
"""

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.2,
        ),
    )

    raw_text = response.text or "{}"
    match = re.search(r"\{.*\}", raw_text, re.DOTALL)
    if not match:
        raise ValueError(f"Model did not return JSON:\n{raw_text[:500]}")
    return json.loads(match.group(0))


# ==============================================================================
# 5. RENDER SELF-CONTAINED HTML DASHBOARD
# ==============================================================================
def render_html(
    ny_now: datetime,
    idx_quotes: dict,
    macro_quotes: dict,
    stock_quotes: dict,
    ai_data: dict,
) -> str:
    dublin_now = ny_now.astimezone(ZoneInfo("Europe/Dublin"))

    def pill_class(pct: float | None) -> str:
        if pct is None:
            return "neu"
        return "pos" if pct >= 0 else "neg"

    # Build Index Cards
    idx_cards_html = []
    for idx in INDICES:
        q = idx_quotes.get(idx["id"])
        if idx["id"] == "STOXX" and q is None and ai_data.get("stoxx_fallback"):
            fb = ai_data["stoxx_fallback"]
            val_str = html.escape(str(fb.get("price", "—")))
            pct_str = html.escape(str(fb.get("pct", "—")))
            p_cls = "neg" if pct_str.startswith("-") else ("pos" if pct_str.startswith("+") else "neu")
        elif q:
            val_str = f"{q['price']:.4f}" if idx["id"] == "EURUSD" else f"{q['price']:,.2f}"
            pct_str = f"{q['pct']:+.2f}%"
            p_cls = pill_class(q["pct"])
        else:
            val_str, pct_str, p_cls = "—", "N/A", "neu"

        idx_cards_html.append(
            f"""<div class="idx-card">
        <div class="idx-name">{html.escape(idx['name'])}</div>
        <div class="idx-val num">{val_str}</div>
        <span class="pill {p_cls} num">{pct_str}</span>
      </div>"""
        )

    # Macro Bar
    us10y = macro_quotes.get("US10Y")
    vix = macro_quotes.get("VIX")
    wti = macro_quotes.get("WTI")
    brent = macro_quotes.get("BRENT")
    us10y_str = f"{us10y['price']:.2f}%" if us10y else "—"
    vix_str = f"{vix['price']:.2f} ({vix['pct']:+.2f}%)" if vix else "—"
    oil_str = (
        f"${wti['price']:.2f} ({wti['pct']:+.1f}%) / ${brent['price']:.2f} ({brent['pct']:+.1f}%)"
        if (wti and brent)
        else "—"
    )
    macro_driver = html.escape(ai_data.get("macro_driver", "Market macro update unavailable."))

    # Build Watchlist Rows
    holdings_ai = ai_data.get("holdings", {})

    def build_rows(target_wl: str) -> str:
        rows = []
        for tkr, alt, name, wl, sector, yf_sym, curr in PORTFOLIO:
            if wl != target_wl:
                continue
            q = stock_quotes.get(tkr)
            ai_info = holdings_ai.get(tkr, {})
            has_news = bool(ai_info.get("is_news"))
            is_big_move = bool(q and abs(q["pct"]) >= 1.5)
            is_mover = "1" if (is_big_move or has_news) else "0"

            alt_html = f' <span class="alt-tkr">/ {html.escape(alt)}</span>' if alt else ""

            if q:
                px_html = (
                    f'<span class="px num">{format_price(q["price"], curr)}</span> '
                    f'<span class="pill {pill_class(q["pct"])} num">{q["pct"]:+.2f}%</span>'
                    f'<span class="ts">{html.escape(q["date"])}</span>'
                )
            elif ai_info.get("private_quote"):
                px_html = (
                    f'<span class="px num">{html.escape(ai_info["private_quote"])}</span> '
                    f'<span class="pill neu">Pre-IPO</span>'
                )
            else:
                px_html = '<span class="px num">—</span> <span class="pill neu">Quiet</span>'

            catalyst = ai_info.get("catalyst") or (
                "No material news or >1.5% move." if not is_big_move else "Price move >1.5% on session flow."
            )

            rows.append(
                f"""<tr data-mover="{is_mover}">
              <td><span class="tkr">{html.escape(tkr)}</span>{alt_html}<span class="co">{html.escape(name)}</span></td>
              <td class="sector-tag">{html.escape(sector)}</td>
              <td>{px_html}</td>
              <td>{html.escape(catalyst)}</td>
            </tr>"""
            )
        return "\n".join(rows)

    euro_rows = build_rows("euro")
    nocomp_rows = build_rows("nocomp")

    # Spotlights
    spot_blocks = []
    for sp in ai_data.get("spotlights", [])[:2]:
        b_type = sp.get("badge_type", "warn")
        if b_type not in ("pos", "neg", "warn", "neu"):
            b_type = "warn"
        spot_blocks.append(
            f"""<div class="spot-block">
          <div class="spot-head">
            <strong>{html.escape(sp.get('title', ''))}</strong>
            <span class="pill {b_type}">{html.escape(sp.get('badge', ''))}</span>
          </div>
          <ul class="bb-list">
            <li><span class="bb-tag" style="color: var(--pos);">Bull:</span> {html.escape(sp.get('bull', ''))}</li>
            <li><span class="bb-tag" style="color: var(--neg);">Bear:</span> {html.escape(sp.get('bear', ''))}</li>
          </ul>
        </div>"""
        )

    # Upcoming 7-Day Catalysts
    cat_rows = []
    for item in ai_data.get("upcoming_7d", []):
        tag = item.get("tag", "")
        tag_html = f'<br><span class="pill warn" style="margin-top:3px;">{html.escape(tag)}</span>' if tag else ""
        cat_rows.append(
            f"""<div class="cat-row">
            <div class="cat-date">{html.escape(item.get('date', ''))}{tag_html}</div>
            <div>{item.get('items_html', '')}</div>
          </div>"""
        )

    timestamp_str = (
        f"{ny_now.strftime('%a, %b %d, %Y')} · {ny_now.strftime('%I:%M %p ET')} "
        f"({dublin_now.strftime('%H:%M')} Dublin)"
    )

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Portfolio Brief — {ny_now.strftime('%b %d, %Y')}</title>
  <style>
    :root {{
      --bg: #f5f7fb; --surface: #ffffff; --surface-alt: #f1f5f9; --border: #e2e8f0;
      --text: #0f172a; --muted: #475569; --subtle: #64748b; --accent: #1d4ed8;
      --pos: #047857; --pos-bg: #ecfdf5; --pos-border: #a7f3d0;
      --neg: #be123c; --neg-bg: #fff1f2; --neg-border: #fecdd3;
      --warn: #b45309; --warn-bg: #fffbeb; --warn-border: #fde68a;
      --shadow: 0 1px 2px rgba(15, 23, 42, 0.05); --r: 10px;
      --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }}
    [data-theme="dark"] {{
      --bg: #0b1120; --surface: #111827; --surface-alt: #1e293b; --border: #1f2937;
      --text: #f8fafc; --muted: #cbd5e1; --subtle: #94a3b8; --accent: #60a5fa;
      --pos: #34d399; --pos-bg: rgba(16, 185, 129, 0.12); --pos-border: rgba(52, 211, 153, 0.25);
      --neg: #fb7185; --neg-bg: rgba(244, 63, 94, 0.12); --neg-border: rgba(251, 113, 133, 0.25);
      --warn: #fbbf24; --warn-bg: rgba(245, 158, 11, 0.12); --warn-border: rgba(251, 191, 36, 0.25);
      --shadow: 0 2px 8px rgba(0, 0, 0, 0.35);
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: var(--sans); background: var(--bg); color: var(--text); line-height: 1.45; font-size: 13.5px; }}
    .num {{ font-family: var(--mono); font-variant-numeric: tabular-nums; }}
    .wrap {{ max-width: 1240px; margin: 0 auto; padding: 20px 18px 44px; }}
    header {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 14px; margin-bottom: 14px; border-bottom: 1px solid var(--border); }}
    h1 {{ font-size: 1.35rem; font-weight: 700; letter-spacing: -0.02em; }}
    .meta {{ font-size: 0.78rem; color: var(--subtle); margin-top: 2px; }}
    .btn {{ border: 1px solid var(--border); background: var(--surface); color: var(--muted); padding: 6px 12px; border-radius: 999px; font-size: 0.78rem; font-weight: 600; cursor: pointer; }}
    .btn:hover {{ border-color: var(--accent); color: var(--text); }}
    .idx-grid {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; margin-bottom: 10px; }}
    .idx-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 9px 12px; box-shadow: var(--shadow); }}
    .idx-name {{ font-size: 0.68rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--subtle); }}
    .idx-val {{ font-size: 1.02rem; font-weight: 700; margin: 2px 0 4px; }}
    .pill {{ display: inline-block; padding: 1px 7px; border-radius: 999px; font-size: 0.7rem; font-weight: 700; border: 1px solid transparent; white-space: nowrap; }}
    .pos {{ color: var(--pos); background: var(--pos-bg); border-color: var(--pos-border); }}
    .neg {{ color: var(--neg); background: var(--neg-bg); border-color: var(--neg-border); }}
    .warn {{ color: var(--warn); background: var(--warn-bg); border-color: var(--warn-border); }}
    .neu {{ color: var(--muted); background: var(--surface-alt); border-color: var(--border); }}
    .macro-bar {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 9px 14px; margin-bottom: 16px; font-size: 0.82rem; color: var(--muted); display: flex; flex-wrap: wrap; gap: 6px 16px; box-shadow: var(--shadow); }}
    .macro-bar strong {{ color: var(--text); }}
    .toolbar {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 12px; background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 10px 12px; box-shadow: var(--shadow); }}
    .toolbar-left {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }}
    .tabs {{ display: inline-flex; background: var(--surface-alt); padding: 3px; border-radius: 8px; border: 1px solid var(--border); gap: 2px; }}
    .tab {{ border: none; background: transparent; color: var(--subtle); padding: 5px 10px; border-radius: 6px; font-size: 0.76rem; font-weight: 600; cursor: pointer; }}
    .tab.active {{ background: var(--surface); color: var(--text); box-shadow: var(--shadow); }}
    .search-box {{ padding: 6px 11px; border-radius: 8px; border: 1px solid var(--border); background: var(--bg); color: var(--text); font-size: 0.82rem; min-width: 220px; outline: none; }}
    .watchlist-group {{ margin-bottom: 18px; }}
    .group-label {{ font-size: 0.74rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--accent); margin-bottom: 6px; display: flex; justify-content: space-between; padding: 0 2px; }}
    .group-count {{ color: var(--subtle); font-weight: 600; text-transform: none; letter-spacing: 0; }}
    .table-box {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); overflow-x: auto; box-shadow: var(--shadow); }}
    table {{ width: 100%; border-collapse: collapse; text-align: left; }}
    th {{ padding: 8px 12px; font-size: 0.69rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--subtle); background: var(--surface-alt); border-bottom: 1px solid var(--border); white-space: nowrap; }}
    td {{ padding: 7px 12px; border-bottom: 1px solid var(--border); font-size: 0.82rem; color: var(--muted); vertical-align: middle; }}
    tr:last-child td {{ border-bottom: none; }}
    tr:hover td {{ background: var(--surface-alt); }}
    .tkr {{ font-family: var(--mono); font-weight: 700; color: var(--text); font-size: 0.83rem; }}
    .alt-tkr {{ font-family: var(--mono); font-size: 0.73rem; color: var(--subtle); }}
    .co {{ font-size: 0.77rem; color: var(--subtle); display: block; }}
    .sector-tag {{ font-size: 0.73rem; color: var(--subtle); white-space: nowrap; }}
    .px {{ font-weight: 700; color: var(--text); white-space: nowrap; }}
    .ts {{ font-size: 0.68rem; color: var(--subtle); display: block; }}
    .bottom-grid {{ display: grid; grid-template-columns: 1fr 1.15fr; gap: 16px; margin-top: 6px; }}
    .card {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 14px 16px; box-shadow: var(--shadow); }}
    .card h2 {{ font-size: 0.96rem; font-weight: 700; margin-bottom: 10px; }}
    .spot-block {{ margin-bottom: 12px; padding-bottom: 10px; border-bottom: 1px solid var(--border); }}
    .spot-block:last-child {{ margin-bottom: 0; padding-bottom: 0; border-bottom: none; }}
    .spot-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 5px; gap: 8px; flex-wrap: wrap; }}
    .bb-list {{ list-style: none; display: flex; flex-direction: column; gap: 4px; font-size: 0.81rem; }}
    .bb-tag {{ font-weight: 700; font-size: 0.72rem; text-transform: uppercase; margin-right: 4px; }}
    .cat-list {{ display: flex; flex-direction: column; gap: 7px; }}
    .cat-row {{ display: grid; grid-template-columns: 80px 1fr; gap: 10px; padding-bottom: 7px; border-bottom: 1px solid var(--border); font-size: 0.81rem; color: var(--muted); }}
    .cat-row:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .cat-date {{ font-weight: 700; color: var(--text); font-size: 0.78rem; }}
    .cat-row strong {{ color: var(--text); }}
    footer {{ margin-top: 18px; padding-top: 12px; border-top: 1px solid var(--border); font-size: 0.74rem; color: var(--subtle); display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; }}
    .hidden {{ display: none !important; }}
    @media (max-width: 1024px) {{ .idx-grid {{ grid-template-columns: repeat(3, 1fr); }} .bottom-grid {{ grid-template-columns: 1fr; }} }}
    @media (max-width: 640px) {{ .idx-grid {{ grid-template-columns: repeat(2, 1fr); }} .cat-row {{ grid-template-columns: 1fr; gap: 2px; }} .search-box {{ width: 100%; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>Full Portfolio Dashboard (67 Positions)</h1>
        <div class="meta">Generated after NASDAQ close: <strong>{html.escape(timestamp_str)}</strong></div>
      </div>
      <button class="btn" id="themeBtn">🌙 Dark</button>
    </header>

    <div class="idx-grid">
      {"".join(idx_cards_html)}
    </div>

    <div class="macro-bar">
      <span><strong>US 10Y:</strong> <span class="num">{us10y_str}</span></span>
      <span><strong>VIX:</strong> <span class="num">{vix_str}</span></span>
      <span><strong>WTI / Brent:</strong> <span class="num">{oil_str}</span></span>
      <span><strong>Macro Driver:</strong> {macro_driver}</span>
    </div>

    <div class="toolbar">
      <div class="toolbar-left">
        <div class="tabs" id="groupTabs">
          <button class="tab active" data-group="all">All (67)</button>
          <button class="tab" data-group="euro">EURO DivInv (49)</button>
          <button class="tab" data-group="nocomp">NoCompounds (18)</button>
        </div>
        <div class="tabs" id="modeTabs">
          <button class="tab active" data-mode="all">All Holdings</button>
          <button class="tab" data-mode="movers">Movers &amp; News Only</button>
        </div>
      </div>
      <input type="search" id="searchInput" class="search-box" placeholder="Filter ticker or company..." />
    </div>

    <div class="watchlist-group" data-watchlist="euro">
      <div class="group-label">
        <span>Watchlist 1 — EURO DivInv (Global &amp; European Dividend / Defensive Core)</span>
        <span class="group-count" id="euroCount">49 of 49 shown</span>
      </div>
      <div class="table-box">
        <table>
          <thead><tr><th style="width:195px;">Ticker / Company</th><th style="width:145px;">Sub-Sector</th><th style="width:165px;">Latest Price &amp; Move</th><th>Status / Primary Catalyst</th></tr></thead>
          <tbody>{euro_rows}</tbody>
        </table>
      </div>
    </div>

    <div class="watchlist-group" data-watchlist="nocomp">
      <div class="group-label">
        <span>Watchlist 2 — NoCompounds (Tech, AI, Autos &amp; Cyclicals)</span>
        <span class="group-count" id="nocompCount">18 of 18 shown</span>
      </div>
      <div class="table-box">
        <table>
          <thead><tr><th style="width:195px;">Ticker / Company</th><th style="width:145px;">Sub-Sector</th><th style="width:165px;">Latest Price &amp; Move</th><th>Status / Primary Catalyst</th></tr></thead>
          <tbody>{nocomp_rows}</tbody>
        </table>
      </div>
    </div>

    <div class="bottom-grid">
      <div class="card">
        <h2>Key Risk &amp; Inflection Spotlight</h2>
        {"".join(spot_blocks)}
      </div>
      <div class="card">
        <h2>Upcoming Portfolio Catalysts (Next 7 Days)</h2>
        <div class="cat-list">{"".join(cat_rows)}</div>
      </div>
    </div>

    <footer>
      <span>All 67 Watchlist Positions · Automated via yfinance + Gemini Search Grounding</span>
      <span>Objective market research only — not personalized investment advice.</span>
    </footer>
  </div>

  <script>
    (function () {{
      const root = document.documentElement;
      const themeBtn = document.getElementById("themeBtn");
      function setTheme(t) {{
        root.setAttribute("data-theme", t);
        themeBtn.textContent = t === "dark" ? "☀️ Light" : "🌙 Dark";
      }}
      const saved = localStorage.getItem("pfFullTheme");
      if (saved === "dark" || saved === "light") setTheme(saved);
      themeBtn.addEventListener("click", () => {{
        const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
        setTheme(next);
        localStorage.setItem("pfFullTheme", next);
      }});

      let activeGroup = "all", activeMode = "all", searchTerm = "";
      const groups = document.querySelectorAll(".watchlist-group");
      const groupTabs = document.querySelectorAll("#groupTabs .tab");
      const modeTabs = document.querySelectorAll("#modeTabs .tab");
      const searchInput = document.getElementById("searchInput");

      function applyFilters() {{
        groups.forEach((group) => {{
          const wl = group.getAttribute("data-watchlist");
          group.classList.toggle("hidden", activeGroup !== "all" && activeGroup !== wl);
          const rows = group.querySelectorAll("tbody tr");
          let visibleCount = 0;
          rows.forEach((row) => {{
            const isMover = row.getAttribute("data-mover") === "1";
            const show = (activeMode === "all" || isMover) && (!searchTerm || row.textContent.toLowerCase().includes(searchTerm));
            row.classList.toggle("hidden", !show);
            if (show) visibleCount++;
          }});
          const countEl = document.getElementById(wl === "euro" ? "euroCount" : "nocompCount");
          if (countEl) countEl.textContent = `${{visibleCount}} of ${{rows.length}} shown`;
        }});
      }}

      groupTabs.forEach((tab) => tab.addEventListener("click", () => {{
        groupTabs.forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        activeGroup = tab.getAttribute("data-group");
        applyFilters();
      }}));

      modeTabs.forEach((tab) => tab.addEventListener("click", () => {{
        modeTabs.forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        activeMode = tab.getAttribute("data-mode");
        applyFilters();
      }}));

      searchInput.addEventListener("input", (e) => {{
        searchTerm = e.target.value.trim().toLowerCase();
        applyFilters();
      }});
    }})();
  </script>
</body>
</html>
"""


def main() -> None:
    run, ny_now = should_run()
    if not run:
        return

    print("Fetching prices for indices and 67 holdings...")
    idx_quotes, macro_quotes, stock_quotes = fetch_prices()

    print(f"Fetching news & catalysts via {GEMINI_MODEL} with Google Search...")
    ai_data = fetch_ai_brief(ny_now, idx_quotes, stock_quotes)

    html_output = render_html(ny_now, idx_quotes, macro_quotes, stock_quotes, ai_data)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(html_output)
    print(f"Successfully wrote {OUTPUT_FILE}.")


if __name__ == "__main__":
    main()