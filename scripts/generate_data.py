"""Generate the GadgetHub v2 dataset: synthetic data modelled on a real Nigerian gadget retail engagement.

Star schema written to data/ as CSV:
  fact_sales      one row per order line
  fact_targets    monthly revenue target per sales rep
  dim_product, dim_branch, dim_rep, dim_customer, dim_date

The generator builds in realistic patterns so the dashboard has a story to tell:
naira depreciation pushes prices up in 2024, December and back-to-school peaks,
a fast-growing Lekki branch, heavy discounting in Kano, high-margin accessories,
and a refurbished laptop line with a high return rate.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data"
rng = np.random.default_rng(2026)

START, END = "2024-01-01", "2026-11-30"

# product, brand, category, base cost (NGN, Jan 2024), markup, popularity weight, return-rate
PRODUCTS = [
    ("iPhone 13", "Apple", "Phones", 520_000, 0.14, 5, 0.02),
    ("iPhone 14 Pro", "Apple", "Phones", 890_000, 0.12, 3, 0.02),
    ("iPhone X (UK used)", "Apple", "Phones", 210_000, 0.18, 4, 0.06),
    ("Samsung Galaxy S23", "Samsung", "Phones", 640_000, 0.13, 3, 0.02),
    ("Samsung Galaxy A54", "Samsung", "Phones", 260_000, 0.16, 6, 0.02),
    ("Tecno Camon 20", "Tecno", "Phones", 150_000, 0.18, 9, 0.03),
    ("Infinix Hot 30", "Infinix", "Phones", 105_000, 0.19, 10, 0.03),
    ("Redmi Note 12", "Xiaomi", "Phones", 140_000, 0.17, 7, 0.03),
    ("Lenovo IdeaPad 3", "Lenovo", "Laptops", 330_000, 0.11, 8, 0.03),
    ("HP Pavilion 15", "HP", "Laptops", 480_000, 0.17, 5, 0.02),
    ("Dell Inspiron 15", "Dell", "Laptops", 450_000, 0.14, 4, 0.03),
    ("MacBook Air M2", "Apple", "Laptops", 1_050_000, 0.10, 2, 0.01),
    ("HP EliteBook 840 (refurb)", "HP", "Laptops", 240_000, 0.20, 5, 0.11),
    ("iPad 10th Gen", "Apple", "Tablets", 420_000, 0.13, 2, 0.02),
    ("Samsung Galaxy Tab A8", "Samsung", "Tablets", 170_000, 0.17, 3, 0.03),
    ("Oraimo FreePods 4", "Oraimo", "Accessories", 18_000, 0.42, 9, 0.04),
    ("Oraimo Traveler 20000mAh", "Oraimo", "Accessories", 14_000, 0.38, 10, 0.03),
    ("Apple AirPods (3rd Gen)", "Apple", "Accessories", 145_000, 0.22, 3, 0.03),
    ("JBL Flip 6 Speaker", "JBL", "Accessories", 95_000, 0.27, 3, 0.03),
    ("Anker 65W Charger", "Anker", "Accessories", 24_000, 0.40, 7, 0.02),
    ("Apple Watch SE", "Apple", "Wearables", 230_000, 0.16, 2, 0.02),
    ("Oraimo Watch 4 Plus", "Oraimo", "Wearables", 32_000, 0.36, 5, 0.04),
]

# branch, city, state, region, opened, size weight, growth per year, discount habit
BRANCHES = [
    ("Ikeja (Computer Village)", "Lagos", "Lagos", "South West", "2019-03-01", 1.6, 0.04, 0.04),
    ("Lekki", "Lagos", "Lagos", "South West", "2023-06-01", 0.8, 0.45, 0.03),
    ("Wuse II", "Abuja", "FCT", "North Central", "2020-09-01", 1.1, 0.10, 0.03),
    ("Port Harcourt", "Port Harcourt", "Rivers", "South South", "2021-05-01", 0.9, 0.06, 0.04),
    ("Ibadan", "Ibadan", "Oyo", "South West", "2022-02-01", 0.7, 0.08, 0.03),
    ("Kano", "Kano", "Kano", "North West", "2022-08-01", 0.7, 0.02, 0.065),
]

FIRST = ["Tunde", "Amaka", "Ibrahim", "Chioma", "Segun", "Halima", "Emeka", "Bisi", "Musa", "Ngozi",
         "Kunle", "Aisha", "Femi", "Zainab", "Obinna", "Yetunde", "Sani", "Ifeoma"]
LAST = ["Adeyemi", "Okafor", "Bello", "Eze", "Balogun", "Usman", "Nwosu", "Lawal", "Abubakar", "Okeke",
        "Ogunleye", "Mohammed", "Afolabi", "Yusuf", "Chukwu", "Ajayi", "Garba", "Obi"]

CHANNELS = ["In-store", "WhatsApp", "Instagram", "Website"]
PAYMENTS = ["Bank transfer", "POS card", "Cash", "Instalment (BNPL)"]


def fx_index(dates: pd.DatetimeIndex) -> np.ndarray:
    """Naira price level for imported gadgets, Jan 2024 = 1.0 (devaluation in early 2024, slower after)."""
    t = (dates - pd.Timestamp(START)).days / 365.25
    return 1 + 0.55 * (1 - np.exp(-t * 3.2)) + 0.12 * np.clip(t - 1, 0, None)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    products = pd.DataFrame(PRODUCTS, columns=["product", "brand", "category", "base_cost", "markup", "weight", "return_rate"])
    products.insert(0, "product_id", [f"P{i:03d}" for i in range(1, len(products) + 1)])
    products["base_price"] = (products["base_cost"] * (1 + products["markup"] + 0.04)).round(-2)

    branches = pd.DataFrame(BRANCHES, columns=["branch", "city", "state", "region", "opened", "size", "growth", "discount_habit"])
    branches.insert(0, "branch_id", [f"B{i:02d}" for i in range(1, len(branches) + 1)])

    # reps: 2-4 per branch, a couple of mid-period joiners and one leaver
    reps = []
    k = 1
    for b in branches.itertuples():
        n = {"Ikeja (Computer Village)": 4, "Wuse II": 3, "Port Harcourt": 3}.get(b.branch, 2)
        for j in range(n):
            hired = "2025-03-01" if (b.branch == "Lekki" and j == 1) else str(max(pd.Timestamp(b.opened), pd.Timestamp("2023-01-01")).date())
            reps.append({
                "rep_id": f"R{k:02d}",
                "rep_name": f"{FIRST[(k * 7) % len(FIRST)]} {LAST[(k * 5) % len(LAST)]}",
                "branch_id": b.branch_id,
                "hire_date": hired,
                "skill": float(np.clip(rng.normal(1.0, 0.18), 0.65, 1.4)),
                "discounting": float(np.clip(rng.normal(1.0, 0.35), 0.4, 2.2)),
            })
            k += 1
    reps = pd.DataFrame(reps)
    reps.loc[reps.index[3], ["skill", "discounting"]] = [1.35, 2.1]  # star seller who discounts heavily

    # customers
    n_cust = 9000
    home = rng.choice(branches["branch_id"], size=n_cust, p=(branches["size"] / branches["size"].sum()).to_numpy())
    ctype = rng.choice(["Individual", "Corporate", "Reseller"], size=n_cust, p=[0.86, 0.06, 0.08])
    customers = pd.DataFrame({
        "customer_id": [f"C{i:05d}" for i in range(1, n_cust + 1)],
        "customer_type": ctype,
        "home_branch_id": home,
        "loyalty_member": rng.random(n_cust) < 0.35,
    })

    # orders: daily volume per branch with seasonality and growth
    days = pd.date_range(START, END, freq="D")
    fx = fx_index(days)
    month = days.month
    season = np.select(
        [month == 12, month == 11, month == 9, np.isin(month, [1, 2])],
        [1.55, 1.30, 1.15, 0.85], 1.0,
    )
    weekday = np.where(days.day_of_week == 5, 1.25, np.where(days.day_of_week == 6, 0.55, 1.0))
    rows = []
    order_no = 100000
    prod_p = (products["weight"] / products["weight"].sum()).to_numpy()
    for b in branches.itertuples():
        years = (days - pd.Timestamp(START)).days / 365.25
        lam = 6 * b.size * season * weekday * (1 + b.growth) ** years
        lam = lam / (0.85 + 0.15 * fx)  # demand softens as prices rise
        b_reps = reps[reps.branch_id == b.branch_id]
        b_cust = customers[customers.home_branch_id == b.branch_id]["customer_id"].to_numpy()
        all_cust = customers["customer_id"].to_numpy()
        n_orders = rng.poisson(lam)
        for di, n in enumerate(n_orders):
            if n == 0:
                continue
            d = days[di]
            active = b_reps[pd.to_datetime(b_reps.hire_date) <= d]
            if active.empty:
                continue
            w = active["skill"].to_numpy()
            rep_pick = rng.choice(active.index, size=n, p=w / w.sum())
            for r_idx in rep_pick:
                order_no += 1
                rep = reps.loc[r_idx]
                cust = rng.choice(b_cust) if rng.random() < 0.9 else rng.choice(all_cust)
                ctype_ = customers.at[int(cust[1:]) - 1, "customer_type"]
                n_lines = 1 + rng.binomial(2, 0.25)
                channel = rng.choice(CHANNELS, p=[0.55, 0.25, 0.12, 0.08] if d.year == 2024 else [0.47, 0.28, 0.14, 0.11])
                pay = rng.choice(PAYMENTS, p=[0.52, 0.30, 0.10, 0.08])
                for _ in range(n_lines):
                    p = products.iloc[rng.choice(len(products), p=prod_p)]
                    qty = int(1 + rng.poisson(4 if ctype_ == "Reseller" else (1.5 if ctype_ == "Corporate" else 0.15)))
                    if p.category in ("Phones", "Laptops", "Tablets") and ctype_ == "Individual":
                        qty = 1
                    price_level = fx[di] * rng.normal(1, 0.015)
                    list_price = round(p.base_price * price_level, -2)
                    unit_cost = round(p.base_cost * price_level * rng.normal(1, 0.01), -2)
                    disc = max(0.0, rng.normal(b.discount_habit * rep.discounting, 0.02))
                    if ctype_ == "Reseller":
                        disc += 0.04
                    disc = float(min(disc, 0.25))
                    returned = rng.random() < p.return_rate
                    rows.append((f"SO{order_no}", d.date(), b.branch_id, rep.rep_id, cust, p.product_id, qty,
                                 list_price, round(disc, 4), round(list_price * (1 - disc), 2), unit_cost,
                                 channel, pay, returned))

    sales = pd.DataFrame(rows, columns=["order_id", "order_date", "branch_id", "rep_id", "customer_id", "product_id",
                                        "quantity", "list_price", "discount_pct", "unit_price", "unit_cost",
                                        "channel", "payment_method", "is_returned"])
    sales.insert(0, "line_id", np.arange(1, len(sales) + 1))

    # monthly targets: last year's same-month revenue x 1.25 (flat 2024 baseline from first quarter)
    s = sales.assign(rev=sales.quantity * sales.unit_price, month=pd.to_datetime(sales.order_date).dt.to_period("M"))
    monthly = s.groupby(["rep_id", "month"])["rev"].sum()
    targets = []
    for rep in reps.itertuples():
        for m in pd.period_range(START, END, freq="M"):
            if m.to_timestamp() < pd.Timestamp(rep.hire_date):
                continue
            prev = monthly.get((rep.rep_id, m - 12))
            if prev is None or np.isnan(prev):
                base = monthly.loc[rep.rep_id].median() if rep.rep_id in monthly.index.get_level_values(0) else 0
                tgt = base * 1.05
            else:
                tgt = prev * 1.25
            targets.append((rep.rep_id, m.to_timestamp().date(), round(float(tgt), -4)))
    targets = pd.DataFrame(targets, columns=["rep_id", "month_start", "revenue_target"])

    dates = pd.DataFrame({"date": pd.date_range(START, END, freq="D")})
    dates["year"] = dates.date.dt.year
    dates["quarter"] = "Q" + dates.date.dt.quarter.astype(str)
    dates["month_num"] = dates.date.dt.month
    dates["month"] = dates.date.dt.strftime("%b")
    dates["year_month"] = dates.date.dt.strftime("%Y-%m")
    dates["month_start"] = dates.date.dt.to_period("M").dt.to_timestamp()
    dates["weekday"] = dates.date.dt.strftime("%a")
    dates["weekday_num"] = dates.date.dt.day_of_week + 1
    dates["date"] = dates.date.dt.date
    dates["month_start"] = dates.month_start.dt.date

    products[["product_id", "product", "brand", "category", "base_price"]].rename(columns={"base_price": "launch_price"}).to_csv(OUT / "dim_product.csv", index=False)
    branches[["branch_id", "branch", "city", "state", "region", "opened"]].to_csv(OUT / "dim_branch.csv", index=False)
    reps.merge(branches[["branch_id", "branch"]], on="branch_id")[["rep_id", "rep_name", "branch_id", "branch", "hire_date"]].to_csv(OUT / "dim_rep.csv", index=False)
    customers.to_csv(OUT / "dim_customer.csv", index=False)
    dates.to_csv(OUT / "dim_date.csv", index=False)
    sales.to_csv(OUT / "fact_sales.csv", index=False)
    targets.to_csv(OUT / "fact_targets.csv", index=False)

    s["gp"] = s.quantity * (s.unit_price - s.unit_cost)
    print(f"lines={len(sales):,} orders={sales.order_id.nunique():,} revenue=NGN {s.rev.sum() / 1e9:.2f}bn "
          f"gp=NGN {s.gp.sum() / 1e9:.2f}bn margin={s.gp.sum() / s.rev.sum():.1%}")
    print(s.groupby(pd.to_datetime(s.order_date).dt.year)[["rev", "gp"]].sum().div(1e9).round(2))


if __name__ == "__main__":
    main()
