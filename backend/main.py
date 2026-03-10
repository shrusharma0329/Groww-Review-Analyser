import io
import json
import os
import sys
from pathlib import Path

import pandas as pd
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

load_dotenv()

# Ensure backend package is importable when run from any CWD
sys.path.insert(0, str(Path(__file__).parent))

from analyser import analyse_reviews, load_reviews_from_csv  # noqa: E402
from email_draft import generate_email_draft, send_email  # noqa: E402

app = FastAPI(title="Groww Review Analyser", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://preeminent-taffy-4b6aa9.netlify.app", "*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SAMPLE_CSV = Path(__file__).parent.parent / "data" / "reviews_sample.csv"
OUTPUT_DIR = Path(__file__).parent.parent / "output"
LATEST_NOTE_PATH = OUTPUT_DIR / "weekly_note_latest.md"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

REQUIRED_COLUMNS = {"date", "rating", "title", "review_text", "source"}


# ── Pydantic models ─────────────────────────────────────────────────────────

class AnalyseRequest(BaseModel):
    use_sample: bool = False
    reviews: list[dict] | None = None


class EmailDraftRequest(BaseModel):
    weekly_note: str
    week_label: str


# ── Helper ───────────────────────────────────────────────────────────────────

def _validate_df(df: pd.DataFrame) -> pd.DataFrame:
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"CSV is missing required columns: {sorted(missing)}",
        )
    return df


def _df_to_preview(df: pd.DataFrame) -> list[dict]:
    return df.head(5).fillna("").to_dict(orient="records")


def _date_range(df: pd.DataFrame) -> str:
    dates = pd.to_datetime(df["date"])
    return f"{dates.min().strftime('%d %b %Y')} – {dates.max().strftime('%d %b %Y')}"


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload")
async def upload_csv(file: UploadFile = File(...)):
    """Accept a CSV upload, validate columns, return preview."""
    contents = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(contents))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse CSV: {exc}")

    df = _validate_df(df)

    return {
        "review_count": len(df),
        "date_range": _date_range(df),
        "previews": _df_to_preview(df),
    }


@app.post("/analyse")
async def analyse(request: AnalyseRequest):
    """
    Run full analysis.
    - use_sample=true  → use bundled sample CSV
    - reviews=[...]    → use reviews passed from /upload response
    """
    if request.use_sample:
        if not SAMPLE_CSV.exists():
            raise HTTPException(status_code=404, detail="Sample CSV not found.")
        df = load_reviews_from_csv(str(SAMPLE_CSV))
    elif request.reviews:
        df = pd.DataFrame(request.reviews)
        df = _validate_df(df)
    else:
        raise HTTPException(
            status_code=422,
            detail="Provide either use_sample=true or a reviews list.",
        )

    try:
        result = analyse_reviews(df)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}")

    # Persist the note
    LATEST_NOTE_PATH.write_text(result["weekly_note"], encoding="utf-8")

    return result


@app.post("/draft-email")
def draft_email(request: EmailDraftRequest):
    """Generate (and optionally send) an email draft."""
    draft = generate_email_draft(request.weekly_note, request.week_label)
    draft = send_email(draft)
    return draft


@app.get("/download-note")
def download_note():
    """Download the latest weekly note as a markdown file."""
    if not LATEST_NOTE_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail="No note found. Run /analyse first.",
        )
    return FileResponse(
        path=str(LATEST_NOTE_PATH),
        media_type="text/markdown",
        filename="weekly_note_latest.md",
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
