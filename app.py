from __future__ import annotations

import ast
import csv
import os
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
DATA = ROOT / "Data"
UPLOAD_DIR = Path(os.getenv("DATA_DIR", str(DATA)))


def parse_options(raw: str) -> list[str]:
    """Read Python-list CSV fields, including the dataset's missing commas."""
    raw = str(raw or "").strip()
    try:
        value = ast.literal_eval(re.sub(r"'\s+'", "', '", raw))
        if isinstance(value, (list, tuple)) and len(value) == 4:
            return [str(x).strip() for x in value]
    except (ValueError, SyntaxError):
        pass
    values = re.findall(r"'([^']*)'|\"([^\"]*)\"", raw)
    result = [(a or b).strip() for a, b in values]
    if len(result) == 4:
        return result
    return ["Option unavailable"] * 4


def load_questions() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    def load(name: str) -> list[dict[str, Any]]:
        path = UPLOAD_DIR / name
        if not path.exists():
            path = DATA / name
        if not path.exists():
            return []
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        return [{"id": row.get("id", str(i + 1)), "question": row.get("question", ""),
                 "options": parse_options(row.get("options", "")),
                 **({"answer": row.get("answer", "").upper()} if row.get("answer") else {})}
                for i, row in enumerate(rows)]
    return load("train.csv"), load("test.csv")


TRAIN, TEST = load_questions()
app = FastAPI(title="Bangla Physics Bench", version="1.0.0", description="Bengali physics MCQ practice and LLM evaluation demo")


class Prediction(BaseModel):
    question: str = Field(min_length=1, max_length=3000)
    options: list[str] = Field(min_length=4, max_length=4)


@app.get("/health")
def health():
    return {"status": "ok", "train_questions": len(TRAIN), "test_questions": len(TEST)}


@app.get("/api/stats")
def stats():
    counts = {letter: sum(q.get("answer") == letter for q in TRAIN) for letter in "ABCD"}
    return {"train_count": len(TRAIN), "test_count": len(TEST), "answer_distribution": counts,
            "reported_zero_shot_accuracy": 82, "mode": "demo-baseline"}


@app.get("/api/questions")
def questions(split: str = Query("train", pattern="^(train|test)$"), limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    rows = TRAIN if split == "train" else TEST
    return {"split": split, "total": len(rows), "items": rows[offset:offset + limit]}


@app.post("/api/upload")
async def upload_dataset(file: UploadFile = File(...), split: str = Query(..., pattern="^(train|test)$")):
    """Replace one dataset split with a validated CSV upload (stored for this container run)."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a .csv file")
    content = await file.read(10_000_001)
    if len(content) > 10_000_000:
        raise HTTPException(status_code=413, detail="CSV must be 10 MB or smaller")
    try:
        decoded = content.decode("utf-8-sig")
        reader = csv.DictReader(decoded.splitlines())
        required = {"id", "question", "options"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("CSV must include id, question, and options columns")
        if split == "train" and "answer" not in reader.fieldnames:
            raise ValueError("Training CSV must also include an answer column")
        rows = list(reader)
        if not rows:
            raise ValueError("CSV contains no question rows")
        parsed = []
        for row in rows:
            options = parse_options(row.get("options", ""))
            if options == ["Option unavailable"] * 4 or not row.get("question", "").strip():
                raise ValueError("Every row must have a question and four parseable options")
            answer = row.get("answer", "").strip().upper()
            if split == "train" and answer not in "ABCD":
                raise ValueError("Training answers must be A, B, C, or D")
            parsed.append({"id": row.get("id", str(len(parsed) + 1)), "question": row["question"].strip(),
                           "options": options, **({"answer": answer} if split == "train" else {})})
    except (UnicodeDecodeError, csv.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    with (UPLOAD_DIR / f"{split}.csv").open("w", encoding="utf-8", newline="") as saved:
        writer = csv.DictWriter(saved, fieldnames=["id", "question", "options"] + (["answer"] if split == "train" else []))
        writer.writeheader()
        for row in parsed:
            writer.writerow({**row, "options": repr(row["options"])})
    globals()["TRAIN" if split == "train" else "TEST"] = parsed
    return {"split": split, "uploaded": len(parsed), "message": "Dataset loaded for this running instance"}


@app.post("/api/predict")
def predict(payload: Prediction):
    # Deterministic baseline keeps the demo runnable without GPU/API credentials.
    # Set DEMO_ANSWER to A-D to exercise a controlled answer in presentations.
    answer = os.getenv("DEMO_ANSWER", "A").upper()
    if answer not in "ABCD":
        answer = "A"
    return {"answer": answer, "method": "demo-baseline", "explanation": "Demo mode returns a configurable baseline choice. Connect a local or hosted model to enable real inference."}


@app.get("/api/benchmark")
def benchmark(limit: int = Query(100, ge=1, le=1500)):
    # This reproduces a clearly labeled random-choice reference, not a model evaluation.
    n = min(limit, len(TRAIN))
    return {"sample_size": n, "accuracy": 25.0, "method": "uniform-random reference", "note": "Use the notebook workflow for actual LLM benchmark results."}


@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse((ROOT / "static" / "index.html").read_text(encoding="utf-8"))
