"""
SentinelAI — Case Ingestion & Normalization Service.

Implements Ingestion & Normalization pipeline (architecture.md Section 5.1).
Converges audio, screenshot, complaint text, and transaction data into a unified Case record.
"""

import asyncio
import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from sentinel.config import get_settings
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.services.ocr import extract_text_from_image_with_status

logger = logging.getLogger("sentinel.case_service")
settings = get_settings()

ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
_UTR_KEYS = {"utr", "utr_number", "utr_no", "utr_id", "primary_utr"}


def _extract_primary_utr(transaction_data: Any) -> str | None:
    """Recursively extract the first non-empty UTR identifier from transaction_data."""
    if isinstance(transaction_data, dict):
        for key, val in transaction_data.items():
            if str(key).strip().lower() in _UTR_KEYS and val is not None:
                candidate = str(val).strip()
                if candidate and len(candidate) <= 64:
                    return candidate
        for val in transaction_data.values():
            nested = _extract_primary_utr(val)
            if nested:
                return nested
    elif isinstance(transaction_data, list):
        for item in transaction_data:
            nested = _extract_primary_utr(item)
            if nested:
                return nested
    return None


def _unlink_silent(path_str: str | None) -> None:
    if not path_str:
        return
    try:
        Path(path_str).unlink(missing_ok=True)
    except OSError:
        pass


