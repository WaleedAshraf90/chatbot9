import json
import re
from typing import Dict, Any, Optional, Tuple

ALLOWED_INTENTS = {
    "asset_count_total": "total assets excluding Disposed",
    "asset_count_by_site": "assets grouped by site",
    "asset_value_by_site": "sum of asset cost per site excluding Disposed",
    "assets_purchased_this_year": "assets purchased this calendar year",
    "top_vendor_by_asset_count": "vendor with most assets",
    "total_billed_last_quarter": "sum of bills in previous quarter",
    "open_po_count": "count of open POs",
    "asset_breakdown_by_category": "assets grouped by category",
    "sales_orders_for_customer_last_month": "count of SOs for a given customer last month",
}

def heuristic_intent_and_params(message: str) -> Tuple[str, Dict[str, Any]]:
    """
    Simple, deterministic fallback intent classifier.
    Order matters: put specific patterns BEFORE generic ones.
    """
    low = message.lower()

    # --- Specific before generic ---
    if (("purchased" in low or "bought" in low) and "this year" in low and "asset" in low):
        return "assets_purchased_this_year", {}

    # Count by site
    if ("how many" in low and "asset" in low and "site" in low):
        return "asset_count_by_site", {}

    # Generic count of assets
    if (("how many" in low or "count" in low) and "asset" in low):
        return "asset_count_total", {}

    # Asset value by site
    if ("value" in low and "asset" in low and "site" in low):
        return "asset_value_by_site", {}

    # Top vendor by asset count
    if ("vendor" in low and ("most" in low or "top" in low) and "asset" in low):
        return "top_vendor_by_asset_count", {}

    # Total billed last quarter
    if (("billed" in low or "bills" in low) and ("last quarter" in low or "previous quarter" in low)):
        return "total_billed_last_quarter", {}

    # Open PO count
    if (("open" in low or "pending" in low) and ("purchase order" in low or re.search(r"\bpo\b", low) is not None)):
        return "open_po_count", {}

    # Asset breakdown by category
    if (("breakdown" in low or "by category" in low) and "asset" in low):
        return "asset_breakdown_by_category", {}

    # Sales orders for a given customer - last month
    if ((("sales order" in low) or re.search(r"\bso\b", low) is not None)
        and ("last month" in low or "previous month" in low)
        and ("customer" in low or "client" in low)):
        # Extract the customer name from the ORIGINAL message (keep case).
        # Stop at common delimiters or trailing phrases.
        m = re.search(
            r'(?:customer|client)\s*[:=]?\s*"?([\w\s\-]+?)"?\s*(?=$|[,\.]|\sand\s|\sor\s|\slast month\b|\sprevious month\b)',
            message,
            flags=re.IGNORECASE
        )
        customer = m.group(1).strip() if m else None
        return "sales_orders_for_customer_last_month", ({"customer": customer} if customer else {})

    # Default safe fallback
    return "asset_count_total", {}

def safe_json(text: str) -> Optional[Dict[str, Any]]:
    try:
        j = json.loads(text.strip())
        if isinstance(j, dict) and "intent" in j and "params" in j:
            return j
    except Exception:
        pass
    return None
