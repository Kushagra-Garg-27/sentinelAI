"""
Graph Intelligence — Geospatial Enricher.

Annotates graph entity nodes with geographic attributes (architecture.md Section 5.4, FR-013).
IMPORTANT ARCHITECTURAL RULE:
Geospatial information is a descriptive graph attribute only.
It MUST NOT influence the risk score formula directly (rules.md Section 5.4).
"""

from typing import Any

TELECOM_CIRCLE_MAP = {
    "9810": "Delhi NCR", "9811": "Delhi NCR", "9871": "Delhi NCR", "9899": "Delhi NCR",
    "9820": "Mumbai, Maharashtra", "9821": "Mumbai, Maharashtra", "9892": "Mumbai, Maharashtra",
    "9845": "Bangalore, Karnataka", "9844": "Karnataka", "9880": "Karnataka",
    "9830": "Kolkata, West Bengal", "9831": "West Bengal",
    "9840": "Chennai, Tamil Nadu", "9841": "Tamil Nadu",
    "9829": "Rajasthan", "9828": "Rajasthan",
    "9812": "Haryana", "9813": "Haryana",
    "9814": "Punjab", "9815": "Punjab",
    "9822": "Pune, Maharashtra", "9823": "Maharashtra",
    "9825": "Gujarat", "9824": "Gujarat",
    "9826": "Madhya Pradesh", "9827": "Madhya Pradesh",
    "9854": "Assam / North East", "9864": "Assam",
    "9861": "Odisha", "9862": "Odisha",
    "9848": "Hyderabad, Telangana", "9849": "Andhra Pradesh",
}


def enrich_entity_geography(entity_type: str, entity_value: str) -> dict[str, Any]:
    """
    Enrich an extracted entity with geographic attributes.
    Returns descriptive metadata dictionary.
    """
    geo_data: dict[str, Any] = {"country": "India"}

    if entity_type == "phone":
        clean_p = entity_value[-10:] if len(entity_value) >= 10 else entity_value
        prefix4 = clean_p[:4]
        circle = TELECOM_CIRCLE_MAP.get(prefix4)
        if circle:
            geo_data["telecom_circle"] = circle
            geo_data["estimated_region"] = circle
        else:
            geo_data["telecom_circle"] = "National Roaming (India)"
            geo_data["estimated_region"] = "India"

    elif entity_type == "upi":
        handle = entity_value.split("@")[-1].lower() if "@" in entity_value else ""
        if "sbi" in handle:
            geo_data["bank_network"] = "State Bank of India"
            geo_data["headquarters"] = "Mumbai, Maharashtra"
        elif "hdfc" in handle:
            geo_data["bank_network"] = "HDFC Bank"
            geo_data["headquarters"] = "Mumbai, Maharashtra"
        elif "axis" in handle:
            geo_data["bank_network"] = "Axis Bank"
            geo_data["headquarters"] = "Mumbai, Maharashtra"
        elif "icici" in handle:
            geo_data["bank_network"] = "ICICI Bank"
            geo_data["headquarters"] = "Mumbai, Maharashtra"
        elif "paytm" in handle:
            geo_data["bank_network"] = "Paytm Payments Bank"
            geo_data["headquarters"] = "Noida, Uttar Pradesh"
        else:
            geo_data["bank_network"] = f"UPI PSP ({handle})"

    elif entity_type == "bank_account":
        if entity_value.startswith("IFSC:"):
            ifsc = entity_value.replace("IFSC:", "")
            bank_code = ifsc[:4]
            geo_data["ifsc"] = ifsc
            geo_data["bank_code"] = bank_code

    return geo_data
