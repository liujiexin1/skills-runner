"""Execute a Claude Code skill via DeepSeek API with yfinance data."""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from anthropic import Anthropic
from ddgs import DDGS

import yfinance as yf

SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"

# ── ticker map per skill ───────────────────────────────────────

TICKERS = {
    "gev-tracker": ["GEV", "SMEGF", "MHVYF"],
    "sk-hynix-tracker": ["000660.KS", "SKHY", "005930.KS", "MU", "^KS11"],
    "sk-hynix-daily-predict": ["SKHY", "000660.KS", "SMH", "MU", "005930.KS", "^IXIC", "BZ=F", "^TNX", "DX-Y.NYB"],
    "ai-power-stocks-tracker": ["GEV", "PWR", "NVT", "VRT"],
}

NEWS_QUERIES = {
    "gev-tracker": [
        "GE Vernova GEV backlog gas turbine orders 2026",
        "GE Vernova analyst rating AI data center 2026",
    ],
    "sk-hynix-tracker": [
        "SK Hynix ADR Nasdaq listing HBM4 2026",
        "SK Hynix analyst rating NVIDIA Rubin 2026",
    ],
    "sk-hynix-daily-predict": [
        "SK Hynix ADR HBM4 news today",
        "KOSPI Korea foreign flows semiconductor",
    ],
    "ai-power-stocks-tracker": [
        "GE Vernova PWR Quanta Services NVT VRT data center AI 2026",
    ],
}

# ── data gathering ─────────────────────────────────────────────

def _fetch_prices(tickers):
    """Fetch structured price data via yfinance. Returns formatted string."""
    lines = []
    now = datetime.now()
    for t in tickers:
        try:
            tk = yf.Ticker(t)
            info = tk.info
            hist = tk.history(period="5d")
            if info.get("regularMarketPrice") is None:
                lines.append(f"\n### {t}: no market data")
                continue

            price = info.get("regularMarketPrice") or info.get("currentPrice", "N/A")
            prev = info.get("previousClose", "N/A")
            change = ((price - prev) / prev * 100) if isinstance(price, (int, float)) and isinstance(prev, (int, float)) and prev else 0

            lines.append(f"\n### {t} ({info.get('shortName', '')})")
            lines.append(f"  Price: {price}  |  Prev Close: {prev}  |  Change: {change:+.2f}%")
            lines.append(f"  Market Cap: {info.get('marketCap', 'N/A')}  |  P/E: {info.get('forwardPE', 'N/A')}")
            lines.append(f"  52W High: {info.get('fiftyTwoWeekHigh', 'N/A')}  |  52W Low: {info.get('fiftyTwoWeekLow', 'N/A')}")
            lines.append(f"  YTD Return: {info.get('ytdReturn', 'N/A')}")

            if not hist.empty:
                closes = hist["Close"].tolist()
                if len(closes) >= 2:
                    p5d = (closes[-1] - closes[0]) / closes[0] * 100
                    lines.append(f"  Last 5 days close: {[round(c, 2) for c in closes]}  (5d change: {p5d:+.2f}%)")
        except Exception as e:
            lines.append(f"\n### {t}: error - {e}")
    return "\n".join(lines)


def _fetch_news(skill):
    """Search recent news via DuckDuckGo. Returns formatted string."""
    queries = NEWS_QUERIES.get(skill, [])
    out = []
    with DDGS() as ddgs:
        for q in queries:
            try:
                results = list(ddgs.text(q, max_results=5))
                out.append(f"\n### News: {q}")
                for r in results:
                    out.append(f"- {r['title']}: {r['body']}  ({r['href']})")
            except Exception:
                pass
    return "\n".join(out)


# ── main ───────────────────────────────────────────────────────

def main():
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser()
    parser.add_argument("--skill", required=True)
    parser.add_argument("--extra", default="")
    args = parser.parse_args()

    skill_file = SKILLS_DIR / f"{args.skill}.md"
    if not skill_file.exists():
        print(f"ERROR: Skill file not found: {skill_file}")
        sys.exit(1)

    skill_prompt = skill_file.read_text(encoding="utf-8")

    # ── Gather data ──
    tickers = TICKERS.get(args.skill, [])
    price_data = ""
    if tickers:
        print(f"[*] Fetching prices for: {', '.join(tickers)}")
        price_data = _fetch_prices(tickers)
        print("[*] Prices fetched.\n")

    news = ""
    if args.skill in NEWS_QUERIES:
        print("[*] Fetching news...")
        news = _fetch_news(args.skill)
        print("[*] News fetched.\n")

    # ── Build prompt ──
    now = datetime.now().strftime("%Y-%m-%d %H:%M UTC")
    system = f"""You are a professional financial analyst executing a skill workflow.

Current time: {now}

## Skill Instructions
{skill_prompt}

## IMPORTANT
- You are running in GitHub Actions (headless, no file system).
- Generate the full analysis report DIRECTLY in your response.
- DO NOT use placeholder or demo data. Use the REAL data provided below.
- If data is missing for a required field, mark it as "N/A" and explain why.
- Keep your response under 8000 words."""

    if price_data:
        system += f"\n\n## Real-Time Stock Price Data (yfinance)\n{price_data}"

    if news:
        system += f"\n\n## Latest News (DuckDuckGo)\n{news}"

    if args.extra:
        system += f"\n\n## Additional User Request\n{args.extra}"

    system += "\n\nNow execute the skill workflow using the REAL data above. Produce the full report."

    # ── Call DeepSeek ──
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY not set")
        sys.exit(1)

    client = Anthropic(
        base_url="https://api.deepseek.com/anthropic",
        api_key=api_key,
    )

    print("=" * 70)
    print(f"  Skill: {args.skill}")
    print("=" * 70)
    print()

    response = client.messages.create(
        model="deepseek-v4-pro",
        max_tokens=16000,
        system=system,
        messages=[{
            "role": "user",
            "content": "Execute the skill workflow now using the real stock data provided. Produce the full analysis report with actual numbers."
        }],
    )

    text = "".join(
        block.text for block in response.content if hasattr(block, "text")
    )
    print(text)


if __name__ == "__main__":
    main()
