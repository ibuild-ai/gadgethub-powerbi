"""Build the GadgetHub Operations Power BI project (PBIP) from the CSVs in data/.

Open powerbi/GadgetHub.pbip in Power BI Desktop. The data folder path is a Power Query
parameter (DataFolder); change it under Transform data > Manage parameters if you move the repo.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from pbip import Column as C, Measure as M, Page, Table, Visual as V, col, meas, write_project, lit, color  # noqa: E402

NAVY, ORANGE, TEAL, GREY = "#0F2A44", "#E07A1F", "#2A9D8F", "#8A94A6"

S = "Sales"
sales = Table("Sales", "fact_sales.csv", [
    C("line_id", "int64"), C("order_id", "string"), C("order_date", "dateTime", fmt="dd mmm yyyy"),
    C("branch_id", "string", hidden=True), C("rep_id", "string", hidden=True), C("customer_id", "string"),
    C("product_id", "string", hidden=True), C("quantity", "int64", summarize="sum"),
    C("list_price", "double", fmt="#,0"), C("discount_pct", "double", fmt="0.0%"),
    C("unit_price", "double", fmt="#,0"), C("unit_cost", "double", fmt="#,0"),
    C("channel", "string"), C("payment_method", "string"), C("is_returned", "boolean"),
], measures=[
    M("Revenue", "SUMX(Sales, Sales[quantity] * Sales[unit_price])", "₦#,0,,.0M", "Sales"),
    M("COGS", "SUMX(Sales, Sales[quantity] * Sales[unit_cost])", "₦#,0,,.0M", "Sales"),
    M("Gross Profit", "[Revenue] - [COGS]", "₦#,0,,.0M", "Sales"),
    M("Gross Margin %", "DIVIDE([Gross Profit], [Revenue])", "0.0%", "Sales"),
    M("Orders", "DISTINCTCOUNT(Sales[order_id])", "#,0", "Sales"),
    M("Units Sold", "SUM(Sales[quantity])", "#,0", "Sales"),
    M("Avg Order Value", "DIVIDE([Revenue], [Orders])", "₦#,0", "Sales"),
    M("Active Customers", "DISTINCTCOUNT(Sales[customer_id])", "#,0", "Customers"),
    M("Repeat Customer %", """VAR cust = VALUES(Sales[customer_id])
VAR repeaters = FILTER(cust, CALCULATE(DISTINCTCOUNT(Sales[order_id])) > 1)
RETURN DIVIDE(COUNTROWS(repeaters), COUNTROWS(cust))""", "0.0%", "Customers"),
    M("Revenue PY", "CALCULATE([Revenue], SAMEPERIODLASTYEAR('Calendar'[date]))", "₦#,0,,.0M", "Time"),
    M("Revenue YoY %", """VAR cur = CALCULATE([Revenue], DATESYTD('Calendar'[date]))
VAR prev = CALCULATE([Revenue], SAMEPERIODLASTYEAR(DATESYTD('Calendar'[date])))
RETURN DIVIDE(cur - prev, prev)""", "+0.0%;-0.0%;0.0%", "Time"),
    M("Gross Profit PY", "CALCULATE([Gross Profit], SAMEPERIODLASTYEAR('Calendar'[date]))", "₦#,0,,.0M", "Time"),
    M("Gross Profit YoY %", """VAR cur = CALCULATE([Gross Profit], DATESYTD('Calendar'[date]))
