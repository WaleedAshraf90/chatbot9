from typing import Dict, Any

def _escape_literal(s: str) -> str:
    # Basic single-quote doubling for SQL string literal safety.
    return s.replace("'", "''")

def build_sql(intent: str, params: Dict[str, Any]) -> str:
    intent = intent or ""
    p = params or {}

    if intent == "asset_count_total":
        return (
            "SELECT COUNT(*) AS AssetCount "
            "FROM Assets "
            "WHERE Status <> 'Disposed';"
        )

    if intent == "asset_count_by_site":
        return (
            "SELECT s.SiteName, COUNT(*) AS AssetCount "
            "FROM Assets a "
            "JOIN Sites s ON s.SiteId = a.SiteId "
            "WHERE a.Status <> 'Disposed' "
            "GROUP BY s.SiteName "
            "ORDER BY AssetCount DESC;"
        )

    if intent == "asset_value_by_site":
        return (
            "SELECT s.SiteName, SUM(COALESCE(a.Cost,0)) AS TotalAssetCost "
            "FROM Assets a "
            "JOIN Sites s ON s.SiteId = a.SiteId "
            "WHERE a.Status <> 'Disposed' "
            "GROUP BY s.SiteName "
            "ORDER BY TotalAssetCost DESC;"
        )

    if intent == "assets_purchased_this_year":
        return (
            "SELECT COUNT(*) AS AssetsPurchasedThisYear "
            "FROM Assets "
            "WHERE Status <> 'Disposed' "
            "AND PurchaseDate >= DATEFROMPARTS(YEAR(SYSUTCDATETIME()), 1, 1);"
        )

    if intent == "top_vendor_by_asset_count":
        return (
            "SELECT TOP 1 v.VendorName, COUNT(*) AS AssetCount "
            "FROM Assets a "
            "JOIN Vendors v ON v.VendorId = a.VendorId "
            "WHERE a.Status <> 'Disposed' "
            "GROUP BY v.VendorName "
            "ORDER BY AssetCount DESC;"
        )

    if intent == "total_billed_last_quarter":
        return (
            ";WITH q AS (\n"
            "  SELECT \n"
            "    CASE WHEN DATEPART(QUARTER, SYSUTCDATETIME()) = 1 THEN DATEFROMPARTS(YEAR(SYSUTCDATETIME())-1,10,1)\n"
            "         WHEN DATEPART(QUARTER, SYSUTCDATETIME()) = 2 THEN DATEFROMPARTS(YEAR(SYSUTCDATETIME()),1,1)\n"
            "         WHEN DATEPART(QUARTER, SYSUTCDATETIME()) = 3 THEN DATEFROMPARTS(YEAR(SYSUTCDATETIME()),4,1)\n"
            "         ELSE DATEFROMPARTS(YEAR(SYSUTCDATETIME()),7,1) END AS StartDate,\n"
            "    CASE WHEN DATEPART(QUARTER, SYSUTCDATETIME()) = 1 THEN DATEFROMPARTS(YEAR(SYSUTCDATETIME())-1,12,31)\n"
            "         WHEN DATEPART(QUARTER, SYSUTCDATETIME()) = 2 THEN DATEFROMPARTS(YEAR(SYSUTCDATETIME()),3,31)\n"
            "         WHEN DATEPART(QUARTER, SYSUTCDATETIME()) = 3 THEN DATEFROMPARTS(YEAR(SYSUTCDATETIME()),6,30)\n"
            "         ELSE DATEFROMPARTS(YEAR(SYSUTCDATETIME()),9,30) END AS EndDate\n"
            ")\n"
            "SELECT SUM(b.TotalAmount) AS TotalBilledLastQuarter\n"
            "FROM Bills b CROSS JOIN q\n"
            "WHERE b.BillDate BETWEEN q.StartDate AND q.EndDate;"
        )

    if intent == "open_po_count":
        return (
            "SELECT COUNT(*) AS OpenPOs "
            "FROM PurchaseOrders "
            "WHERE Status = 'Open';"
        )

    if intent == "asset_breakdown_by_category":
        return (
            "SELECT COALESCE(Category, 'Uncategorized') AS Category, COUNT(*) AS AssetCount "
            "FROM Assets "
            "WHERE Status <> 'Disposed' "
            "GROUP BY COALESCE(Category, 'Uncategorized') "
            "ORDER BY AssetCount DESC;"
        )

    if intent == "sales_orders_for_customer_last_month":
        customer = str(p.get("customer") or "").strip()
        if not customer:
            # Return a parameterized-like variant, prompting the caller to provide a value
            return (
                ";WITH lm AS (\n"
                "  SELECT DATEFROMPARTS(YEAR(DATEADD(MONTH,-1,SYSUTCDATETIME())), MONTH(DATEADD(MONTH,-1,SYSUTCDATETIME())), 1) AS StartDate,\n"
                "         EOMONTH(DATEADD(MONTH,-1,SYSUTCDATETIME())) AS EndDate\n"
                ")\n"
                "SELECT COUNT(*) AS SalesOrderCount\n"
                "FROM SalesOrders so\n"
                "JOIN Customers c ON c.CustomerId = so.CustomerId\n"
                "CROSS JOIN lm\n"
                "-- WHERE (c.CustomerName = '<CustomerName>' OR c.CustomerCode = '<CustomerCode>')\n"
                "WHERE so.SODate BETWEEN lm.StartDate AND lm.EndDate;"
            )
        customer_lit = _escape_literal(customer)
        return (
            ";WITH lm AS (\n"
            "  SELECT DATEFROMPARTS(YEAR(DATEADD(MONTH,-1,SYSUTCDATETIME())), MONTH(DATEADD(MONTH,-1,SYSUTCDATETIME())), 1) AS StartDate,\n"
            "         EOMONTH(DATEADD(MONTH,-1,SYSUTCDATETIME())) AS EndDate\n"
            ")\n"
            "SELECT COUNT(*) AS SalesOrderCount\n"
            "FROM SalesOrders so\n"
            "JOIN Customers c ON c.CustomerId = so.CustomerId\n"
            "CROSS JOIN lm\n"
            f"WHERE (c.CustomerName = '{customer_lit}' OR c.CustomerCode = '{customer_lit}')\n"
            "  AND so.SODate BETWEEN lm.StartDate AND lm.EndDate;"
        )

    # Unknown intent fallback -> safest aggregate
    return (
        "SELECT COUNT(*) AS AssetCount "
        "FROM Assets "
        "WHERE Status <> 'Disposed';"
    )