async def ingest_or_merge_case(
    db: AsyncSession,
    complaint_text: str | None = None,
    transaction_data: str | dict[str, Any] | list[Any] | None = None,
    audio_file: UploadFile | None = None,
    screenshot_file: UploadFile | None = None,
) -> tuple[Case, bool, list[str]]:
    """
    Ingest submitted evidence, validate format, run OCR if screenshot is present,
    detect duplicates by audio_sha256 or primary_utr, and persist or merge the Case.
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
    audio_sha256: str | None = None
    screenshot_path_str: str | None = None
    ocr_text: str | None = None
    ocr_meta: dict[str, Any] | None = None

    # 1. Process audio file if present (streaming read + SHA-256)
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
            hasher = hashlib.sha256()
            total_bytes = 0
            with target_audio_path.open("wb") as out_file:
                while True:
                    chunk = await audio_file.read(65536)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    hasher.update(chunk)
                    out_file.write(chunk)
            if total_bytes == 0:
                target_audio_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Submitted audio file is empty.",
                )
            audio_sha256 = hasher.hexdigest()
            audio_path_str = str(target_audio_path)
            logger.info(f"Saved audio evidence for case {case_id}: {audio_filename}")
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 - unlink partial audio and return 500 on storage failure
            target_audio_path.unlink(missing_ok=True)
            logger.error(f"Failed to save audio file: {exc}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to store audio file evidence.",
            )

    # 2. Process screenshot file if present
    if screenshot_file and screenshot_file.filename:
        img_ext = Path(screenshot_file.filename).suffix.lower()
        if img_ext not in ALLOWED_IMAGE_EXTS:
            _unlink_silent(audio_path_str)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported screenshot format '{img_ext}'. Allowed formats: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}",
            )
        img_filename = f"{case_id}_screenshot{img_ext}"
        target_img_path = upload_dir / img_filename
        try:
            content = await screenshot_file.read()
            if len(content) == 0:
                _unlink_silent(audio_path_str)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Submitted screenshot file is empty.",
                )
            target_img_path.write_bytes(content)
            screenshot_path_str = str(target_img_path)
            logger.info(f"Saved screenshot evidence for case {case_id}: {img_filename}")

            # Run OCR extraction off the event loop
            ocr_text, ocr_meta = await asyncio.to_thread(
                extract_text_from_image_with_status, target_img_path
            )
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 - unlink partial files and return 500 on storage failure
            _unlink_silent(audio_path_str)
            target_img_path.unlink(missing_ok=True)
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
            _unlink_silent(audio_path_str)
            _unlink_silent(screenshot_path_str)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON format for transaction_data.",
            )
    elif isinstance(transaction_data, (dict, list)):
        parsed_transaction = transaction_data

    primary_utr = _extract_primary_utr(parsed_transaction)

    # 4. Integrate OCR text with complaint text if available
    final_complaint_text = complaint_text or ""
    if ocr_text:
        if final_complaint_text:
            final_complaint_text += f"\n\n[Extracted from screenshot]:\n{ocr_text}"
        else:
            final_complaint_text = f"[Extracted from screenshot]:\n{ocr_text}"

    # 4b. Duplicate evidence detection by audio_sha256 or primary_utr (PRD §18)
    dup_conditions = []
    if audio_sha256:
        dup_conditions.append(Case.audio_sha256 == audio_sha256)
    if primary_utr:
        dup_conditions.append(Case.primary_utr == primary_utr)

    existing: Case | None = None
    if dup_conditions:
        dup_stmt = (
            select(Case)
            .where(or_(*dup_conditions))
            .order_by(Case.submitted_at.asc())
            .limit(1)
        )
        existing = (await db.execute(dup_stmt)).scalar_one_or_none()

    if existing is not None:
        matched_by: list[str] = []
        if audio_sha256 and existing.audio_sha256 == audio_sha256:
            matched_by.append("audio_sha256")
        if primary_utr and existing.primary_utr == primary_utr:
            matched_by.append("primary_utr")

        merged_fields: list[str] = []
        meta: dict[str, Any] = dict(existing.pipeline_metadata or {})
        modules_meta: dict[str, Any] = dict(meta.get("modules") or {})

        if audio_path_str and not existing.audio_file_ref:
            existing.audio_file_ref = audio_path_str
            existing.audio_sha256 = audio_sha256
            merged_fields.append("audio_file_ref")
        elif audio_path_str:
            _unlink_silent(audio_path_str)

        screenshot_merged = False
        if screenshot_path_str and not existing.screenshot_file_ref:
            existing.screenshot_file_ref = screenshot_path_str
            merged_fields.append("screenshot_file_ref")
            screenshot_merged = True
            if ocr_meta is not None:
                modules_meta["ocr"] = ocr_meta
                meta["modules"] = modules_meta
                if ocr_meta.get("status") == "failed":
                    meta["partial_analysis"] = True
                    meta["degraded"] = True
        elif screenshot_path_str:
            _unlink_silent(screenshot_path_str)

        if not (existing.complaint_text and existing.complaint_text.strip()) and final_complaint_text.strip():
            existing.complaint_text = final_complaint_text
            merged_fields.append("complaint_text")
        elif screenshot_merged and ocr_text and ocr_text not in (existing.complaint_text or ""):
            existing.complaint_text = (
                f"{existing.complaint_text}\n\n[Extracted from screenshot]:\n{ocr_text}"
            )
            merged_fields.append("complaint_text")

        has_existing_tx = bool(existing.transaction_data)
        if parsed_transaction is not None and not has_existing_tx:
            existing.transaction_data = parsed_transaction
            if primary_utr:
                existing.primary_utr = primary_utr
            merged_fields.append("transaction_data")

        merge_log = list(meta.get("merge_log") or [])
        merge_log.append(
            {
                "merged_at": datetime.now(timezone.utc).isoformat(),
                "matched_by": matched_by,
                "merged_fields": merged_fields,
            }
        )
        meta["merge_log"] = merge_log
        existing.pipeline_metadata = meta

        await db.commit()
        await db.refresh(existing)

        if merged_fields:
            from sentinel.services.analysis_service import analyze_case

            existing = await analyze_case(existing.id, db)

        logger.info(
            "Duplicate submission merged into case %s (matched_by=%s, merged_fields=%s)",
            existing.id,
            matched_by,
            merged_fields,
        )
        return existing, True, merged_fields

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
        audio_sha256=audio_sha256,
        screenshot_file_ref=screenshot_path_str,
        transcript=None,  # Populated by Voice Intelligence
        complaint_text=final_complaint_text if final_complaint_text else None,
        transaction_data=parsed_transaction,
        primary_utr=primary_utr,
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
    return new_case, False, []


async def ingest_case(
    db: AsyncSession,
    complaint_text: str | None = None,
    transaction_data: str | dict[str, Any] | list[Any] | None = None,
    audio_file: UploadFile | None = None,
    screenshot_file: UploadFile | None = None,
) -> Case:
    """Ingest evidence into SentinelAI and return the resulting Case."""
    case, _, _ = await ingest_or_merge_case(
        db=db,
        complaint_text=complaint_text,
        transaction_data=transaction_data,
        audio_file=audio_file,
        screenshot_file=screenshot_file,
    )
    return case


from sqlalchemy import case as sa_case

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
    count_query = select(func.count()).select_from(Case)
    if status_filter:
        count_query = count_query.where(Case.status == status_filter)
    total = int((await db.execute(count_query)).scalar_one() or 0)

    return cases, total


async def get_case_by_id(db: AsyncSession, case_id: uuid.UUID) -> Case | None:
    """Retrieve a single case by ID with linked entities and analyst actions."""
    query = (
        select(Case)
        .where(Case.id == case_id)
        .execution_options(populate_existing=True)
        .options(
            selectinload(Case.entity_links).selectinload(CaseEntityLink.entity),
            selectinload(Case.analyst_actions).selectinload(AnalystAction.analyst),
        )
    )
    result = await db.execute(query)
    return result.scalar_one_or_none()
