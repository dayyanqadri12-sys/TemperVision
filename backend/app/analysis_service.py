"""Run TamperVision inference and persist generated evidence artifacts."""

from __future__ import annotations

import textwrap
import threading
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ai.inference import TamperLocalizer, TamperVisionEnsemble

from .config import ANALYSIS_OUTPUT_ROOT, PROJECT_ROOT
from .database import SessionLocal
from .models import Analysis


CLASSIFIER_REPORT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "classifier_multidataset_v3_forensic"
    / "ensemble_compatible_report.json"
)
LOCALIZER_REPORT_CANDIDATES = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "segmenter_multidataset_v3_highres320"
    / "threshold_analysis.json",
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "segmenter_multidataset_v2"
    / "threshold_analysis.json",
)


class ModelRuntime:
    """Lazily load the selected models once and serialize CPU inference."""

    def __init__(self) -> None:
        self.classifier: TamperVisionEnsemble | None = None
        self.localizer: TamperLocalizer | None = None
        self.localizer_report: Path | None = None
        self.lock = threading.Lock()

    def selected_localizer_report(self) -> Path:
        for candidate in LOCALIZER_REPORT_CANDIDATES:
            if candidate.is_file():
                return candidate
        raise FileNotFoundError("No trained heatmap threshold report is available")

    def load(self) -> tuple[TamperVisionEnsemble, TamperLocalizer]:
        if not CLASSIFIER_REPORT.is_file():
            raise FileNotFoundError("The trained classifier report is unavailable")
        selected_localizer = self.selected_localizer_report()
        if self.classifier is None:
            self.classifier = TamperVisionEnsemble(CLASSIFIER_REPORT, device="cpu")
        if self.localizer is None or self.localizer_report != selected_localizer:
            self.localizer = TamperLocalizer(selected_localizer, device="cpu")
            self.localizer_report = selected_localizer
        return self.classifier, self.localizer


runtime = ModelRuntime()


def create_pdf_report(analysis: Analysis, path: Path) -> None:
    """Create a dependency-free, readable one-page PDF using Pillow."""

    page = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default()
    blue = (37, 99, 235)
    dark = (15, 23, 42)
    muted = (71, 85, 105)
    draw.rectangle((0, 0, 1240, 150), fill=(246, 248, 252))
    draw.text((70, 55), "TAMPERVISION - IMAGE FORENSIC REPORT", fill=blue, font=font)
    lines = [
        ("Analysis ID", analysis.id),
        ("File", analysis.original_filename),
        ("Verdict", (analysis.verdict or "unknown").upper()),
        ("Confidence", f"{(analysis.confidence or 0.0) * 100:.2f}%"),
        (
            "Manipulated probability",
            f"{(analysis.manipulated_probability or 0.0) * 100:.2f}%",
        ),
        ("Estimated edited area", f"{(analysis.edited_percent or 0.0):.2f}%"),
        ("Completed", analysis.completed_at.isoformat() if analysis.completed_at else ""),
    ]
    y = 220
    for label, value in lines:
        draw.text((80, y), label.upper(), fill=muted, font=font)
        draw.text((360, y), value, fill=dark, font=font)
        draw.line((80, y + 35, 1160, y + 35), fill=(226, 232, 240), width=1)
        y += 75
    note = (
        "Interpretation: The classifier provides an image-level prediction. "
        "The heatmap marks candidate suspicious pixels and is supporting evidence, "
        "not proof of manipulation. Results must be reviewed by a human and must "
        "not be treated as a sole legal or forensic conclusion."
    )
    draw.text((80, y + 30), "IMPORTANT LIMITATION", fill=blue, font=font)
    for line in textwrap.wrap(note, width=105):
        y += 35
        draw.text((80, y + 30), line, fill=dark, font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    page.save(path, "PDF", resolution=150.0)


def run_analysis(analysis_id: str) -> None:
    """Background task that classifies, localizes, and records one image."""

    database = SessionLocal()
    try:
        analysis = database.get(Analysis, analysis_id)
        if analysis is None:
            return
        analysis.status = "processing"
        analysis.error_message = None
        database.commit()

        output_directory = ANALYSIS_OUTPUT_ROOT / analysis.id
        with runtime.lock:
            classifier, localizer = runtime.load()
            classification = classifier.predict(analysis.image_path)
            localization = localizer.predict(analysis.image_path, output_directory)

        analysis.verdict = classification["label_name"]
        analysis.manipulated_probability = classification[
            "probability_manipulated"
        ]
        analysis.confidence = max(
            classification["probability_manipulated"],
            classification["probability_authentic"],
        )
        analysis.classifier_threshold = classification["threshold"]
        analysis.edited_percent = localization["edited_percent"]
        analysis.localizer_threshold = localization["threshold"]
        analysis.mask_path = localization["mask_path"]
        analysis.heatmap_path = localization["heatmap_path"]
        analysis.overlay_path = localization["overlay_path"]
        analysis.completed_at = datetime.now(timezone.utc)
        analysis.status = "completed"
        report_path = output_directory / "tampervision_report.pdf"
        analysis.report_path = str(report_path)
        create_pdf_report(analysis, report_path)
        database.commit()
    except Exception as error:  # Background tasks must persist readable failure state.
        database.rollback()
        analysis = database.get(Analysis, analysis_id)
        if analysis is not None:
            analysis.status = "failed"
            analysis.error_message = str(error)[:2000]
            analysis.completed_at = datetime.now(timezone.utc)
            database.commit()
    finally:
        database.close()
