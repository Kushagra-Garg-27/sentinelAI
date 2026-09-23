"""
SentinelAI — Fraud Pattern Fingerprint Engine.

Computes a high-dimensional behavioral feature vector and Modus Operandi (MO)
fingerprint for cybercrime cases, enabling cross-case behavioral similarity detection
and syndicate profiling even in the absence of shared identifiers (phone/UPI/account).
"""

import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case


AXIS_DEFINITIONS = [
    {
        "key": "coercion_intensity",
        "label": "Coercion Intensity",
        "description": "Severity of psychological duress, threats of prosecution, arrest, or exposure.",
    },
    {
        "key": "authority_spoofing",
        "label": "Authority Spoofing",
        "description": "Sophistication of impersonating law enforcement, judiciary, regulators, or couriers.",
    },
    {
        "key": "financial_velocity",
        "label": "Financial Velocity",
        "description": "Rapidity and urgency demanded for fund transfer (immediate panic vs paced deposit).",
    },
    {
        "key": "technical_sophistication",
        "label": "Technical Sophistication",
        "description": "Use of VoIP spoofing, fake APKs, counterfeit portals, and forged digital documents.",
    },
    {
        "key": "network_dispersion",
        "label": "Network Dispersion",
        "description": "Volume of interconnected mule accounts, multi-state SIMs, and cross-border routing.",
    },
    {
        "key": "victim_isolation",
        "label": "Victim Isolation",
        "description": "Tactics enforcing complete secrecy, video confinement, and preventing third-party counsel.",
    },
]


def extract_behavioral_vector(case: Case) -> dict[str, int]:
    """
    Extract a normalized 6-axis behavioral feature vector (scores 0-100)
    for a case based on its signals, typology, entities, and evidence text.
    """
    text = ((case.complaint_text or "") + " " + (case.transcript or "")).lower()
    signals = list(case.signals or [])
    sig_types = {s.get("type") for s in signals if isinstance(s, dict)}

    # Base axes
    coercion = 20
    authority = 10
    velocity = 30
    tech = 20
    network = 25
    isolation = 10

    # 1. Inspect signals
    for s in signals:
        if not isinstance(s, dict):
            continue
        stype = s.get("type", "")
        conf = float(s.get("confidence", 0.8))
        if stype == "authority_impersonation":
            authority = max(authority, int(conf * 95))
            coercion = max(coercion, int(conf * 75))
        elif stype == "urgency_fear":
            velocity = max(velocity, int(conf * 90))
            coercion = max(coercion, int(conf * 85))
        elif stype == "watchlist_match":
            network = max(network, 85)
        elif stype == "entity_link":
            network = max(network, 75)

    # 2. Inspect typology
    typology = "other_fraud"
    for s in signals:
        if isinstance(s, dict) and s.get("type") == "typology":
            typology = str((s.get("metadata") or {}).get("typology_label") or "").lower()
            break

    if typology == "digital_arrest":
        authority = max(authority, 90)
        coercion = max(coercion, 92)
        isolation = max(isolation, 95)
        velocity = max(velocity, 88)
        tech = max(tech, 70)
    elif typology == "customs_courier_scam":
        authority = max(authority, 75)
        coercion = max(coercion, 65)
        velocity = max(velocity, 70)
        tech = max(tech, 65)
    elif typology == "investment_sebi_fraud":
        authority = max(authority, 60)
        coercion = max(coercion, 30)
        velocity = max(velocity, 50)
        tech = max(tech, 85)
        network = max(network, 90)
        isolation = max(isolation, 40)
    elif typology == "sextortion":
        coercion = max(coercion, 95)
        isolation = max(isolation, 85)
        velocity = max(velocity, 92)
        authority = max(authority, 35)
        tech = max(tech, 60)
    elif typology == "job_fraud":
        coercion = max(coercion, 25)
        velocity = max(velocity, 65)
        tech = max(tech, 55)
        network = max(network, 75)
    elif typology == "legitimate":
        coercion = min(coercion, 10)
        authority = min(authority, 5)
        velocity = min(velocity, 15)
        tech = min(tech, 10)
        network = min(network, 10)
        isolation = min(isolation, 5)

    # 3. Inspect text cues
    if any(k in text for k in ["skype", "video call", "camera on", "closed room", "don't disconnect"]):
        isolation = max(isolation, 90)
    if any(k in text for k in ["arrest warrant", "cbi", "supreme court", "narcotics bureau", "ips"]):
        authority = max(authority, 88)
    if any(k in text for k in ["immediate", "2 hours", "within 30 minutes", "urgent transfer"]):
        velocity = max(velocity, 85)
    if any(k in text for k in ["telegram", "apk", "anydesk", "teamviewer", "spoof"]):
        tech = max(tech, 80)

    # 4. Multi-entity network boost
    links = case.__dict__.get("entity_links")
    if links and len(links) >= 3:
        network = min(100, network + 15)
    if case.cluster_id:
        network = min(100, network + 20)

    return {
        "coercion_intensity": min(100, max(5, coercion)),
        "authority_spoofing": min(100, max(5, authority)),
        "financial_velocity": min(100, max(5, velocity)),
        "technical_sophistication": min(100, max(5, tech)),
        "network_dispersion": min(100, max(5, network)),
        "victim_isolation": min(100, max(5, isolation)),
    }