VAR prev = CALCULATE([Gross Profit], SAMEPERIODLASTYEAR(DATESYTD('Calendar'[date])))
RETURN DIVIDE(cur - prev, prev)""", "+0.0%;-0.0%;0.0%", "Time"),
    M("Revenue YTD", "TOTALYTD([Revenue], 'Calendar'[date])", "₦#,0,,.0M", "Time"),
    M("Revenue Target", "SUM(Targets[revenue_target])", "₦#,0,,.0M", "Targets"),
    M("% of Target", "DIVIDE([Revenue], [Revenue Target])", "0%", "Targets"),
    M("Target Gap", "[Revenue] - [Revenue Target]", "₦#,0,,.0M;-₦#,0,,.0M", "Targets"),
    M("Discount Given", "SUMX(Sales, Sales[quantity] * (Sales[list_price] - Sales[unit_price]))", "₦#,0,,.0M", "Pricing"),
    M("Avg Discount %", "DIVIDE([Discount Given], SUMX(Sales, Sales[quantity] * Sales[list_price]))", "0.0%", "Pricing"),
    M("Return Rate %", "DIVIDE(CALCULATE(COUNTROWS(Sales), Sales[is_returned] = TRUE()), COUNTROWS(Sales))", "0.0%", "Quality"),
    M("Returned Revenue", "CALCULATE([Revenue], Sales[is_returned] = TRUE())", "₦#,0,,.0M", "Quality"),
    M("Commission (8% of GP)", "[Gross Profit] * 0.08", "₦#,0,,.0M", "Targets"),
])
products = Table("Products", "dim_product.csv", [
    C("product_id", "string", is_key=True, hidden=True), C("product", "string"), C("brand", "string"),
    C("category", "string"), C("launch_price", "double", fmt="₦#,0"),
])
branches = Table("Branches", "dim_branch.csv", [
    C("branch_id", "string", is_key=True, hidden=True), C("branch", "string"), C("city", "string"),
    C("state", "string"), C("region", "string"), C("opened", "dateTime", fmt="mmm yyyy"),
])
reps = Table("Reps", "dim_rep.csv", [
    C("rep_id", "string", is_key=True, hidden=True), C("rep_name", "string"), C("branch_id", "string", hidden=True),
    C("branch", "string"), C("hire_date", "dateTime", fmt="mmm yyyy"),
])
customers = Table("Customers", "dim_customer.csv", [
    C("customer_id", "string", is_key=True), C("customer_type", "string"), C("home_branch_id", "string", hidden=True),
    C("loyalty_member", "boolean"),
])
calendar = Table("Calendar", "dim_date.csv", [
    C("date", "dateTime", fmt="dd mmm yyyy", is_key=True), C("year", "int64", fmt="0"), C("quarter", "string"),
    C("month_num", "int64", hidden=True), C("month", "string", sort_by="month_num"), C("year_month", "string"),
    C("month_start", "dateTime", fmt="mmm yyyy"), C("weekday", "string", sort_by="weekday_num"),
    C("weekday_num", "int64", hidden=True),
], is_date=True)
targets = Table("Targets", "fact_targets.csv", [
    C("rep_id", "string", hidden=True), C("month_start", "dateTime", fmt="mmm yyyy", hidden=True),
    C("revenue_target", "double", fmt="₦#,0", summarize="sum"),
])

RELS = [
    ("Sales", "product_id", "Products", "product_id"),
    ("Sales", "branch_id", "Branches", "branch_id"),
    ("Sales", "rep_id", "Reps", "rep_id"),
    ("Sales", "customer_id", "Customers", "customer_id"),
    ("Sales", "order_date", "Calendar", "date"),
    ("Targets", "rep_id", "Reps", "rep_id"),
    ("Targets", "month_start", "Calendar", "date"),
]


def m(name):
    return meas(S, name)


def header(title: str, subtitle: str) -> V:
    return V("textbox", 24, 12, 820, 64, text=[(title, 20, True, NAVY), (subtitle, 10, False, GREY)])


def slicers() -> list[V]:
    out = []
    for i, (ent, prop, label) in enumerate([("Calendar", "year", "Year"), ("Branches", "branch", "Branch"), ("Products", "category", "Category")]):
        out.append(V("slicer", 860 + i * 136, 16, 128, 56, roles={"Values": [(col(ent, prop), label)]},
                     objects={"data": [{"properties": {"mode": lit("Dropdown")}}],
                              "header": [{"properties": {"show": lit(True), "text": lit(label)}}]}))
    return out


def card(x, y, measure, label, w=196, h=96) -> V:
    return V("card", x, y, w, h, roles={"Values": [(m(measure), label)]},
             objects={"labels": [{"properties": {"color": color(NAVY), "fontSize": lit(24)}}],
                      "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(10)}}]})


def bar(vtype, x, y, w, h, cat, values, title, sort_measure=None, series=None, labels=True):
    roles = {"Category": [cat], "Y": values}
    if series:
        roles["Series"] = [series]
    obj = {"labels": [{"properties": {"show": lit(labels)}}]}
    if not series and len(values) == 1:
        obj["dataPoint"] = [{"properties": {"fill": color(NAVY)}}]
    sort = (sort_measure, "Descending") if sort_measure else None
    return V(vtype, x, y, w, h, roles=roles, title=title, sort=sort, objects=obj)


overview = Page("overview", "Executive overview", [
    header("GadgetHub Operations Dashboard", "Six branches · Jan 2024 to Nov 2026 · synthetic data modelled on a real retail engagement"),
    *slicers(),
    card(24, 92, "Revenue", "Revenue"),
    card(232, 92, "Gross Profit", "Gross profit"),
    card(440, 92, "Gross Margin %", "Gross margin"),
    card(648, 92, "Revenue YoY %", "Revenue growth (YTD vs last year)"),
    card(856, 92, "Orders", "Orders"),
    card(1064, 92, "Avg Order Value", "Avg order value"),
    V("lineChart", 24, 204, 760, 248, roles={"Category": [(col("Calendar", "month_start"), "Month")],
                                              "Y": [(m("Revenue"), "Revenue"), (m("Gross Profit"), "Gross profit")]},
      title="Monthly revenue and gross profit"),
    bar("clusteredBarChart", 800, 204, 456, 248, (col("Products", "category"), "Category"),
        [(m("Revenue"), "Revenue")], "Revenue by category", sort_measure=m("Revenue")),
    bar("clusteredColumnChart", 24, 468, 760, 236, (col("Branches", "branch"), "Branch"),
        [(m("Revenue"), "Revenue")], "Revenue by branch and year", sort_measure=m("Revenue"),
        series=(col("Calendar", "year"), "Year"), labels=False),
    V("donutChart", 800, 468, 456, 236, roles={"Category": [(col("Sales", "channel"), "Channel")], "Y": [(m("Revenue"), "Revenue")]},
      title="Revenue by sales channel", objects={"labels": [{"properties": {"labelStyle": lit("Category, percent of total")}}]}),
])

product_page = Page("products", "Product profitability", [
    header("Product profitability", "Which products make money, not just sales"),
    *slicers(),
    V("tableEx", 24, 92, 760, 612, roles={"Values": [
        (col("Products", "product"), "Product"), (col("Products", "category"), "Category"),
        (m("Units Sold"), "Units"), (m("Revenue"), "Revenue"), (m("Gross Profit"), "Gross profit"),
        (m("Gross Margin %"), "Margin"), (m("Avg Discount %"), "Avg discount"), (m("Return Rate %"), "Return rate"),
    ]}, title="Product scorecard", sort=(m("Gross Profit"), "Descending")),
    bar("clusteredBarChart", 800, 92, 456, 300, (col("Products", "product"), "Product"),
        [(m("Gross Margin %"), "Margin")], "Gross margin by product", sort_measure=m("Gross Margin %")),
    bar("clusteredBarChart", 800, 404, 456, 300, (col("Products", "product"), "Product"),
        [(m("Return Rate %"), "Return rate")], "Return rate by product", sort_measure=m("Return Rate %")),
])

team_page = Page("team", "Sales team", [
    header("Sales team performance", "Revenue against monthly targets, discounting and commission"),
    *slicers(),
    card(24, 92, "Revenue Target", "Target"),
    card(232, 92, "% of Target", "Achieved"),
    card(440, 92, "Avg Discount %", "Avg discount"),
    card(648, 92, "Discount Given", "Discount given"),
    card(856, 92, "Commission (8% of GP)", "Commission"),
    card(1064, 92, "Repeat Customer %", "Repeat customers"),
    V("tableEx", 24, 204, 760, 500, roles={"Values": [
        (col("Reps", "rep_name"), "Rep"), (col("Reps", "branch"), "Branch"), (m("Revenue"), "Revenue"),
        (m("Revenue Target"), "Target"), (m("% of Target"), "% of target"), (m("Gross Margin %"), "Margin"),
        (m("Avg Discount %"), "Avg discount"), (m("Commission (8% of GP)"), "Commission"),
    ]}, title="Rep scorecard", sort=(m("Revenue"), "Descending")),
    bar("clusteredBarChart", 800, 204, 456, 500, (col("Reps", "rep_name"), "Rep"),
        [(m("% of Target"), "% of target")], "Target achievement by rep", sort_measure=m("% of Target")),
])

branch_page = Page("branches", "Branches and customers", [
    header("Branches and customers", "Where growth comes from, and who is buying"),
    *slicers(),
    V("tableEx", 24, 92, 760, 250, roles={"Values": [
        (col("Branches", "branch"), "Branch"), (col("Branches", "region"), "Region"), (m("Revenue"), "Revenue"),
        (m("Revenue YoY %"), "Growth (YTD)"), (m("Gross Margin %"), "Margin"), (m("Avg Discount %"), "Avg discount"),
        (m("Orders"), "Orders"), (m("Avg Order Value"), "AOV"),
    ]}, title="Branch scorecard", sort=(m("Revenue"), "Descending")),
    bar("clusteredBarChart", 800, 92, 456, 250, (col("Branches", "branch"), "Branch"),
        [(m("Gross Margin %"), "Margin")], "Gross margin by branch", sort_measure=m("Gross Margin %")),
    V("lineChart", 24, 356, 760, 348, roles={"Category": [(col("Calendar", "month_start"), "Month")],
                                              "Y": [(m("Revenue"), "Revenue")], "Series": [(col("Branches", "branch"), "Branch")]},
      title="Monthly revenue by branch"),
    bar("clusteredBarChart", 800, 356, 220, 348, (col("Customers", "customer_type"), "Customer type"),
        [(m("Revenue"), "Revenue")], "Revenue by customer type", sort_measure=m("Revenue")),
    V("donutChart", 1036, 356, 220, 348, roles={"Category": [(col("Sales", "payment_method"), "Payment")], "Y": [(m("Orders"), "Orders")]},
      title="Orders by payment method"),
])


def no_display_units(pages):
    """Money measures are already scaled to millions in their format strings, so turn off auto display units."""
    none = lit(1)
    for pg in pages:
        for v in pg.visuals:
            if v.vtype in ("textbox", "slicer", "tableEx"):
                continue
            labels = v.objects.setdefault("labels", [{"properties": {}}])
            labels[0]["properties"]["labelDisplayUnits"] = none
            if v.vtype != "card" and v.vtype != "donutChart":
                v.objects.setdefault("valueAxis", [{"properties": {}}])[0]["properties"]["labelDisplayUnits"] = none

THEME = {
    "name": "GadgetHub",
    "dataColors": [NAVY, ORANGE, TEAL, "#7A5195", "#EF5675", "#FFA600", "#58508D", GREY],
    "background": "#FFFFFF", "foreground": "#1F2933", "tableAccent": ORANGE,
    "visualStyles": {"page": {"*": {"background": [{"color": {"solid": {"color": "#F5F7FA"}}, "transparency": 0}]}}},
}

if __name__ == "__main__":
    no_display_units([overview, product_page, team_page, branch_page])
    out = write_project(ROOT / "powerbi", "GadgetHub", ROOT / "data",
                        [sales, products, branches, reps, customers, calendar, targets], RELS,
                        [overview, product_page, team_page, branch_page], THEME)
    print(out)
