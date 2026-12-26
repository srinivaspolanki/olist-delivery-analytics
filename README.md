# How much do late deliveries hurt customer reviews?

An end-to-end analysis of about 99,000 real orders from Olist, a Brazilian online marketplace, using PostgreSQL, Python and an interactive dashboard.

**[Open the live dashboard](https://srinivaspolanki.github.io/olist-delivery-analytics/dashboard/)**

[![Dashboard overview](dashboard/screenshots/overview.png)](https://srinivaspolanki.github.io/olist-delivery-analytics/dashboard/)

## Key findings

| Finding | Evidence |
|---|---|
| **Late deliveries go with far worse reviews** | Late orders average 2.27 stars, on-time orders 4.29. Bad reviews rise from 9% to 62% |
| **Most delays happen in transit** | In 72% of late orders, the seller had shipped on time |
| **One route stands out** | São Paulo to Rio de Janeiro is late 14.2% of the time and causes 18% of all late orders |
| **A few sellers cause many of the missed deadlines** | 50 sellers (1.7%) account for 41% of missed handovers to the carrier |
| **The review survey goes out too early** | 74% of late customers are asked for a review before their parcel arrives |

The link between lateness and bad reviews holds after controlling for price, freight, number of items, category and state. This is observational data, so it shows a strong link rather than proof of cause.

**Recommendations:** see the [one-page business summary](reports/business_summary.md).

## What's in the project

| Part | Where |
|---|---|
| Interactive web dashboard | [Live page](https://srinivaspolanki.github.io/olist-delivery-analytics/dashboard/), or open `dashboard/index.html` on your computer |
| Analysis notebook: statistics, model, forecast | [`notebooks/olist_analysis.ipynb`](notebooks/olist_analysis.ipynb) |
| SQL: schema, clean tables, analysis | [`sql/`](sql) |
| Results of every SQL query | [`reports/sql_results/`](reports/sql_results) |
| Charts | [`reports/figures/`](reports/figures) |
| Power BI tables, measures and guide | [`powerbi/`](powerbi) |

![Delivery page](dashboard/screenshots/delivery.png)

## How it works

1. **Load:** nine CSV files go into PostgreSQL unchanged, with keys and a row-count check against each file.
2. **Clean:** SQL builds one table with a row per order and one with a row per item. Items, payments and reviews are each reduced to one row per order before joining, so sales are never counted twice.
3. **Analyze:** SQL answers the sales, delivery, review and seller questions using CTEs and window functions.
4. **Test and predict:** Python runs the statistical tests, the bad-review model and the sales forecast.
5. **Present:** the results feed the web dashboard and the Power BI tables.

### Bad-review model
Trained on orders up to April 2018 and tested on the 25,242 orders from the next four months.

| Prediction made | AUC | Bad reviews reached by contacting the riskiest 10% |
|---|---|---|
| When the parcel ships | 0.67 | 27% |
| When the survey goes out | 0.73 | 37% |

Many late customers are surveyed before delivery, so using the final delivery date would leak future information. The model only uses facts known on the day of each prediction.

### Sales forecast
About R$858K a month for September to November 2018. The method missed by 10% on average when tested on hidden months. Twenty months of data is too short to learn yearly patterns such as Black Friday.

## Definitions
- **Sales:** product price without freight, leaving out canceled and unavailable orders.
- **Late:** delivered on a date after the promised date. Comparing dates rather than times matters, because 1,292 orders arrived on the promised day itself.
- **Bad review:** 1 or 2 stars.
- **Period:** orders placed January 2017 to August 2018. The months outside it are almost empty.

All data problems found, and how each was handled, are listed in [`data_quality.csv`](reports/sql_results/data_quality.csv).

## Run it yourself
You need Python 3.13 and PostgreSQL 17.

```
pip install -r requirements.txt
python src/set_password.py
python run_all.py
```

`set_password.py` asks for your PostgreSQL password and saves it to `.env`, which Git ignores. `run_all.py` downloads the data, creates a database called `olist`, and rebuilds every result.

**Warning:** it replaces the `raw` and `analytics` schemas in that database each time.

## Limits
- The data has no carrier names, so it can show which routes are slow but not which carrier is responsible.
- Only about 3% of customers buy again, so the effect of lateness on repeat purchases can't be settled here (p = 0.09).
- The model helps decide who to contact first. It can't reliably predict a single review.

## Data source and license
[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The tables in `powerbi/data`, the SQL results and the numbers inside the dashboard are derived from it and carry the same license.
