"""
SentinelAI — Investigation Playbook Service.

Resolves case-tailored playbooks, manages analyst action checklist state,
and formats pre-filled statutory freeze notices.
"""

from datetime import datetime, timezone
from typing import Any
import copy

from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case
from sentinel.playbooks.catalog import get_playbook_definition


def resolve_case_typology(case: Case) -> str:
    """
    Extract the most definitive typology label for a case from its signals,
    pipeline metadata, or evidence text.
    """
    # 1. Check specialist signals
    if case.signals:
        for sig in case.signals:
            if isinstance(sig, dict) and sig.get("type") == "typology":
                meta = sig.get("metadata") or {}
                label = meta.get("typology_label") or sig.get("label")
                if label:
                    return str(label).strip().lower()

    # 2. Check pipeline metadata
    if case.pipeline_metadata and isinstance(case.pipeline_metadata, dict):
        label = case.pipeline_metadata.get("typology_label")
        if label:
            return str(label).strip().lower()

    # 3. Fallback to basic keyword scan on complaint text
    text = (case.complaint_text or "").lower() + " " + (case.transcript or "").lower()
    if any(k in text for k in ["digital arrest", "video call", "skype", "cbi", "arrest warrant"]):
        return "digital_arrest"
    if any(k in text for k in ["customs", "parcel", "fedex", "dhl", "contraband", "courier"]):
        return "customs_courier_scam"
    if any(k in text for k in ["sebi", "trading", "ipo", "crypto", "stock", "institutional shares"]):
        return "investment_sebi_fraud"
    if any(k in text for k in ["video", "nude", "blackmail", "extort", "facebook friend", "intimate"]):
        return "sextortion"
    if any(k in text for k in ["job", "telegram task", "youtube like", "prepaid task", "work from home"]):
        return "job_fraud"
    if any(k in text for k in ["lottery", "kbc", "prize", "crorepati", "lucky draw"]):
        return "lottery_scam"

    return "other_fraud"


def extract_case_template_vars(case: Case) -> dict[str, str]:
    """Extract template values from case fields, transaction data, and linked entities."""
    short_id = str(case.id)[:8]
    amount = "AS REPORTED"
    utr_number = "PENDING BANK VERIFICATION"
    target_entity = "PRIMARY BENEFICIARY ACCOUNT"
    victim_name = "COMPLAINANT"

    # Transaction data
    tx = case.transaction_data
    if isinstance(tx, dict):
        amt_val = tx.get("amount") or tx.get("amount_inr") or tx.get("transaction_amount")
        if amt_val:
            amount = f"{float(amt_val):,.2f}"
        utr_val = tx.get("utr") or tx.get("utr_number") or tx.get("reference_number")
        if utr_val:
            utr_number = str(utr_val)
        acc_val = tx.get("beneficiary_account") or tx.get("account_number") or tx.get("upi_id")
        if acc_val:
            target_entity = str(acc_val)
    elif isinstance(tx, list) and tx:
        first_tx = tx[0]
        if isinstance(first_tx, dict):
            amt_val = first_tx.get("amount") or first_tx.get("amount_inr")
            if amt_val:
                amount = f"{float(amt_val):,.2f}"
            utr_val = first_tx.get("utr") or first_tx.get("reference_number")
            if utr_val:
                utr_number = str(utr_val)

    # Linked entities fallback (safely inspect __dict__ to avoid async lazy loading)
    entity_links = case.__dict__.get("entity_links") or []
    if target_entity == "PRIMARY BENEFICIARY ACCOUNT" and entity_links:
        for link in entity_links:
            entity = getattr(link, "entity", None)
            if entity:
                val = entity.value
                ent_type = entity.type
                if ent_type in ["bank_account", "upi"]:
                    target_entity = f"{val} ({ent_type.upper()})"
                    break

    # Phone numbers for telecom notices
    phone_number = "UNKNOWN"
    if entity_links:
        for link in entity_links:
            entity = getattr(link, "entity", None)
            if entity and entity.type == "phone":
                phone_number = entity.value
                break

    return {
        "case_id": short_id,
        "amount": amount,
        "utr_number": utr_number,
        "target_entity": target_entity,
        "victim_name": victim_name,
        "phone_number": phone_number,
        "telecom_operator": "Designated TSP / LEA Nodal Desk",
        "branch_name": "Core Banking Hub",
        "date": datetime.now(timezone.utc).strftime("%d-%b-%Y"),
    }


def get_playbook_for_case(case: Case) -> dict[str, Any]:
    """
    Generate an enriched playbook for the case, combining static SOP catalog
    with dynamic case progress and formatted statutory notices.
    """
    typology = resolve_case_typology(case)
    definition = copy.deepcopy(get_playbook_definition(typology))

    # Retrieve existing completion state
    pipeline_meta = dict(case.pipeline_metadata or {})
    playbook_state = pipeline_meta.get("playbook_state") or {}
    completed_steps = set(playbook_state.get("completed_steps") or [])

    # Annotate immediate actions
    total_actions = len(definition.get("immediate_actions", []))
    completed_count = 0
    for action in definition.get("immediate_actions", []):
        is_done = action["id"] in completed_steps
        action["completed"] = is_done
        if is_done:
            completed_count += 1

    # Annotate evidence checklist
    for item in definition.get("evidence_checklist", []):
        is_done = item["id"] in completed_steps
        item["completed"] = is_done
        if is_done:
            completed_count += 1

    total_items = total_actions + len(definition.get("evidence_checklist", []))
    progress_pct = round((completed_count / total_items) * 100) if total_items > 0 else 0

    # Format templates with case variables
    tpl_vars = extract_case_template_vars(case)
    formatted_templates = []
    for tpl in definition.get("statutory_notice_templates", []):
        raw_text = tpl.get("template_text", "")
        # Safe format
        formatted_text = raw_text
        for k, v in tpl_vars.items():
            formatted_text = formatted_text.replace(f"{{{k}}}", str(v))
        formatted_templates.append({
            "id": tpl["id"],
            "title": tpl["title"],
            "recipient_type": tpl["recipient_type"],
            "template_text": formatted_text,
        })

    definition["statutory_notice_templates"] = formatted_templates
    definition["progress"] = {
        "completed_count": completed_count,
        "total_items": total_items,
        "progress_pct": progress_pct,
        "completed_steps": list(completed_steps),
        "last_updated": playbook_state.get("last_updated"),
    }
    definition["case_id"] = str(case.id)
    return definition


async def toggle_playbook_step(
    case: Case,
    step_id: str,
    db: AsyncSession,
) -> dict[str, Any]:
    """
    Toggle an action or checklist item completion state and persist to database.
    """
    pipeline_meta = dict(case.pipeline_metadata or {})
    playbook_state = dict(pipeline_meta.get("playbook_state") or {})
    completed_steps = set(playbook_state.get("completed_steps") or [])

    if step_id in completed_steps:
        completed_steps.remove(step_id)
    else:
        completed_steps.add(step_id)

    playbook_state["completed_steps"] = list(completed_steps)
    playbook_state["last_updated"] = datetime.now(timezone.utc).isoformat()
    pipeline_meta["playbook_state"] = playbook_state

    case.pipeline_metadata = pipeline_meta
    await db.commit()
    await db.refresh(case)

    return get_playbook_for_case(case)
