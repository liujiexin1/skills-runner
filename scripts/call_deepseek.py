"""Execute a Claude Code skill via DeepSeek API (Anthropic-compatible endpoint)."""

import argparse
import os
import sys
from pathlib import Path

from anthropic import Anthropic
from ddgs import DDGS


SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"

# ── search helpers ──────────────────────────────────────────────

def _stock_searches(skill: str, extra: str) -> str:
    """Run relevant web searches for stock-tracking skills and return formatted results."""
    now = "August 2026"
    queries = {
        "gev-tracker": [
            f"GE Vernova GEV stock price backlog {now}",
            f"GE Vernova gas turbine orders AI data center {now}",
            f"GE Vernova analyst rating price target {now}",
        ],
        "sk-hynix-tracker": [
            f"SK Hynix 000660 stock price ADR Nasdaq listing {now}",
            f"SK Hynix HBM4 NVIDIA Rubin market share {now}",
            f"SK Hynix analyst rating price target {now}",
        ],
        "sk-hynix-daily-predict": [
            f"SKHY ADR SK Hynix stock price close",
            f"SMH SOX semiconductor ETF close",
            f"Micron MU stock price close",
            f"KOSPI Samsung 005930 stock price",
            f"Nasdaq futures NQ=F",
        ],
        "ai-power-stocks-tracker": [
            f"GE Vernova GEV stock price {now}",
            f"Quanta Services PWR stock price {now}",
            f"nVent NVT stock price {now}",
            f"Vertiv VRT stock price liquid cooling {now}",
        ],
    }

    qs = queries.get(skill, [])
    if extra:
        qs.append(extra)

    out = []
    with DDGS() as ddgs:
        for q in qs:
            try:
                results = list(ddgs.text(q, max_results=4))
                out.append(f"\n### Search: {q}")
                for r in results:
                    out.append(f"- {r['title']}: {r['body']}  ({r['href']})")
            except Exception:
                pass

    return "\n".join(out)


# ── main ────────────────────────────────────────────────────────

def main():
    # Fix Unicode output on Windows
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

    # Run web searches for stock skills
    search_results = ""
    if args.skill in (
        "gev-tracker", "sk-hynix-tracker", "sk-hynix-daily-predict",
        "ai-power-stocks-tracker"
    ):
        print("[*] Running web searches...")
        search_results = _stock_searches(args.skill, args.extra)
        print("[*] Searches complete.\n")

    # Build system prompt
    system = f"""You are a professional financial analyst executing a skill workflow.

## Skill Instructions
{skill_prompt}

## IMPORTANT - Execution Environment
- You are running in GitHub Actions (headless, no file system).
- You CANNOT save files, write to desktop, or execute bash commands.
- Generate the full analysis report DIRECTLY in your response.
- Use the real-time search results provided below.
- Keep your response under 8000 words."""

    if search_results:
        system += f"\n\n## Real-Time Search Results\n{search_results}"

    if args.extra:
        system += f"\n\n## Additional User Request\n{args.extra}"

    system += "\n\nNow execute the skill workflow and produce the report."

    # Call DeepSeek API
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY environment variable not set")
        sys.exit(1)

    client = Anthropic(
        base_url="https://api.deepseek.com/anthropic",
        api_key=api_key,
    )

    print("=" * 70)
    print(f"  Skill: {args.skill}")
    print(f"  Model: deepseek-v4-pro")
    print("=" * 70)
    print()

    response = client.messages.create(
        model="deepseek-v4-pro",
        max_tokens=16000,
        system=system,
        messages=[{
            "role": "user",
            "content": "Execute the skill workflow now. Use the search results provided. Produce the full analysis report."
        }],
    )

    text = "".join(
        block.text for block in response.content if hasattr(block, "text")
    )
    print(text)


if __name__ == "__main__":
    main()
