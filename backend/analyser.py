import json
import os

import anthropic
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-haiku-4-5-20251001"

THEME_SYSTEM_PROMPT = """You are a product analyst for Groww, an Indian investing app. Analyse the provided app reviews and group them into exactly these 5 themes: KYC & Onboarding, Payments & Withdrawals, Mutual Fund UX, App Performance, Customer Support.

For each theme return:
- theme_name (string)
- review_count (int)
- avg_rating (float, 1 decimal)
- sentiment (one of: positive / neutral / negative)
- top_keywords (list of 5 strings)
- theme_summary (1 sentence, max 15 words)

Respond ONLY in valid JSON array. No markdown fences, no explanation, no preamble."""

NOTE_SYSTEM_PROMPT = """You are a senior product manager writing a concise internal weekly pulse note for Groww's product and leadership team. Write in plain English. Be direct and actionable. Total word count must be 250 words or fewer.

Use exactly this format:

# Groww App – Weekly Review Pulse
**Week of:** {date_range}
**Total Reviews Analysed:** {n} | **Sources:** App Store + Play Store

---

## 🔴 Top Issues This Week
**1. {theme}** ({n} reviews, avg ⭐{rating}) — {one line summary}
**2. {theme}** ({n} reviews, avg ⭐{rating}) — {one line summary}
**3. {theme}** ({n} reviews, avg ⭐{rating}) — {one line summary}

---

## 💬 What Users Are Saying
> ⭐⭐ "{quote 1 — anonymised, no names}"
> ⭐⭐⭐ "{quote 2 — anonymised, no names}"
> ⭐ "{quote 3 — anonymised, no names}"

---

## ✅ Recommended Actions
1. **[Team]** — {specific action for PM or engineering}
2. **[Team]** — {specific action for support team}
3. **[Team]** — {specific action for growth or product}

---
*Auto-generated from public app store reviews. No PII included. Week of {date}.*

Respond with ONLY the formatted note. No extra commentary."""


def _strip_fences(text: str) -> str:
    """Remove accidental markdown code fences from model output."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
        if "```" in text:
            text = text[: text.rfind("```")]
    return text.strip()


def load_reviews_from_csv(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    required = {"date", "rating", "title", "review_text", "source"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"CSV missing columns: {missing}")
    return df


def analyse_reviews(df: pd.DataFrame) -> dict:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    # Build review text for Call 1
    reviews_text = "\n".join(
        f"[Rating: {row['rating']}/5] {row['review_text']}"
        for _, row in df.iterrows()
    )

    date_min = pd.to_datetime(df["date"]).min().strftime("%d %b %Y")
    date_max = pd.to_datetime(df["date"]).max().strftime("%d %b %Y")
    date_range = f"{date_min} – {date_max}"
    total = len(df)

    # ── Call 1: Theme Grouping ──────────────────────────────────────────────
    call1_user = (
        f"Here are {total} Groww app reviews collected from {date_range}:\n\n"
        f"{reviews_text}\n\n"
        "Group these reviews into the 5 themes as instructed and return the JSON array."
    )

    response1 = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=THEME_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": call1_user}],
    )

    themes_raw = _strip_fences(response1.content[0].text)
    themes: list[dict] = json.loads(themes_raw)

    # Top 3 themes by review_count
    top_themes = sorted(themes, key=lambda t: t["review_count"], reverse=True)[:3]

    # ── Call 2: Weekly Note ─────────────────────────────────────────────────
    note_system = (
        NOTE_SYSTEM_PROMPT
        .replace("{date_range}", date_range)
        .replace("{n}", str(total))
        .replace("{date}", date_max)
    )

    call2_user = (
        f"Date range: {date_range}\n"
        f"Total reviews: {total}\n\n"
        f"All 5 themes (JSON):\n{json.dumps(themes, indent=2)}\n\n"
        f"Top 3 themes by review count:\n{json.dumps(top_themes, indent=2)}\n\n"
        "Also include 3 representative anonymised user quotes drawn from the review texts above. "
        "Now write the weekly pulse note exactly as instructed."
    )

    response2 = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=note_system,
        messages=[{"role": "user", "content": call2_user}],
    )

    weekly_note = response2.content[0].text.strip()

    return {
        "themes": themes,
        "top_themes": top_themes,
        "weekly_note": weekly_note,
        "meta": {
            "total_reviews": total,
            "date_range": date_range,
        },
    }
