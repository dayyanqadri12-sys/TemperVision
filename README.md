# TamperVision

TamperVision is an FYP-level image-forensics web application. An authenticated
user uploads an image, FastAPI runs a PyTorch image classifier and pixel-level
localizer, and React displays the verdict, confidence, candidate edited area,
heatmap and downloadable PDF report.

This is an AI-assisted research prototype. Its output is not conclusive legal
or forensic proof.

## Working features

- React + Vite + Tailwind CSS interface
- Registration, login, JWT sessions and protected pages
- FastAPI + SQLAlchemy backend
- Local SQLite by default; PostgreSQL/Supabase supported through `.env`
- Authenticated JPG, PNG and WEBP uploads up to 10 MB
- Background classifier and heatmap inference
- Per-user analysis history and protected evidence files
- Real dashboard statistics
- Mask, heatmap and overlay generation
- Downloadable PDF analysis report
- Alembic database migrations
- Backend API tests and production frontend build

## Selected AI models

- Classifier: `classifier_multidataset_v3_forensic`
- Localizer: `segmenter_multidataset_v3_highres320`
- Classifier validation macro-F1: `0.6695`
- Classifier COVERAGE development macro-F1: `0.4950`
- Localizer validation Dice: `0.3549`
- Localizer COVERAGE development Dice: `0.2648`

The COVERAGE result demonstrates substantial cross-dataset domain shift. The
models are acceptable for an educational FYP demonstration, but not a
production forensic authority.

The current validation error analysis is stored under
`outputs/error_analysis/v3_validation/`. It identifies CASIAv1 authentic false
alarms and synthetic copy-move misses as the main classifier weaknesses. The
frozen v3 checkpoints remain the application baseline while the separate v4
experiment tests hard-example focal training.

## Start locally

Requirements: Python 3.11+, Node.js and npm.

```powershell
cd D:\TemperVision
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm install
cd ..
.\scripts\start_local.ps1
```

Open:

- Frontend: `http://127.0.0.1:5173`
- API documentation: `http://127.0.0.1:8000/docs`
- API health check: `http://127.0.0.1:8000/health`

If you prefer two visible terminals:

```powershell
# Terminal 1
cd D:\TemperVision
.\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000

# Terminal 2
cd D:\TemperVision\frontend
npm run dev
```

## Application flow

```text
Register/login
    -> React stores the JWT in sessionStorage
    -> UploadPage sends multipart image + Bearer token
    -> POST /analyses validates and stores the image
    -> FastAPI creates an analyses database row
    -> background task loads the selected PyTorch checkpoints
    -> classifier produces verdict and probability
    -> localizer produces mask, heatmap, overlay and edited percentage
    -> PDF report and result fields are saved
    -> ProcessingPage polls GET /analyses/{id}
    -> Results, Heatmap, Reports and Dashboard read real API data
```

## Important files

- `frontend/src/pages/UploadPage.jsx`: select and submit an image
- `frontend/src/services/analysisApi.js`: React-to-FastAPI requests
- `backend/app/routes/analyses.py`: upload, history, dashboard and asset routes
- `backend/app/analysis_service.py`: model loading, inference and PDF creation
- `backend/app/models.py`: users and analyses database tables
- `ai/models/forensic_efficientnet_classifier.py`: dual-stream classifier
- `ai/models/forensic_mobilenet_segmenter.py`: heatmap model
- `ai/training/`: loss, validation and balancing utilities
- `scripts/train_classifier.py`: classifier training loop
- `scripts/train_segmenter.py`: localizer training loop
- `ai/README.md`: complete experiment record and metrics
- `docs/AI_LEARNING_GUIDE.md`: beginner-friendly training explanation
- `docs/PROJECT_FLOW.md`: frontend/backend/database file flow
- `docs/MODEL_SELECTION.md`: evidence-backed v3 versus v4 deployment decision

## Database

Local mode uses `backend/tampervision.db`. The database contains:

- `users`: investigator profile and hashed password
- `analyses`: upload status, result metrics and generated file paths
- `alembic_version`: applied schema revision

To use Supabase/PostgreSQL, set `DATABASE_MODE=supabase` and a SQLAlchemy
`DATABASE_URL` in `.env`, then run the Alembic upgrade command.

## Verification

```powershell
cd D:\TemperVision
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
cd frontend
npm run build
```

The backend suite checks authentication, authorization, valid upload, invalid
image rejection, history and dashboard endpoints. A full real-model inference
test was also completed with all five protected artifacts verified.

## Large local files

The two selected application checkpoints and their threshold reports are
included so a fresh clone can run inference. Training datasets, experimental
checkpoints, uploads and generated outputs remain ignored because they are
large and may contain user images.
