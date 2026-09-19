# GadgetHub Operations Dashboard (Power BI)

**A four-page Power BI dashboard for GadgetHub, a six-branch Nigerian gadget retailer. It covers revenue and profit, product profitability, sales reps against target, and branch growth, across 62,000 order lines from January 2024 to November 2026.**

This is version 2 of [GadgetHub](https://github.com/ibuild-ai/GadgetHub). Version 1 was a sales tracker for a small store built on Google Forms, Sheets and Excel, written up on [Medium](https://medium.com/@abduljaleelabdulsamad/from-google-forms-to-boardroom-insights-how-we-built-a-sales-analytics-mvp-for-gadgethub-40a3ae2de478). Version 2 imagines the business three years later, with branches, a sales team and targets, and needing a proper BI layer.

![Executive overview](images/gadgethub-overview.png)

📄 [Full report as PDF](images/GadgetHub.pdf) · 📊 [Power BI file](GadgetHub.pbix) · 🗂️ [Power BI project source (PBIP)](powerbi/)

## Key findings

| | |
|---|---|
| **Growing, but more slowly** | Revenue for Jan–Nov rose **27%** in 2025 and **19%** in 2026, to ₦13.1bn year to date at an 11.2% gross margin |
| **Lekki is the growth engine** | The newest branch grew revenue **2.4× in two years** (₦1.57bn → ₦3.69bn) and overtook Ikeja (Computer Village) |
| **Kano discounts away its margin** | An average discount of **8.6%**, about twice the chain average, leaves Kano at a **7.5% margin** against 12–13% at Wuse II and Lekki |
| **Best sellers ≠ best earners** | Power banks and budget phones lead on units. HP Pavilion and iPhone 13 lead on gross profit. Accessories earn **21% margin** against **10%** on laptops. |
| **The top seller needs a closer look** | The rep with the third-highest revenue gives the deepest discounts (8.7%) and earns a 7.6% margin, the profile of a rep buying volume with price |
| **Social selling matters** | WhatsApp and Instagram bring in **40%** of revenue, almost as much as walk-in sales |

## Pages

1. **Executive overview:** KPI cards (revenue, gross profit, margin, YoY growth, orders, AOV), monthly trend, category mix, branch revenue by year, channel mix
2. **Product profitability:** product scorecard (units, revenue, profit, margin, discount, return rate), margin and return-rate rankings
3. **Sales team:** revenue against monthly targets, % achieved, discounting, commission, repeat customers
4. **Branches and customers:** branch scorecard with YoY growth, margin by branch, monthly trend by branch, customer types, payment methods

All pages filter by year, branch and product category.

## Data model

A star schema with one fact table at order-line grain, plus a monthly targets fact sharing the Reps and Calendar dimensions:

```
            Products     Branches      Customers
                 \          |          /
                  \         |         /
   Calendar ───── Sales (fact, 62k rows) ───── Reps
       \                                     /
        └───────── Targets (fact) ──────────┘
```

**DAX measures (22)** include `Revenue`, `Gross Profit`, `Gross Margin %`, `Revenue PY` and `Revenue YoY %` (`SAMEPERIODLASTYEAR`), `Revenue YTD` (`TOTALYTD`), `% of Target`, `Avg Discount %`, `Return Rate %`, `Repeat Customer %` (iterator over customers) and `Commission`.

## About the data

The data is **simulated** by [`scripts/generate_data.py`](scripts/generate_data.py) (seeded and reproducible). It builds in realistic retail patterns: prices rising as the naira depreciated in 2024, December and back-to-school peaks, a growing new branch, branch-level discount habits, high-margin accessories, and higher return rates on used and refurbished stock.

## Rebuild

```bash
python scripts/generate_data.py   # writes data/*.csv
python scripts/build_pbip.py      # writes the Power BI project to powerbi/
```

Open `powerbi/GadgetHub.pbip` in Power BI Desktop. If you move the folder, update the `DataFolder` parameter (Transform data → Manage parameters).

---
Abduljaleel AbdulSamad · [Portfolio](https://ibuild-ai.github.io/portfolio/) · [LinkedIn](https://www.linkedin.com/in/ibuild-ai)
