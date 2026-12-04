"""
Build a self-contained visual overview of the five CSV datasets.

Output: data_visualisations.html (Chart.js is embedded, so it works offline)
Run:    python build_visualisations.py
"""

from __future__ import annotations

import json
import pathlib
import urllib.request

import pandas as pd

BASE = pathlib.Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
customers = pd.read_csv(BASE / "customers.csv")
locations = pd.read_csv(BASE / "locations.csv")
merchant_categories = pd.read_csv(BASE / "merchant_categories.csv")
payment_channels = pd.read_csv(BASE / "payment_channels.csv")
transactions = pd.read_csv(BASE / "transactions.csv", parse_dates=["transaction_datetime"])


def cnt(series: pd.Series, order: list[str] | None = None) -> dict:
    """Return ordered labels + integer counts for a categorical column."""
    values = series.value_counts()
    if order is not None:
        values = values.reindex(order).fillna(0)
    return {
        "labels": [str(label) for label in values.index],
        "values": [int(value) for value in values.values],
    }


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------
age_labels = ["18–25", "26–35", "36–45", "46–55", "56–65", "66+"]
age_bins = pd.cut(
    customers["age"],
    bins=[17, 25, 35, 45, 55, 65, 120],
    labels=age_labels,
    include_lowest=True,
)
age_counts = age_bins.value_counts().reindex(age_labels).fillna(0).astype(int)

segment = cnt(customers["customer_segment"])
gender = cnt(customers["gender"], ["Female", "Male"])
primary_channel = cnt(customers["primary_payment_channel"])
frequency = cnt(customers["digital_payment_frequency"], ["Daily", "Weekly", "Monthly", "Occasional"])
income = cnt(customers["monthly_income_bnd"])
income["labels"] = [f"{int(label):,}" for label in income["labels"]]

high_adoption_pct = (customers["adoption_level"] == "High").mean() * 100
high_adoption_count = int((customers["adoption_level"] == "High").sum())
median_tenure = customers["adoption_tenure_months"].median()

customers_data = {
    "age": {"labels": age_labels, "values": age_counts.tolist()},
    "segment": segment,
    "gender": gender,
    "primaryChannel": primary_channel,
    "frequency": frequency,
    "income": income,
}

# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------
district = cnt(locations["district"])
urbanity = cnt(locations["urbanity"], ["Urban", "Suburban", "Rural"])
top_areas = cnt(locations["area_name"].head(0))  # placeholder, filled below
area_counts = locations["area_name"].value_counts().head(10)
top_areas = {
    "labels": area_counts.index.tolist(),
    "values": [int(v) for v in area_counts.values],
}

district_urban = pd.crosstab(locations["district"], locations["urbanity"])
district_urban = district_urban.reindex(columns=["Urban", "Suburban", "Rural"], fill_value=0)
district_urban["total"] = district_urban.sum(axis=1)
district_urban = district_urban.sort_values("total", ascending=False)

locations_data = {
    "district": district,
    "urbanity": urbanity,
    "topAreas": top_areas,
    "districtUrbanity": {
        "labels": district_urban.index.tolist(),
        "urban": [int(v) for v in district_urban["Urban"].values],
        "suburban": [int(v) for v in district_urban["Suburban"].values],
        "rural": [int(v) for v in district_urban["Rural"].values],
    },
}

urban_pct = (locations["urbanity"] == "Urban").mean() * 100

# ---------------------------------------------------------------------------
# Merchant categories
# ---------------------------------------------------------------------------
merchants = merchant_categories.sort_values("selection_weight", ascending=False)
merchant_data = {
    "weights": {
        "labels": merchants["merchant_category"].tolist(),
        "values": [int(v) for v in merchants["selection_weight"].values],
    },
    "ranges": {
        "labels": merchants["merchant_category"].tolist(),
        "values": [
            [float(lo), float(hi)]
            for lo, hi in zip(
                merchants["typical_min_value_bnd"],
                merchants["typical_max_value_bnd"],
            )
        ],
    },
}
top_merchant = merchants.iloc[0]

# ---------------------------------------------------------------------------
# Payment channels (the lookup table is made meaningful with transaction data)
# ---------------------------------------------------------------------------
channel_stats = (
    transactions.groupby("payment_channel")
    .agg(
        count=("transaction_id", "count"),
        value=("transaction_value_bnd", "sum"),
        success=("transaction_status", lambda s: (s == "Successful").mean() * 100),
    )
    .sort_values("count", ascending=False)
)
success_sorted = channel_stats.sort_values("success", ascending=False)

payment_data = {
    "countValue": {
        "labels": channel_stats.index.tolist(),
        "counts": [int(v) for v in channel_stats["count"].values],
        "values": [round(float(v), 2) for v in channel_stats["value"].values],
    },
    "success": {
        "labels": success_sorted.index.tolist(),
        "values": [round(float(v), 1) for v in success_sorted["success"].values],
    },
    "rows": payment_channels[
        ["payment_channel", "channel_id", "channel_description"]
    ].to_dict("records"),
}

# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------
monthly = (
    transactions.groupby(transactions["transaction_datetime"].dt.to_period("M"))
    .agg(
        value=("transaction_value_bnd", "sum"),
        count=("transaction_id", "count"),
    )
)
monthly_data = {
    "labels": [period.strftime("%b") for period in monthly.index],
    "values": [round(float(v), 2) for v in monthly["value"].values],
    "counts": [int(v) for v in monthly["count"].values],
}