def extract_modus_operandi_tags(case: Case, vector: dict[str, int]) -> dict[str, Any]:
    """
    Extract categorical Modus Operandi descriptors from evidence and vector.
    """
    text = ((case.complaint_text or "") + " " + (case.transcript or "")).lower()

    # Authority Target
    if "cbi" in text or "police" in text or "dcp" in text:
        target = "Police / CBI / Central Law Enforcement"
    elif "customs" in text or "fedex" in text or "dhl" in text:
        target = "Customs / International Courier"
    elif "sebi" in text or "fii" in text or "broker" in text:
        target = "SEBI / Institutional Investment Advisor"
    elif "kbc" in text or "lottery" in text:
        target = "KBC / Lottery Commission"
    elif "hr" in text or "job" in text or "recruiter" in text:
        target = "Recruitment / E-commerce Merchant"
    elif vector["authority_spoofing"] > 70:
        target = "State Legal Authority"
    else:
        target = "Non-Governmental / Private Actor"

    # Communication Channel
    if "skype" in text or "video call" in text:
        channel = "VoIP Video Call (Skype / WhatsApp Video)"
    elif "telegram" in text:
        channel = "Encrypted Messaging (Telegram Channel/Bot)"
    elif "ivr" in text or "automated call" in text:
        channel = "Spoofed IVR / Automated Call Gateway"
    else:
        channel = "Cellular Voice / SMS"

    # Payment Rail
    tx = case.transaction_data
    if isinstance(tx, dict) and tx.get("upi_id"):
        payment = "UPI Multi-Drop VPA"
    elif isinstance(tx, dict) and tx.get("beneficiary_account"):
        payment = "High-Value Mule Current/Savings RTGS"
    elif "crypto" in text or "usdt" in text:
        payment = "Cryptocurrency (USDT TRC20)"
    else:
        payment = "Instant Interbank Mule Transfer (IMPS/NEFT)"

    # Psychological Pressure
    if vector["coercion_intensity"] > 80:
        pressure = "Severe Legal Persecution & Incarceration Fear"
    elif vector["victim_isolation"] > 80:
        pressure = "Psychological Hostage / Sensory Isolation"
    elif "nude" in text or "blackmail" in text:
        pressure = "Social Humiliation / Moral Extortion"
    elif vector["financial_velocity"] > 70:
        pressure = "Fabricated Urgency & Account Seizure Threat"
    else:
        pressure = "High-Return Financial Inducement"

    # Velocity Tier
    if vector["financial_velocity"] >= 80:
        speed = "P0 Golden Hour (< 2 Hours Demanded)"
    elif vector["financial_velocity"] >= 50:
        speed = "Intraday Extraction (2–12 Hours)"
    else:
        speed = "Multi-Stage Progressive Cultivation"

    # Generate readable MO Hash
    auth_code = target.split()[0][:3].upper()
    chan_code = "VID" if "Video" in channel else ("TG" if "Telegram" in channel else "CEL")
    coerc_code = "EXT" if vector["coercion_intensity"] > 70 else "IND"
    mo_hash = f"MO-{auth_code}-{chan_code}-{coerc_code}-{vector['financial_velocity']}"

    return {
        "impersonated_target": target,
        "communication_channel": channel,
        "payment_channel": payment,
        "psychological_trigger": pressure,
        "velocity_tier": speed,
        "mo_pattern_hash": mo_hash,
    }


