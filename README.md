# Bangla Physics Bench

An interactive demo for exploring Bengali physics MCQs and the LLM evaluation workflow in the accompanying research notebook. The competition dataset contains 1,500 labeled training questions and 200 unlabeled test questions. The checked-in notebook runs Qwen3-14B inference on the 200 test questions; it does not train on or evaluate predictions over the 1,500 training questions.

## Demo


url - https://bangla-physics-mcq-challenge.onrender.com/

The web app provides a Bengali question playground, dataset statistics, answer distribution, API documentation, and a transparent prediction endpoint. The default prediction endpoint is a deterministic **demo baseline** so the app runs without a GPU or paid API credential. It does not run Qwen3 and should not be represented as a model evaluation. The team reports an 82% Kaggle score for its zero-shot submission; this score is externally evaluated and is not calculated by the notebook or web app.

## Run locally

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```

Open <http://localhost:8000>. Interactive API docs are at <http://localhost:8000/docs>.

## Run with Docker

```bash
docker compose up --build
```

Open <http://localhost:8000>. Set `DEMO_ANSWER=B` (A, B, C, or D) in the environment to change the predictable demonstration choice.

## API

| Route | Purpose |
|---|---|
| `GET /health` | Container health check and dataset counts |
| `GET /api/stats` | Training/test counts and training answer distribution |
| `GET /api/questions?split=train&limit=20&offset=0` | Paginated dataset questions; split is `train` or `test` |
| `POST /api/predict` | Demo prediction for a question and four options |
| `POST /api/upload?split=train` | Upload validated training CSV (multipart field `file`) |
| `POST /api/upload?split=test` | Upload validated test CSV (multipart field `file`) |
| `GET /api/benchmark?limit=100` | Labeled 25% uniform-random reference, not an LLM result |
| `GET /docs` | Interactive OpenAPI documentation |

Example request:

```json
{"question":"একটি উদাহরণ প্রশ্ন","options":["প্রথম","দ্বিতীয়","তৃতীয়","চতুর্থ"]}
```

Dataset CSVs are included in `Data/` and copied into the container image. If they are missing from a checkout, the API still starts with empty question lists and accepts replacement files through `/docs` → `POST /api/upload`. Uploads must use the original columns (`id,question,options,answer` for train; `id,question,options` for test). Uploads in Docker Compose are persisted in its `dataset` volume. For GitHub, ensure both CSV files are committed: `git add Data/train.csv Data/test.csv`.

## CI/CD

- `.github/workflows/ci.yml` validates API behavior and the expected dataset dimensions on pushes and pull requests, then builds the Docker image.
- `.github/workflows/publish.yml` builds and publishes `ghcr.io/<owner>/<repository>` on pushes to `main` and version tags. It uses GitHub's automatically provided `GITHUB_TOKEN`; enable Actions and package publishing in the repository settings.

To deploy the published image on a VPS or container platform:

```bash
docker run -d --name bangla-physics-bench --restart unless-stopped -p 8000:8000 ghcr.io/OWNER/REPOSITORY:main
```


## Research notebook

`Bangla Physics MCQ Challenge.ipynb` contains the Qwen3-14B, 4-bit Unsloth inference workflow and prompt/decoding logic. It expects the competition CSV files and GPU environment referenced in its cells. The interactive app reuses the checked-in `Data/train.csv` and `Data/test.csv`, including its robust parsing of malformed option strings. The test split has no local answer labels. The notebook exports `submission.csv` for external scoring and `detailed_predictions.csv` for inspection; it does not calculate test accuracy. It configures LoRA adapters but includes no adapter-training loop.

## Architecture

```text
Browser → FastAPI → CSV dataset
                  ├─ /api/questions
                  ├─ /api/stats
                  └─ /api/predict (demo baseline)
GitHub Actions → validation → Docker build → GHCR publish
```

## Results and evidence

- **Team-reported Kaggle score:** 82% for the zero-shot submission on the competition's 200-question test split. This is an externally reported result, not a locally reproduced accuracy measurement.
- **Reproducible scope:** the checked-in notebook prepares test prompts, runs inference, extracts A-D answers, and exports submission files. Test labels and an exported Kaggle scoring record are not included, so the score cannot be independently verified from this repository alone.
- **Parsing:** the notebook includes regex-based option repair and answer extraction. No before/after parsing-error measurement is included; no numerical parsing-improvement claim is made.
- **Web demo:** the prediction endpoint returns a deterministic baseline, not Qwen3 inference or the Kaggle submission results.

## Team

**Agents_1223: Arpita Mallik and Faozia Fariha (CUET).** This is a two-person team project. We developed the competition submission workflow; this repository does not assign individual ownership of its components.