cat_count = transactions["merchant_category"].value_counts()
cat_value = (
    transactions.groupby("merchant_category")["transaction_value_bnd"]
    .sum()
    .sort_values(ascending=False)
)

value_labels = ["≤ 25", "25–50", "50–100", "100–200", "200–500", "500–1,000", "> 1,000"]
value_bins = pd.cut(
    transactions["transaction_value_bnd"],
    bins=[0, 25, 50, 100, 200, 500, 1000, 2000],
    labels=value_labels,
    include_lowest=True,
)
value_bin_counts = value_bins.value_counts().reindex(value_labels).fillna(0).astype(int)

hours = cnt(transactions["transaction_hour"])
hour_lookup = dict(zip(hours["labels"], hours["values"]))
ordered_hours = [str(h) for h in range(7, 23)]
hour_data = {
    "labels": [f"{h}:00" for h in ordered_hours],
    "values": [int(hour_lookup.get(h, 0)) for h in ordered_hours],
}

transactions_data = {
    "monthly": monthly_data,
    "categoryCount": {
        "labels": cat_count.index.tolist(),
        "values": [int(v) for v in cat_count.values],
    },
    "categoryValue": {
        "labels": cat_value.index.tolist(),
        "values": [round(float(v), 2) for v in cat_value.values],
    },
    "valueBins": {"labels": value_labels, "values": [int(v) for v in value_bin_counts.values]},
    "hours": hour_data,
    "status": cnt(transactions["transaction_status"], ["Successful", "Failed", "Pending"]),
    "device": cnt(transactions["device_type"]),
}

total_value = transactions["transaction_value_bnd"].sum()
avg_value = transactions["transaction_value_bnd"].mean()
success_pct = (transactions["transaction_status"] == "Successful").mean() * 100
cross_border_pct = (transactions["is_cross_border"] == "Yes").mean() * 100

DATA = {
    "meta": {
        "customers": len(customers),
        "locations": len(locations),
        "merchants": len(merchant_categories),
        "channels": len(payment_channels),
        "transactions": len(transactions),
    },
    "customers": customers_data,
    "locations": locations_data,
    "merchant": merchant_data,
    "payment": payment_data,
    "transactions": transactions_data,
}

# ---------------------------------------------------------------------------
# Read Chart.js once and embed it so the report is fully self-contained
# ---------------------------------------------------------------------------
try:
    chart_js = urllib.request.urlopen(
        "https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js",
        timeout=30,
    ).read().decode("utf-8")
    chart_tag = f"<script>{chart_js}</script>"
except Exception:  # pragma: no cover - network fallback
    chart_tag = (
        '<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>'
    )


def kpi(items: list[tuple[str, str, str]]) -> str:
    return "\n".join(
        f'<div class="kpi"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-note">{note}</div></div>'
        for label, value, note in items
    )


kpi_customers = kpi(
    [
        ("Customers", f"{len(customers):,}", "unique profiles"),
        ("Average age", f"{customers['age'].mean():.1f} yrs", "range 18–80"),
        ("High adoption", f"{high_adoption_pct:.0f}%", f"{high_adoption_count} of {len(customers)} customers"),
        ("Median tenure", f"{median_tenure:.0f} mo", "with digital payments"),
    ]
)
kpi_locations = kpi(
    [
        ("Locations", f"{len(locations):,}", "in the dataset"),
        ("Districts", f"{locations['district'].nunique()}", "across Brunei"),
        ("Urban", f"{urban_pct:.0f}%", "of all locations"),
        ("Unique areas", f"{locations['area_name'].nunique()}", "named areas"),
    ]
)
kpi_merchant = kpi(
    [
        ("Categories", f"{len(merchant_categories)}", "merchant types"),
        ("Top category", str(top_merchant["merchant_category"]), "highest selection weight"),
        ("Highest range", "BND 1,500", "Travel, typical maximum"),
        ("Weights", "100", "sum of selection weights"),
    ]
)
kpi_payment = kpi(
    [
        ("Channels", f"{len(payment_channels)}", "payment methods"),
        ("Most used", f"{int(channel_stats['count'].iloc[0]):,}", str(channel_stats.index[0])),
        ("Recorded value", f"BND {total_value / 1000:.0f}K", "across all channels"),
        ("Best success", f"{channel_stats['success'].max():.1f}%", str(channel_stats['success'].idxmax())),
    ]
)
kpi_transactions = kpi(
    [
        ("Transactions", f"{len(transactions):,}", "Jan–Dec 2025"),
        ("Total value", f"BND {total_value / 1000:.1f}K", "all transaction records"),
        ("Average value", f"BND {avg_value:,.2f}", "per transaction"),
        ("Success rate", f"{success_pct:.1f}%", "completed successfully"),
        ("Cross-border", f"{cross_border_pct:.1f}%", "of transactions"),
    ]
)

# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------
html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Digital Payments — Visual Data Overview</title>
__CHART_TAG__
<style>
  :root{
    --ink:#0f172a; --muted:#64748b; --line:#e2e8f0; --bg:#f4f7fb; --card:#fff;
    --teal:#0d9488; --blue:#2563eb; --amber:#f59e0b; --red:#ef4444; --violet:#8b5cf6;
  }
  *{box-sizing:border-box}
  body{
    margin:0;color:var(--ink);line-height:1.5;
    font-family:"Segoe UI",system-ui,-apple-system,sans-serif;
    background:radial-gradient(1200px 520px at 8% -12%,#e0f2f1 0,transparent 58%),var(--bg);
    -webkit-font-smoothing:antialiased;
  }
  .wrap{max-width:1280px;margin:0 auto;padding:28px 22px 60px}
  .hero{
    background:linear-gradient(120deg,#0f172a 0%,#134e4a 55%,#0d9488 100%);
    border-radius:24px;padding:34px 38px;color:#fff;position:relative;overflow:hidden;
    box-shadow:0 22px 45px -18px rgba(15,23,42,.45);
  }
  .hero:after{
    content:"";position:absolute;right:-80px;top:-110px;width:360px;height:360px;
    border-radius:50%;background:rgba(255,255,255,.08);
  }
  .hero .eyebrow{
    text-transform:uppercase;letter-spacing:.16em;font-size:11px;font-weight:700;
    color:#99f6e4;margin-bottom:10px;
  }
  .hero h1{margin:0;font-size:clamp(26px,3.2vw,40px);line-height:1.15;letter-spacing:-.02em;max-width:820px}
  .hero p{margin:12px 0 0;color:#cbd5e1;max-width:760px;font-size:15px}
  .chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:20px;position:relative;z-index:1}
  .chip{
    background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.18);
    padding:6px 12px;border-radius:999px;font-size:12px;color:#e2e8f0;
  }
  .chip strong{color:#fff}
  .tabs{
    display:flex;gap:6px;flex-wrap:wrap;background:#fff;padding:7px;
    border:1px solid var(--line);border-radius:16px;margin:22px 0 26px;
    box-shadow:0 8px 24px -18px rgba(15,23,42,.35);position:sticky;top:10px;z-index:20;
  }
  .tab{
    appearance:none;border:0;background:transparent;color:var(--muted);font:inherit;
    font-size:13px;font-weight:600;padding:9px 14px;border-radius:11px;cursor:pointer;
    display:flex;align-items:center;gap:8px;transition:.18s;
  }
  .tab .count{font-size:10px;font-weight:700;background:#f1f5f9;color:#64748b;padding:2px 6px;border-radius:999px}
  .tab:hover{background:#f8fafc;color:var(--ink)}
  .tab.active{background:#0f172a;color:#fff}
  .tab.active .count{background:rgba(255,255,255,.16);color:#fff}
  .panel{display:none;animation:fade .28s ease}
  .panel.active{display:block}
  @keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
  .section-head{display:flex;align-items:flex-end;justify-content:space-between;gap:18px;margin:4px 2px 18px;flex-wrap:wrap}
  .section-head h2{margin:0;font-size:22px;letter-spacing:-.01em}
  .section-head p{margin:4px 0 0;color:var(--muted);font-size:13.5px}
  .source{
    font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11px;color:#0f766e;
    background:#ccfbf1;border:1px solid #99f6e4;padding:4px 9px;border-radius:7px;
  }
  .kpi-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:16px}
  .kpi{
    background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;
    box-shadow:0 6px 18px -16px rgba(15,23,42,.4);
  }
  .kpi-label{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
  .kpi-value{font-size:24px;font-weight:750;letter-spacing:-.02em;margin-top:4px;color:#0f172a}
  .kpi-note{font-size:11.5px;color:#94a3b8;margin-top:2px}
  .grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
  .card{
    background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px 18px 14px;
    box-shadow:0 10px 30px -26px rgba(15,23,42,.45);display:flex;flex-direction:column;min-width:0;
  }
  .card.full{grid-column:1/-1}
  .card-head{margin-bottom:10px}
  .card-head h3{margin:0;font-size:14.5px;font-weight:700;letter-spacing:-.01em}
  .card-head p{margin:2px 0 0;font-size:11.5px;color:var(--muted)}
  .chart-box{position:relative;height:280px;min-width:0}
  .chart-box.tall{height:310px}
  .chart-box.short{height:245px}
  .insight{
    margin-top:10px;padding-top:10px;border-top:1px dashed #e2e8f0;font-size:12px;color:#475569;
    display:flex;gap:7px;align-items:flex-start;
  }
  .insight:before{content:"💡";font-size:13px;line-height:1.4}
  table{width:100%;border-collapse:collapse;font-size:12px}
  th{
    text-align:left;font-size:10.5px;text-transform:uppercase;letter-spacing:.06em;
    color:#94a3b8;padding:7px 8px;border-bottom:1px solid var(--line);
  }
  td{padding:8px;border-bottom:1px solid #f1f5f9;vertical-align:top;color:#334155}
  tr:last-child td{border-bottom:0}
  td.mono{font-family:ui-monospace,Consolas,monospace;font-size:11px;color:#0f766e;white-space:nowrap}
  .note{font-size:11px;color:#94a3b8;margin-top:8px}
  footer{
    margin-top:36px;padding-top:18px;border-top:1px solid var(--line);color:#94a3b8;font-size:12px;
    display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;
  }
  @media (max-width:820px){
    .wrap{padding:18px 14px 40px}
    .hero{padding:26px 22px;border-radius:20px}
    .grid{grid-template-columns:1fr}
    .card.full{grid-column:auto}
    .chart-box{height:260px}
    .tab{font-size:12px;padding:8px 10px}
  }
</style>
</head>
<body>
<div class="wrap">

  <header class="hero">
    <div class="eyebrow">Data overview · 2025</div>
    <h1>Digital payments in Brunei, made easy to see</h1>
    <p>A simple visual guide to the people, places, merchants, channels and transactions behind the five CSV files. Each tab focuses on one dataset and highlights only the numbers that matter.</p>
    <div class="chips">
      <span class="chip"><strong>__N_TRANSACTIONS__</strong> transactions</span>
      <span class="chip"><strong>__N_CUSTOMERS__</strong> customers</span>
      <span class="chip"><strong>BND __TOTAL_SHORT__</strong> recorded</span>
      <span class="chip"><strong>Jan–Dec 2025</strong></span>
    </div>
  </header>

  <nav class="tabs" aria-label="Dataset sections">
    <button class="tab active" data-tab="customers">Customers <span class="count">__N_CUSTOMERS__</span></button>
    <button class="tab" data-tab="locations">Locations <span class="count">__N_LOCATIONS__</span></button>
    <button class="tab" data-tab="merchant">Merchant categories <span class="count">__N_MERCHANTS__</span></button>
    <button class="tab" data-tab="payment">Payment channels <span class="count">__N_CHANNELS__</span></button>
    <button class="tab" data-tab="transactions">Transactions <span class="count">__N_TRANSACTIONS__</span></button>
  </nav>

  <!-- ===================== CUSTOMERS ===================== -->
  <section class="panel active" id="panel-customers">
    <div class="section-head">
      <div>
        <h2>Customers</h2>
        <p>Who the customers are, what they earn, and how often they pay digitally.</p>
      </div>
      <span class="source">customers.csv</span>
    </div>
    <div class="kpi-row">__KPI_CUSTOMERS__</div>
    <div class="grid">
      <article class="card">
        <div class="card-head"><h3>Age distribution</h3><p>Number of customers by age band</p></div>
        <div class="chart-box"><canvas id="chart-age"></canvas></div>
        <div class="insight">The base spans all adult ages, but 26–35 is the largest group at 28%.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Customer segments</h3><p>Customers in each segment</p></div>
        <div class="chart-box"><canvas id="chart-segment"></canvas></div>
        <div class="insight">Young Professionals and Working Adults make up just over half of the base.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Gender split</h3><p>Share of all customers</p></div>
        <div class="chart-box short"><canvas id="chart-gender"></canvas></div>
        <div class="insight">Female customers account for 56% of the customer base.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Primary payment channel</h3><p>The channel each customer uses most</p></div>
        <div class="chart-box"><canvas id="chart-primary"></canvas></div>
        <div class="insight">Online Banking and Mobile Wallet lead; cards and QR remain close behind.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Digital payment frequency</h3><p>Self-reported payment habits</p></div>
        <div class="chart-box"><canvas id="chart-frequency"></canvas></div>
        <div class="insight">Weekly use is most common, while one in four customers pays digitally every day.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Monthly income band</h3><p>Customers by income band (BND)</p></div>
        <div class="chart-box"><canvas id="chart-income"></canvas></div>
        <div class="insight">Nearly half of customers earn BND 1,500–3,000 per month.</div>
      </article>
    </div>
  </section>

  <!-- ===================== LOCATIONS ===================== -->
  <section class="panel" id="panel-locations">
    <div class="section-head">
      <div>
        <h2>Locations</h2>
        <p>Where the payment points sit, and how urban or rural they are.</p>
      </div>
      <span class="source">locations.csv</span>
    </div>
    <div class="kpi-row">__KPI_LOCATIONS__</div>
    <div class="grid">
      <article class="card">
        <div class="card-head"><h3>Locations by district</h3><p>Number of locations per district</p></div>
        <div class="chart-box"><canvas id="chart-district"></canvas></div>
        <div class="insight">Brunei-Muara accounts for 58 of the 100 locations.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Urbanity mix</h3><p>Urban, suburban and rural locations</p></div>
        <div class="chart-box short"><canvas id="chart-urbanity"></canvas></div>
        <div class="insight">Seven in ten locations are classified as urban.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Top 10 areas</h3><p>Areas with the most location points</p></div>
        <div class="chart-box"><canvas id="chart-areas"></canvas></div>
        <div class="insight">Muara and Berakas lead with 10 locations each, followed by Jerudong and Rimba.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>District × urbanity</h3><p>How location type varies by district</p></div>
        <div class="chart-box"><canvas id="chart-district-urbanity"></canvas></div>
        <div class="insight">Brunei-Muara is entirely urban; the other districts are mostly rural or suburban.</div>
      </article>
    </div>
  </section>

  <!-- ===================== MERCHANT CATEGORIES ===================== -->
  <section class="panel" id="panel-merchant">
    <div class="section-head">
      <div>
        <h2>Merchant categories</h2>
        <p>Which merchant types are most likely to appear, and what a typical payment looks like.</p>
      </div>
      <span class="source">merchant_categories.csv</span>
    </div>
    <div class="kpi-row">__KPI_MERCHANT__</div>
    <div class="grid">
      <article class="card">
        <div class="card-head"><h3>Selection weight</h3><p>Relative likelihood of being picked (weights sum to 100)</p></div>
        <div class="chart-box tall"><canvas id="chart-weight"></canvas></div>
        <div class="insight">Restaurant and Grocery together account for 38% of the expected transaction mix.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Typical transaction range</h3><p>Typical minimum to maximum value (BND)</p></div>
        <div class="chart-box tall"><canvas id="chart-range"></canvas></div>
        <div class="insight">Travel has the widest and highest range; Transportation has the lowest.</div>
      </article>
    </div>
  </section>

  <!-- ===================== PAYMENT CHANNELS ===================== -->
  <section class="panel" id="panel-payment">
    <div class="section-head">
      <div>
        <h2>Payment channels</h2>
        <p>The six channel options, how much they are used, and how reliably they work.</p>
      </div>
      <span class="source">payment_channels.csv</span>
    </div>
    <div class="kpi-row">__KPI_PAYMENT__</div>
    <div class="grid">
      <article class="card full">
        <div class="card-head"><h3>Usage and value by channel</h3><p>Transaction count (bars) and total value (line)</p></div>
        <div class="chart-box tall"><canvas id="chart-channel-combo"></canvas></div>
        <div class="insight">Debit Card is the most-used channel, while Mobile Wallet and Debit Card each process around BND 160K.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Success rate by channel</h3><p>Share of successful transactions (axis starts at 90%)</p></div>
        <div class="chart-box"><canvas id="chart-success"></canvas></div>
        <div class="insight">Success rates are tightly grouped at 93–95%, with Bank Transfer highest at 95.4%.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Channel reference</h3><p>Definitions from payment_channels.csv</p></div>
        <table>
          <thead><tr><th>Channel</th><th>ID</th><th>Description</th></tr></thead>
          <tbody>
            __PAYMENT_ROWS__
          </tbody>
        </table>
        <div class="note">These six values are the payment channels used throughout transactions.csv.</div>
      </article>
    </div>
  </section>

  <!-- ===================== TRANSACTIONS ===================== -->
  <section class="panel" id="panel-transactions">
    <div class="section-head">
      <div>
        <h2>Transactions</h2>
        <p>When people pay, where the money goes, and how healthy the payment flow is.</p>
      </div>
      <span class="source">transactions.csv</span>
    </div>
    <div class="kpi-row">__KPI_TRANSACTIONS__</div>
    <div class="grid">
      <article class="card full">
        <div class="card-head"><h3>Monthly activity</h3><p>Total value (bars) and transaction count (line), Jan–Dec 2025</p></div>
        <div class="chart-box tall"><canvas id="chart-monthly"></canvas></div>
        <div class="insight">Spend stays stable around BND 63K–76K, with peaks in January, October and December.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Most frequent merchant categories</h3><p>Number of transactions</p></div>
        <div class="chart-box"><canvas id="chart-cat-count"></canvas></div>
        <div class="insight">Restaurants and Grocery are the most frequent categories.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Merchant categories by value</h3><p>Total transaction value (BND)</p></div>
        <div class="chart-box"><canvas id="chart-cat-value"></canvas></div>
        <div class="insight">Retail and Travel generate the most value despite fewer transactions.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Transaction size</h3><p>Number of transactions by value band (BND)</p></div>
        <div class="chart-box"><canvas id="chart-value-bins"></canvas></div>
        <div class="insight">Half of all payments are under BND 100; only 4% exceed BND 500.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Activity by hour</h3><p>Number of transactions by hour of day</p></div>
        <div class="chart-box"><canvas id="chart-hours"></canvas></div>
        <div class="insight">Activity builds through the day and peaks from 14:00 to 20:00.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Transaction status</h3><p>Outcome of all payments</p></div>
        <div class="chart-box short"><canvas id="chart-status"></canvas></div>
        <div class="insight">94% succeed; 4.1% fail and 1.9% remain pending.</div>
      </article>
      <article class="card">
        <div class="card-head"><h3>Device type</h3><p>Device used to make the payment</p></div>
        <div class="chart-box short"><canvas id="chart-device"></canvas></div>
        <div class="insight">Smartphones account for 60% of transactions, reinforcing the mobile-first shift.</div>
      </article>
    </div>
  </section>

  <footer>
    <span>Built from the five CSV files in this folder. All values are in Brunei dollars (BND).</span>
    <span>Hover over any chart for exact numbers.</span>
  </footer>
</div>

<script>
const D = __DATA_JSON__;

const PALETTE = ['#0d9488','#2563eb','#f59e0b','#8b5cf6','#06b6d4','#ec4899','#ef4444','#84cc16','#f97316','#64748b'];
const CAT_COLORS = {
  'Restaurant':'#0d9488', 'Grocery':'#2563eb', 'Retail':'#f59e0b', 'Transportation':'#8b5cf6',
  'Utilities':'#06b6d4', 'Online Shopping':'#ec4899', 'Entertainment':'#ef4444',
  'Healthcare':'#84cc16', 'Education':'#f97316', 'Travel':'#64748b'
};
const CH_COLORS = {
  'Debit Card':'#0d9488', 'Mobile Wallet':'#2563eb', 'QR Payment':'#f59e0b',
  'Credit Card':'#8b5cf6', 'Bank Transfer':'#06b6d4', 'Online Banking':'#ec4899'
};

const fmtNum = new Intl.NumberFormat('en-US');
const fmtBND = new Intl.NumberFormat('en-US',{style:'currency',currency:'BND',maximumFractionDigits:0});
const fmtBND2 = new Intl.NumberFormat('en-US',{style:'currency',currency:'BND',minimumFractionDigits:2,maximumFractionDigits:2});
const compactBND = v => 'BND ' + (v >= 1000 ? (v/1000).toFixed(0) + 'K' : v.toFixed(0));
const pct = v => v.toFixed(1) + '%';

Chart.defaults.font.family = '"Segoe UI", system-ui, -apple-system, sans-serif';
Chart.defaults.font.size = 12;
Chart.defaults.color = '#64748b';
Chart.defaults.borderColor = '#eef2f7';
Chart.defaults.plugins.tooltip.backgroundColor = '#0f172a';
Chart.defaults.plugins.tooltip.padding = 10;
Chart.defaults.plugins.tooltip.cornerRadius = 8;
Chart.defaults.plugins.tooltip.titleFont = { weight: '600' };
Chart.defaults.plugins.legend.labels.usePointStyle = true;
Chart.defaults.plugins.legend.labels.boxWidth = 8;
Chart.defaults.plugins.legend.labels.boxHeight = 8;

/* Draw values at the end of bars for easy reading */
const valueLabels = {
  id: 'valueLabels',
  afterDatasetsDraw(chart, args, opts) {
    if (!opts || !opts.display) return;
    const meta = chart.getDatasetMeta(0);
    if (!meta || meta.hidden) return;
    const { ctx } = chart;
    const horizontal = chart.options.indexAxis === 'y';
    ctx.save();
    ctx.font = '600 11px "Segoe UI", system-ui, sans-serif';
    ctx.fillStyle = '#475569';
    meta.data.forEach((el, i) => {
      const raw = chart.data.datasets[0].data[i];
      if (raw === null || raw === undefined) return;
      const value = Array.isArray(raw) ? raw[1] : raw;
      const text = opts.formatter ? opts.formatter(value, i) : fmtNum.format(value);
      if (horizontal) {
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(text, el.x + 7, el.y);
      } else {
        ctx.textAlign = 'center';
        ctx.textBaseline = 'bottom';
        ctx.fillText(text, el.x, el.y - 7);
      }
    });
    ctx.restore();
  }
};

/* Text in the middle of doughnut charts */
const centerText = {
  id: 'centerText',
  afterDraw(chart, args, opts) {
    if (!opts || !opts.text) return;
    const { ctx, chartArea } = chart;
    const x = (chartArea.left + chartArea.right) / 2;
    const y = (chartArea.top + chartArea.bottom) / 2;
    ctx.save();
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#0f172a';
    ctx.font = '700 22px "Segoe UI", system-ui, sans-serif';
    ctx.fillText(opts.text, x, y - 5);
    if (opts.sub) {
      ctx.fillStyle = '#94a3b8';
      ctx.font = '600 10px "Segoe UI", system-ui, sans-serif';
      ctx.fillText(opts.sub, x, y + 15);
    }
    ctx.restore();
  }
};
Chart.register(valueLabels, centerText);

function barChart(id, labels, values, o = {}) {
  const horizontal = o.horizontal !== false;
  const valueFmt = o.valueFmt || (v => fmtNum.format(v));
  return new Chart(document.getElementById(id), {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: o.colors || o.color || '#0d9488',
        borderRadius: 6,
        borderSkipped: false,
        barPercentage: 0.7,
        categoryPercentage: 0.84
      }]
    },
    options: {
      indexAxis: horizontal ? 'y' : 'x',
      responsive: true,
      maintainAspectRatio: false,
      layout: horizontal ? { padding: { right: o.rightPadding || 48 } } : { padding: { top: 22 } },
      scales: {
        x: {
          min: o.xMin,
          max: o.xMax,
          grid: { display: horizontal, color: '#eef2f7', drawTicks: false },
          border: { display: false },
          ticks: { precision: o.xPrecision, font: { size: 11 }, color: '#64748b', callback: o.xTickFmt },
          title: o.xTitle ? { display: true, text: o.xTitle, color: '#94a3b8', font: { size: 10.5, weight: '600' } } : undefined
        },
        y: {
          grid: { display: !horizontal, color: '#eef2f7', drawTicks: false },
          border: { display: false },
          ticks: { precision: o.yPrecision, font: { size: 11 }, color: '#64748b', callback: o.yTickFmt },
          title: o.yTitle ? { display: true, text: o.yTitle, color: '#94a3b8', font: { size: 10.5, weight: '600' } } : undefined
        }
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => {
              const v = horizontal ? ctx.parsed.x : ctx.parsed.y;
              return o.tooltipFmt ? o.tooltipFmt(v, ctx) : ' ' + fmtNum.format(v);
            }
          }
        },
        valueLabels: { display: o.valueLabels !== false, formatter: valueFmt }
      }
    }
  });
}

function doughnut(id, labels, values, colors, center, sub) {
  const total = values.reduce((a, b) => a + b, 0);
  return new Chart(document.getElementById(id), {
    type: 'doughnut',
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: colors,
        borderColor: '#fff',
        borderWidth: 2,
        hoverOffset: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '64%',
      plugins: {
        legend: {
          position: 'bottom',
          labels: { padding: 14, pointStyle: 'circle', boxWidth: 8, boxHeight: 8, font: { size: 11 }, color: '#475569' }
        },
        tooltip: {
          callbacks: {
            label: ctx => ` ${ctx.label}: ${fmtNum.format(ctx.parsed)} (${(ctx.parsed / total * 100).toFixed(1)}%)`
          }
        },
        centerText: { text: center, sub }
      }
    }
  });
}

function comboChart(id, labels, bars, line, o) {
  return new Chart(document.getElementById(id), {
    type: 'bar',
    data: {
      labels,
      datasets: [
        {
          type: 'bar',
          label: o.barLabel,
          data: bars,
          backgroundColor: o.barColor || 'rgba(13,148,136,.78)',
          borderRadius: 6,
          borderSkipped: false,
          yAxisID: 'y',
          order: 2,
          barPercentage: 0.62,
          categoryPercentage: 0.82
        },
        {
          type: 'line',
          label: o.lineLabel,
          data: line,
          borderColor: o.lineColor || '#f59e0b',
          backgroundColor: o.lineColor || '#f59e0b',
          borderWidth: 2,
          tension: 0.35,
          pointRadius: 3,
          pointHoverRadius: 5,
          yAxisID: 'y1',
          order: 1
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      scales: {
        x: {
          grid: { display: false },
          border: { display: false },
          ticks: { font: { size: 10.5 }, maxRotation: 0, autoSkip: true, maxTicksLimit: 12 }
        },
        y: {
          position: 'left',
          grid: { color: '#eef2f7', drawTicks: false },
          border: { display: false },
          ticks: { callback: v => o.barTick(v), font: { size: 10.5 } },
          title: { display: true, text: o.barAxis, color: '#94a3b8', font: { size: 10, weight: '600' } }
        },
        y1: {
          position: 'right',
          grid: { display: false },
          border: { display: false },
          ticks: { precision: 0, callback: v => (o.lineTick ? o.lineTick(v) : fmtNum.format(v)), font: { size: 10.5 } },
          title: { display: true, text: o.lineAxis, color: '#94a3b8', font: { size: 10, weight: '600' } }
        }
      },
      plugins: {
        legend: {
          display: true,
          position: 'top',
          align: 'end',
          labels: { padding: 16, font: { size: 11 }, color: '#475569' }
        },
        tooltip: {
          callbacks: {
            label: ctx => ctx.datasetIndex === 0
              ? ` ${o.barLabel}: ${o.barTooltip(ctx.parsed.y)}`
              : ` ${o.lineLabel}: ${o.lineTooltip(ctx.parsed.y)}`
          }
        }
      }
    }
  });
}

/* ------------------------------------------------------------------ */
/* Charts are created lazily when their tab is first opened.           */
/* ------------------------------------------------------------------ */
const initializers = {};

initializers.customers = function () {
  barChart('chart-age', D.customers.age.labels, D.customers.age.values, {
    horizontal: false, valueLabels: false
  });
  barChart('chart-segment', D.customers.segment.labels, D.customers.segment.values, {
    colors: D.customers.segment.labels.map((_, i) => PALETTE[i % PALETTE.length])
  });
  doughnut('chart-gender', D.customers.gender.labels, D.customers.gender.values,
    ['#2563eb', '#0d9488'], fmtNum.format(D.meta.customers), 'customers');
  barChart('chart-primary', D.customers.primaryChannel.labels, D.customers.primaryChannel.values, {
    colors: D.customers.primaryChannel.labels.map(l => CH_COLORS[l] || '#0d9488')
  });
  barChart('chart-frequency', D.customers.frequency.labels, D.customers.frequency.values, {
    colors: ['#0d9488', '#2563eb', '#f59e0b', '#8b5cf6']
  });
  barChart('chart-income', D.customers.income.labels, D.customers.income.values, {
    horizontal: false, color: '#2563eb', xTitle: 'Monthly income band (BND)'
  });
};

initializers.locations = function () {
  barChart('chart-district', D.locations.district.labels, D.locations.district.values, {
    horizontal: false,
    colors: D.locations.district.labels.map((_, i) => PALETTE[i % PALETTE.length])
  });
  doughnut('chart-urbanity', D.locations.urbanity.labels, D.locations.urbanity.values,
    ['#0d9488', '#f59e0b', '#64748b'], fmtNum.format(D.meta.locations), 'locations');
  barChart('chart-areas', D.locations.topAreas.labels, D.locations.topAreas.values, {
    color: '#2563eb'
  });
  const d = D.locations.districtUrbanity;
  new Chart(document.getElementById('chart-district-urbanity'), {
    type: 'bar',
    data: {
      labels: d.labels,
      datasets: [
        { label: 'Urban', data: d.urban, backgroundColor: '#0d9488', borderRadius: 4, borderSkipped: false, barPercentage: 0.62, categoryPercentage: 0.82 },
        { label: 'Suburban', data: d.suburban, backgroundColor: '#f59e0b', borderRadius: 4, borderSkipped: false, barPercentage: 0.62, categoryPercentage: 0.82 },
        { label: 'Rural', data: d.rural, backgroundColor: '#64748b', borderRadius: 4, borderSkipped: false, barPercentage: 0.62, categoryPercentage: 0.82 }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { stacked: true, grid: { display: false }, border: { display: false }, ticks: { font: { size: 10.5 } } },
        y: { stacked: true, grid: { color: '#eef2f7', drawTicks: false }, border: { display: false }, ticks: { precision: 0, font: { size: 10.5 } } }
      },
      plugins: {
        legend: { position: 'top', align: 'end', labels: { padding: 14, font: { size: 11 }, color: '#475569' } },
        tooltip: { callbacks: { label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y}` } }
      }
    }
  });
};

initializers.merchant = function () {
  barChart('chart-weight', D.merchant.weights.labels, D.merchant.weights.values, {
    colors: D.merchant.weights.labels.map(l => CAT_COLORS[l] || '#0d9488'),
    tooltipFmt: v => ` Weight: ${v} of 100`,
    valueFmt: v => `${v}`
  });
  const r = D.merchant.ranges;
  new Chart(document.getElementById('chart-range'), {
    type: 'bar',
    data: {
      labels: r.labels,
      datasets: [{
        data: r.values,
        backgroundColor: r.labels.map(l => CAT_COLORS[l] || '#0d9488'),
        borderRadius: 6,
        borderSkipped: false,
        barPercentage: 0.6,
        categoryPercentage: 0.84
      }]
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      layout: { padding: { right: 12 } },
      scales: {
        x: {
          beginAtZero: true,
          grid: { color: '#eef2f7', drawTicks: false },
          border: { display: false },
          ticks: { callback: v => fmtBND.format(v), font: { size: 10.5 } }
        },
        y: { grid: { display: false }, border: { display: false }, ticks: { font: { size: 11 } } }
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => ` Typical range: ${fmtBND.format(ctx.raw[0])} – ${fmtBND.format(ctx.raw[1])}`
          }
        }
      }
    }
  });
};

initializers.payment = function () {
  const cv = D.payment.countValue;
  comboChart('chart-channel-combo', cv.labels, cv.counts, cv.values, {
    barLabel: 'Transactions',
    lineLabel: 'Total value',
    barColor: 'rgba(13,148,136,.78)',
    lineColor: '#f59e0b',
    barAxis: 'Transactions',
    lineAxis: 'Total value (BND)',
    barTick: v => fmtNum.format(v),
    lineTick: v => compactBND(v),
    barTooltip: v => fmtNum.format(v),
    lineTooltip: v => fmtBND2.format(v)
  });
  const s = D.payment.success;
  barChart('chart-success', s.labels, s.values, {
    colors: s.labels.map(l => CH_COLORS[l] || '#0d9488'),
    xMin: 90,
    xMax: 100,
    xPrecision: 0,
    xTickFmt: v => v + '%',
    valueFmt: v => v.toFixed(1) + '%',
    tooltipFmt: v => ` ${v.toFixed(1)}% successful`
  });
};

initializers.transactions = function () {
  const m = D.transactions.monthly;
  comboChart('chart-monthly', m.labels, m.values, m.counts, {
    barLabel: 'Total value',
    lineLabel: 'Transactions',
    barColor: 'rgba(13,148,136,.78)',
    lineColor: '#f59e0b',
    barAxis: 'Total value (BND)',
    lineAxis: 'Transactions',
    barTick: v => compactBND(v),
    lineTick: v => fmtNum.format(v),
    barTooltip: v => fmtBND2.format(v),
    lineTooltip: v => fmtNum.format(v)
  });
  barChart('chart-cat-count', D.transactions.categoryCount.labels, D.transactions.categoryCount.values, {
    colors: D.transactions.categoryCount.labels.map(l => CAT_COLORS[l] || '#0d9488')
  });
  barChart('chart-cat-value', D.transactions.categoryValue.labels, D.transactions.categoryValue.values, {
    colors: D.transactions.categoryValue.labels.map(l => CAT_COLORS[l] || '#0d9488'),
    valueFmt: v => fmtBND.format(v),
    tooltipFmt: v => ` ${fmtBND2.format(v)}`,
    rightPadding: 100
  });
  barChart('chart-value-bins', D.transactions.valueBins.labels, D.transactions.valueBins.values, {
    horizontal: false, color: '#2563eb'
  });
  barChart('chart-hours', D.transactions.hours.labels, D.transactions.hours.values, {
    horizontal: false,
    color: '#0d9488',
    valueLabels: false,
    yTickFmt: v => fmtNum.format(v)
  });
  doughnut('chart-status', D.transactions.status.labels, D.transactions.status.values,
    ['#0d9488', '#ef4444', '#f59e0b'], fmtNum.format(D.meta.transactions), 'transactions');
  doughnut('chart-device', D.transactions.device.labels, D.transactions.device.values,
    ['#2563eb', '#0d9488', '#f59e0b'], fmtNum.format(D.meta.transactions), 'transactions');
};

const tabs = document.querySelectorAll('.tab');
const panels = document.querySelectorAll('.panel');
const started = {};

function showTab(name) {
  tabs.forEach(t => t.classList.toggle('active', t.dataset.tab === name));
  panels.forEach(p => p.classList.toggle('active', p.id === 'panel-' + name));
  if (!started[name]) {
    started[name] = true;
    initializers[name]();
  }
}

tabs.forEach(tab => tab.addEventListener('click', () => showTab(tab.dataset.tab)));
showTab('customers');
</script>
</body>
</html>
"""

payment_rows = "\n".join(
    f"<tr><td>{row['payment_channel']}</td><td class=\"mono\">{row['channel_id']}</td>"
    f"<td>{row['channel_description']}</td></tr>"
    for row in payment_data["rows"]
)

html = (
    html.replace("__CHART_TAG__", chart_tag)
    .replace("__TOTAL_SHORT__", f"{total_value / 1000:.0f}K")
    .replace("__N_CUSTOMERS__", f"{len(customers):,}")
    .replace("__N_LOCATIONS__", f"{len(locations):,}")
    .replace("__N_MERCHANTS__", f"{len(merchant_categories):,}")
    .replace("__N_CHANNELS__", f"{len(payment_channels):,}")
    .replace("__N_TRANSACTIONS__", f"{len(transactions):,}")
    .replace("__KPI_CUSTOMERS__", kpi_customers)
    .replace("__KPI_LOCATIONS__", kpi_locations)
    .replace("__KPI_MERCHANT__", kpi_merchant)
    .replace("__KPI_PAYMENT__", kpi_payment)
    .replace("__KPI_TRANSACTIONS__", kpi_transactions)
    .replace("__PAYMENT_ROWS__", payment_rows)
    .replace("__DATA_JSON__", json.dumps(DATA, ensure_ascii=False))
)

output = BASE / "data_visualisations.html"
output.write_text(html, encoding="utf-8")
print(f"Wrote {output} ({output.stat().st_size / 1024:.0f} KB)")