def compute_vector_similarity(
    v1: dict[str, int],
    v2: dict[str, int],
) -> float:
    """
    Calculate normalized similarity (0.0 to 1.0) between two 6-dimensional
    behavioral vectors using Euclidean distance.
    """
    keys = [
        "coercion_intensity",
        "authority_spoofing",
        "financial_velocity",
        "technical_sophistication",
        "network_dispersion",
        "victim_isolation",
    ]
    # Maximum possible distance between [0,0,0,0,0,0] and [100,100,100,100,100,100]
    # sqrt(6 * 100^2) = 100 * sqrt(6) ~= 244.95
    max_dist = math.sqrt(len(keys) * (100**2))

    sq_diff = sum((v1.get(k, 50) - v2.get(k, 50)) ** 2 for k in keys)
    dist = math.sqrt(sq_diff)

    sim = 1.0 - (dist / max_dist)
    return max(0.0, min(1.0, sim))


async def generate_case_fingerprint(
    case: Case,
    db: AsyncSession | None = None,
) -> dict[str, Any]:
    """
    Compute complete fraud pattern fingerprint for a case, including radar
    feature vector, MO descriptors, and behavioral lookalike matching across DB.
    """
    vector = extract_behavioral_vector(case)
    mo_tags = extract_modus_operandi_tags(case, vector)

    # Format radar axes for frontend charting
    radar_data = [
        {
            "axis": ax["label"],
            "key": ax["key"],
            "score": vector[ax["key"]],
            "fullMark": 100,
            "description": ax["description"],
        }
        for ax in AXIS_DEFINITIONS
    ]

    lookalikes = []
    if db:
        # Scan other cases to identify behavioral lookalikes
        stmt = (
            select(Case)
            .where(Case.id != case.id)
            .order_by(Case.submitted_at.desc())
            .limit(30)
        )
        candidates = (await db.execute(stmt)).scalars().all()

        scored_candidates = []
        for cand in candidates:
            cand_vector = extract_behavioral_vector(cand)
            sim_score = compute_vector_similarity(vector, cand_vector)
            cand_mo = extract_modus_operandi_tags(cand, cand_vector)

            # Extract shared tactics
            shared = []
            if abs(vector["authority_spoofing"] - cand_vector["authority_spoofing"]) <= 15 and vector["authority_spoofing"] > 60:
                shared.append("High Authority Spoofing")
            if abs(vector["coercion_intensity"] - cand_vector["coercion_intensity"]) <= 15 and vector["coercion_intensity"] > 60:
                shared.append("Extreme Coercion")
            if abs(vector["victim_isolation"] - cand_vector["victim_isolation"]) <= 15 and vector["victim_isolation"] > 60:
                shared.append("Video Confinement & Isolation")
            if abs(vector["financial_velocity"] - cand_vector["financial_velocity"]) <= 15 and vector["financial_velocity"] > 60:
                shared.append("Golden Hour Extraction")
            if cand_mo["communication_channel"] == mo_tags["communication_channel"]:
                shared.append(cand_mo["communication_channel"])
            if cand_mo["impersonated_target"] == mo_tags["impersonated_target"]:
                shared.append(cand_mo["impersonated_target"])

            # Deduplicate shared tactics list
            shared = list(dict.fromkeys(shared))[:3]
            if not shared:
                shared = ["Shared Scam Typology Dynamics"]

            scored_candidates.append({
                "case_id": str(cand.id),
                "similarity_score": round(sim_score * 100, 1),
                "status": cand.status,
                "priority_tier": cand.priority_tier or "UNASSESSED",
                "risk_score": cand.risk_score or 0,
                "mo_pattern_hash": cand_mo["mo_pattern_hash"],
                "target": cand_mo["impersonated_target"],
                "shared_tactics": shared,
                "complaint_excerpt": (cand.complaint_text or "")[:110] + ("..." if len(cand.complaint_text or "") > 110 else ""),
            })

        # Sort by similarity descending, take top 4
        scored_candidates.sort(key=lambda x: x["similarity_score"], reverse=True)
        lookalikes = scored_candidates[:4]

    return {
        "case_id": str(case.id),
        "feature_vector": vector,
        "radar_data": radar_data,
        "modus_operandi": mo_tags,
        "behavioral_lookalikes": lookalikes,
    }
