# Groww App Review Insights Analyser

## Overview
A lightweight prototype that ingests Groww app store reviews (CSV), uses the Anthropic Claude API to cluster them into five product themes, and generates a scannable weekly pulse note — complete with a shareable email draft and a clean web UI.

Built as a graded PM assignment using FastAPI (backend), React + Tailwind (frontend), and Anthropic's `claude-3-5-haiku-20241022` model.

---

## Setup

```bash
cd groww-review-analyser
pip install -r backend/requirements.txt
cp .env.example .env
# Add your ANTHROPIC_API_KEY to .env
uvicorn backend.main:app --reload --port 8000
# Open frontend/index.html in any browser
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | ✅ Yes | Your Anthropic API key |
| `EMAIL_TO` | No | Recipient address (default: `pm-team@groww.in`) |
| `EMAIL_USER` | No | Gmail sender address for SMTP sending |
| `EMAIL_PASSWORD` | No | Gmail App Password (not your main password) |

---

## How to Re-run for a New Week

1. Export new reviews CSV with the same schema: `date, rating, title, review_text, source`
2. Open `frontend/index.html` in a browser → **Upload CSV** → **Analyse**
3. New note auto-saves to `output/weekly_note_latest.md`
4. Click **Generate Email Draft** → copy and send

---

## Theme Legend

| Theme | What It Covers |
|---|---|
| KYC & Onboarding | Identity verification, document upload, account activation |
| Payments & Withdrawals | Bank linking, UPI flows, withdrawal processing |
| Mutual Fund UX | SIP setup, fund discovery, portfolio statements |
| App Performance | Crashes, load times, login failures, black screen |
| Customer Support | Response time, ticket resolution, chatbot quality |

---

## Folder Structure

```
groww-review-analyser/
├── README.md
├── .env.example
├── data/
│   └── reviews_sample.csv        # 70 anonymised fictional reviews
├── backend/
│   ├── main.py                   # FastAPI server (5 endpoints)
│   ├── analyser.py               # Two Claude API calls: theme grouping + note generation
│   ├── email_draft.py            # Email generation + optional Gmail SMTP send
│   └── requirements.txt
├── frontend/
│   └── index.html                # Single-file React 18 + Tailwind UI (no build step)
└── output/
    ├── weekly_note_sample.md     # Pre-generated sample output
    └── weekly_note_latest.md     # Auto-written on each /analyse run
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `POST` | `/upload` | Upload and validate a reviews CSV |
| `POST` | `/analyse` | Run Claude analysis; returns themes + note |
| `POST` | `/draft-email` | Generate (+ optionally send) email draft |
| `GET` | `/download-note` | Download latest note as `.md` |

---

## How It Works

```
CSV Reviews
    │
    ▼
[Claude Call 1]  ──►  5 Theme Groups (JSON)
    │                  (review_count, avg_rating, sentiment, keywords)
    ▼
[Claude Call 2]  ──►  Weekly Pulse Note (≤250 words, markdown)
    │
    ▼
FastAPI  ──►  React UI  ──►  Email Draft
```

Both Claude calls use `claude-3-5-haiku-20241022` with carefully structured system prompts to ensure consistent, schema-compliant output.
