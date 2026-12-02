"""
Demo Scenarios Seeder API endpoint (PRD Section 24, Section 25).

Provides a single-click / automated endpoint to seed realistic scenarios:
- Planted multi-case fraud ring (Digital arrest & customs parcel scams sharing phone & UPI)
- Control / benign case for false-positive validation
Automatically runs 4-stage intelligence pipeline on all seeded cases.
"""

import json
import uuid
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.api.auth import get_current_analyst
from sentinel.config import get_settings
from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.models.case import Case
from sentinel.services.analysis_service import analyze_case
from sentinel.services.case_service import ingest_case
from sentinel.services.dataset_loader import get_available_batches, import_batch_cases

logger = logging.getLogger("sentinel.demo")
router = APIRouter()


def require_demo_enabled() -> None:
    """Return 404 when demo/seeding endpoints are disabled by configuration."""
    if not get_settings().enable_demo_endpoints:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demo endpoints are disabled.",
        )

DEMO_SCENARIOS = [
    {
        "title": "Mumbai Digital Arrest Syndicate",
        "complaint_text": (
            "Victim was placed under digital arrest on a Skype video call by persons dressed in Mumbai Police uniform "
            "and claiming to be CBI special crime officers. They stated an active arrest warrant was issued for illegal narcotics "
            "seized at the international airport. Victim was coerced into transferring ₹2,50,000 to clear their name."
        ),
        "transaction_data": {
            "amount": 250000,
            "upi_id": "syndicate.mule99@okhdfcbank",
            "phone": "9810011223",
            "bank": "HDFC Bank",
            "beneficiary": "Cyber Crime Clearing Cell",
        },
    },
    {
        "title": "Delhi Impersonator (Shared Phone)",
        "complaint_text": (
            "Caller impersonating Delhi Police Inspector contacted the victim from mobile number +91-9810011223. "
            "Stated immediate digital arrest warrant would be executed unless a ₹1,80,000 security deposit was transferred."
        ),
        "transaction_data": {
            "amount": 180000,
            "phone": "9810011223",
            "bank": "State Bank of India",
        },
    },
    {
        "title": "Customs Courier Parcel Scam (Shared UPI)",
        "complaint_text": (
            "Complainant was informed that a FedEx international courier parcel addressed to them contained prohibited goods. "
            "Perpetrator demanded a penalty clearance fee of ₹1,00,000 directed to syndicate.mule99@okhdfcbank."
        ),
        "transaction_data": {
            "amount": 100000,
            "upi_id": "syndicate.mule99@okhdfcbank",
            "beneficiary": "Customs Escrow Portal",
        },
    },
    {
        "title": "Legitimate Routine Inquiry (Control)",
        "complaint_text": (
            "Customer reached out to customer care regarding a routine monthly bank statement and requested an in-person "
            "branch visit to update their KYC residential address."
        ),
        "transaction_data": {
            "amount": 0,
            "bank": "HDFC Bank",
        },
    },
]


@router.post("/seed", status_code=status.HTTP_201_CREATED)
async def seed_demo_scenarios(
    current_analyst: Analyst = Depends(get_current_analyst),
    _: None = Depends(require_demo_enabled),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Seed realistic demonstration scenarios and run intelligence pipelines.
    Creates 3 connected syndicate cases forming a Louvain community cluster and 1 benign control case.
    """
    seeded_cases = []

    for item in DEMO_SCENARIOS:
        case = await ingest_case(
            db=db,
            complaint_text=item["complaint_text"],
            transaction_data=item["transaction_data"],
            audio_file=None,
            screenshot_file=None,
        )

        # Run intelligence analysis
        analyzed_case = await analyze_case(case.id, db)
        seeded_cases.append({
            "id": str(analyzed_case.id),
            "title": item["title"],
            "risk_score": analyzed_case.risk_score,
            "priority_tier": analyzed_case.priority_tier,
            "cluster_id": str(analyzed_case.cluster_id) if analyzed_case.cluster_id else None,
            "signals_count": len(analyzed_case.signals or []),
        })

    logger.info(f"Seeded {len(seeded_cases)} demo scenario cases with full intelligence analysis.")

    return {
        "message": "Successfully seeded realistic demo cases with full intelligence analysis.",
        "cases": seeded_cases,
    }


@router.get("/batches")
async def list_dataset_batches(
    current_analyst: Analyst = Depends(get_current_analyst),
    _: None = Depends(require_demo_enabled),
) -> dict:
    """
    List all 12 synthetic dataset batches available in sentinelai_dataset/ folder.
    """
    batches = get_available_batches()
    return {
        "total_batches": len(batches),
        "batches": batches,
    }


@router.post("/seed-batch", status_code=status.HTTP_201_CREATED)
async def seed_dataset_batch(
    batch: int = 1,
    limit: int = 20,
    run_pipeline: bool = True,
    current_analyst: Analyst = Depends(get_current_analyst),
    _: None = Depends(require_demo_enabled),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Import synthetic evaluation cases from a specific dataset batch (1-12)
    and execute the full 4-stage intelligence pipeline on them.
    """
    summary = await import_batch_cases(
        db=db,
        batch_num=batch,
        limit=limit,
        run_pipeline=run_pipeline,
    )
    return summary

