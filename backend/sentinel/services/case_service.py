"""
SentinelAI — Case Ingestion & Normalization Service.

Implements Ingestion & Normalization pipeline (architecture.md Section 5.1).
Converges audio, screenshot, complaint text, and transaction data into a unified Case record.
"""

import json
import logging
import uuid
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from sentinel.config import get_settings
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.entity import Entity
from sentinel.services.ocr import extract_text_from_image_with_status

logger = logging.getLogger("sentinel.case_service")
settings = get_settings()

ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


async def ingest_case(
    db: AsyncSession,
    complaint_text: str | None = None,
    transaction_data: str | dict[str, Any] | list[Any] | None = None,
    audio_file: UploadFile | None = None,
    screenshot_file: UploadFile | None = None,
) -> Case:
    """
    Ingest submitted evidence, validate format, run OCR if screenshot is present,
    and save unified Case record.
    """
    # Validate that at least one form of evidence is provided
    if not any([complaint_text, transaction_data, audio_file, screenshot_file]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one evidence item (complaint text, transaction, audio, or screenshot) must be provided.",
        )

    case_id = uuid.uuid4()
    upload_dir = settings.upload_path
    audio_path_str: str | None = None
    screenshot_path_str: str | None = None
    ocr_text: str | None = None
    ocr_meta: dict[str, Any] | None = None

    # 1. Process audio file if present
    if audio_file and audio_file.filename:
        audio_ext = Path(audio_file.filename).suffix.lower()
        if audio_ext not in ALLOWED_AUDIO_EXTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported audio format '{audio_ext}'. Allowed formats: {', '.join(sorted(ALLOWED_AUDIO_EXTS))}",
            )
        audio_filename = f"{case_id}_audio{audio_ext}"
        target_audio_path = upload_dir / audio_filename
        try:
            content = await audio_file.read()
            if len(content) == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Submitted audio file is empty.",
                )
            target_audio_path.write_bytes(content)
            audio_path_str = str(target_audio_path)
            logger.info(f"Saved audio evidence for case {case_id}: {audio_filename}")
        except HTTPException:
            raise
        except Exception as exc:
            logger.error(f"Failed to save audio file: {exc}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to store audio file evidence.",
            )

    # 2. Process screenshot file if present
    if screenshot_file and screenshot_file.filename:
        img_ext = Path(screenshot_file.filename).suffix.lower()
        if img_ext not in ALLOWED_IMAGE_EXTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported screenshot format '{img_ext}'. Allowed formats: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}",
            )
        img_filename = f"{case_id}_screenshot{img_ext}"
        target_img_path = upload_dir / img_filename
        try:
            content = await screenshot_file.read()
            if len(content) == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Submitted screenshot file is empty.",
                )
            target_img_path.write_bytes(content)
            screenshot_path_str = str(target_img_path)
            logger.info(f"Saved screenshot evidence for case {case_id}: {img_filename}")

            # Run OCR extraction
            ocr_text, ocr_meta = extract_text_from_image_with_status(target_img_path)
        except HTTPException:
            raise
        except Exception as exc:
            logger.error(f"Failed to save screenshot file: {exc}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to store screenshot evidence.",
            )

    # 3. Parse transaction data if string
    parsed_transaction: dict[str, Any] | list[Any] | None = None
    if isinstance(transaction_data, str) and transaction_data.strip():
        try:
            parsed_transaction = json.loads(transaction_data)
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON format for transaction_data.",
            )
    elif isinstance(transaction_data, (dict, list)):
        parsed_transaction = transaction_data

    # 4. Integrate OCR text with complaint text if available
    final_complaint_text = complaint_text or ""
    if ocr_text:
        if final_complaint_text:
            final_complaint_text += f"\n\n[Extracted from screenshot]:\n{ocr_text}"
        else:
            final_complaint_text = f"[Extracted from screenshot]:\n{ocr_text}"

    initial_pipeline_meta: dict[str, Any] = {}
    if ocr_meta is not None:
        ocr_failed = ocr_meta.get("status") == "failed"
        initial_pipeline_meta = {
            "modules": {"ocr": ocr_meta},
            "partial_analysis": ocr_failed,
            "degraded": ocr_failed,
        }

    # 5. Construct Case model
    new_case = Case(
        id=case_id,
        status="submitted",
        audio_file_ref=audio_path_str,
        screenshot_file_ref=screenshot_path_str,
        transcript=None,  # Populated by Voice Intelligence
        complaint_text=final_complaint_text if final_complaint_text else None,
        transaction_data=parsed_transaction,
        signals=[],
        risk_score=None,
        priority_tier=None,
        explanation=None,
        pipeline_metadata=initial_pipeline_meta,
        cluster_id=None,
    )

    db.add(new_case)
    await db.commit()
    await db.refresh(new_case)

    logger.info(f"Case {new_case.id} created with status '{new_case.status}'.")
    return new_case


from sqlalchemy import case as sa_case, desc, select
from sentinel.models.analyst_action import AnalystAction


async def list_cases(
    db: AsyncSession,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Case], int]:
    """
    List cases sorted strictly by priority tier, then risk score, then date (FR-018).
    Priority order: HIGH -> MEDIUM -> LOW -> unanalyzed/null.
    """
    query = select(Case)
    if status_filter:
        query = query.where(Case.status == status_filter)

    # Order by priority tier first (FR-018), then risk_score desc, then submitted_at desc
    priority_rank = sa_case(
        (Case.priority_tier == "HIGH", 1),
        (Case.priority_tier == "MEDIUM", 2),
        (Case.priority_tier == "LOW", 3),
        else_=4,
    )
    query = query.order_by(
        priority_rank.asc(),
        desc(Case.risk_score).nullslast(),
        desc(Case.submitted_at),
    )

    result = await db.execute(query.limit(limit).offset(offset))
    cases = list(result.scalars().all())

    # Count total
    count_query = select(Case)
    if status_filter:
        count_query = count_query.where(Case.status == status_filter)
    count_result = await db.execute(count_query)
    total = len(list(count_result.scalars().all()))

    return cases, total


async def get_case_by_id(db: AsyncSession, case_id: uuid.UUID) -> Case | None:
    """Retrieve a single case by ID with linked entities and analyst actions."""
    query = (
        select(Case)
        .where(Case.id == case_id)
        .options(
            selectinload(Case.entity_links).selectinload(CaseEntityLink.entity),
            selectinload(Case.analyst_actions).selectinload(AnalystAction.analyst),
        )
    )
    result = await db.execute(query)
    return result.scalar_one_or_none()
