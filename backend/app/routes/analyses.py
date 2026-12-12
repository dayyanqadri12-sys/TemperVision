"""Authenticated image-analysis endpoints."""

from __future__ import annotations

import shutil
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..analysis_service import run_analysis
from ..config import ANALYSIS_OUTPUT_ROOT, MAX_UPLOAD_BYTES, UPLOAD_ROOT
from ..database import get_db
from ..models import Analysis, User
from ..schemas import AnalysisResponse, DashboardResponse
from .auth import get_current_user


router = APIRouter(prefix="/analyses", tags=["analyses"])
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
ALLOWED_SUFFIXES = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


def serialize_analysis(analysis: Analysis) -> AnalysisResponse:
    base = f"/analyses/{analysis.id}/assets"
    completed = analysis.status == "completed"
    return AnalysisResponse(
        id=analysis.id,
        original_filename=analysis.original_filename,
        content_type=analysis.content_type,
        file_size=analysis.file_size,
        status=analysis.status,
        verdict=analysis.verdict,
        manipulated_probability=analysis.manipulated_probability,
        confidence=analysis.confidence,
        edited_percent=analysis.edited_percent,
        error_message=analysis.error_message,
        created_at=analysis.created_at,
        completed_at=analysis.completed_at,
        original_url=f"{base}/original",
        mask_url=f"{base}/mask" if completed and analysis.mask_path else None,
        heatmap_url=f"{base}/heatmap" if completed and analysis.heatmap_path else None,
        overlay_url=f"{base}/overlay" if completed and analysis.overlay_path else None,
        report_url=f"{base}/report" if completed and analysis.report_path else None,
    )


def owned_analysis(analysis_id: str, user: User, database: Session) -> Analysis:
    analysis = database.get(Analysis, analysis_id)
    if analysis is None or analysis.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    return analysis


@router.post("", response_model=AnalysisResponse, status_code=status.HTTP_202_ACCEPTED)
def create_analysis(
    background_tasks: BackgroundTasks,
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> AnalysisResponse:
    original_name = Path(image.filename or "image").name[:255]
    temporary_directory = UPLOAD_ROOT / str(current_user.id)
    temporary_directory.mkdir(parents=True, exist_ok=True)
    temporary_path = temporary_directory / f"{uuid4().hex}.upload"
    size = 0
    try:
        with temporary_path.open("wb") as output:
            while chunk := image.file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="The image exceeds the 10 MB upload limit.",
                    )
                output.write(chunk)
        try:
            with Image.open(temporary_path) as candidate:
                image_format = candidate.format
                candidate.verify()
            if image_format not in ALLOWED_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                    detail="Only JPG, PNG and WEBP images are supported.",
                )
        except (UnidentifiedImageError, OSError) as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="The uploaded file is not a valid image.",
            ) from error

        analysis_id = str(uuid4())
        final_path = temporary_directory / f"{analysis_id}{ALLOWED_SUFFIXES[image_format]}"
        temporary_path.replace(final_path)
        analysis = Analysis(
            id=analysis_id,
            user_id=current_user.id,
            original_filename=original_name,
            content_type=image.content_type or "application/octet-stream",
            file_size=size,
            image_path=str(final_path),
            status="queued",
        )
        database.add(analysis)
        database.commit()
        database.refresh(analysis)
        background_tasks.add_task(run_analysis, analysis.id)
        return serialize_analysis(analysis)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


@router.get("", response_model=list[AnalysisResponse])
def list_analyses(
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> list[AnalysisResponse]:
    analyses = database.scalars(
        select(Analysis)
        .where(Analysis.user_id == current_user.id)
        .order_by(Analysis.created_at.desc())
        .limit(100)
    ).all()
    return [serialize_analysis(analysis) for analysis in analyses]


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard_summary(
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> DashboardResponse:
    analyses = database.scalars(
        select(Analysis)
        .where(Analysis.user_id == current_user.id)
        .order_by(Analysis.created_at.desc())
    ).all()
    completed = [analysis for analysis in analyses if analysis.status == "completed"]
    confidence_values = [
        analysis.confidence for analysis in completed if analysis.confidence is not None
    ]
    today = datetime.now(timezone.utc).date()
    date_counts: dict[str, dict[str, int]] = defaultdict(
        lambda: {"authentic": 0, "manipulated": 0}
    )
    for analysis in completed:
        date_key = analysis.created_at.date().isoformat()
        if analysis.verdict in {"authentic", "manipulated"}:
            date_counts[date_key][analysis.verdict] += 1
    trends = []
    for offset in range(6, -1, -1):
        date_key = (today - timedelta(days=offset)).isoformat()
        trends.append({"date": date_key, **date_counts[date_key]})
    return DashboardResponse(
        total_analyses=len(analyses),
        manipulated_found=sum(a.verdict == "manipulated" for a in completed),
        authentic_found=sum(a.verdict == "authentic" for a in completed),
        reports_generated=sum(bool(a.report_path) for a in completed),
        average_confidence=(
            sum(confidence_values) / len(confidence_values)
            if confidence_values
            else None
        ),
        processing=sum(a.status in {"queued", "processing"} for a in analyses),
        failed=sum(a.status == "failed" for a in analyses),
        trends=trends,
        recent=[serialize_analysis(a) for a in analyses[:5]],
    )


@router.get("/{analysis_id}", response_model=AnalysisResponse)
def read_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> AnalysisResponse:
    return serialize_analysis(owned_analysis(analysis_id, current_user, database))


@router.get("/{analysis_id}/assets/{asset_name}")
def read_asset(
    analysis_id: str,
    asset_name: str,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> FileResponse:
    analysis = owned_analysis(analysis_id, current_user, database)
    asset_paths = {
        "original": analysis.image_path,
        "mask": analysis.mask_path,
        "heatmap": analysis.heatmap_path,
        "overlay": analysis.overlay_path,
        "report": analysis.report_path,
    }
    path_value = asset_paths.get(asset_name)
    if not path_value:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
    path = Path(path_value).resolve()
    allowed_roots = (UPLOAD_ROOT.resolve(), ANALYSIS_OUTPUT_ROOT.resolve())
    if not any(path.is_relative_to(root) for root in allowed_roots) or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
    media_type = "application/pdf" if asset_name == "report" else None
    filename = (
        f"TamperVision-{analysis.id}.pdf"
        if asset_name == "report"
        else path.name
    )
    return FileResponse(path, media_type=media_type, filename=filename)


@router.delete("/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> None:
    analysis = owned_analysis(analysis_id, current_user, database)
    image_path = Path(analysis.image_path)
    output_directory = ANALYSIS_OUTPUT_ROOT / analysis.id
    database.delete(analysis)
    database.commit()
    image_path.unlink(missing_ok=True)
    if output_directory.is_dir():
        shutil.rmtree(output_directory)
