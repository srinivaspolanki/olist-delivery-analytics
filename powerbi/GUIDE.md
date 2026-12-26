# Build the Power BI report

The `data` folder holds clean tables, so there is nothing to transform. Follow the steps in order.

## 1. Import the tables
1. Open Power BI Desktop and choose **Blank report**.
2. Select **Home > Get data > Text/CSV** and pick `fact_orders.csv` from `powerbi/data`.
3. Set **File origin** to `65001: Unicode (UTF-8)`, then select **Load**.
4. Repeat for `fact_order_items`, `dim_sellers`, `dim_date`, `dim_state` and `sales_forecast`.

## 2. Connect the tables
Open **Model view**. Delete any relationship Power BI made by itself, then drag to create these four:

| From (one) | To (many) |
|---|---|
| `dim_date[date]` | `fact_orders[purchase_date]` |
| `dim_state[state]` | `fact_orders[customer_state]` |
| `fact_orders[order_id]` | `fact_order_items[order_id]` |
| `dim_sellers[seller_id]` | `fact_order_items[seller_id]` |

Keep every cross-filter direction as **Single**. `sales_forecast` stays unconnected.

## 3. Set up dates and sorting
1. Right-click `dim_date` and choose **Mark as date table**, using the `date` column.
2. Select `dim_date[month_name]`, then **Column tools > Sort by column > month_order**.
3. Select `fact_orders[delivery_timing]`, then **Sort by column > timing_order**.

## 4. Add the measures
1. Open **DAX query view** (the DAX icon on the left).
2. Paste everything from `measures.dax` and select **Run**.
3. Compare the result with this table:

| Measure | Expected |
|---|---|
| Sales and Item Sales | 13,449,529.68 |
| Orders | 97,910 |
| Average Order Value | 137.37 |
| Delivered Orders | 96,203 |
| Late Orders | 6,531 |
| Late Rate | 0.0679 |
| Average Delivery Days | 12.54 |
| Average Review | 4.12 |
| Bad Review Rate | 0.1385 |
| Missed Handover Rate | 0.0892 |

4. If they match, select **Update model with changes** to save the measures.
5. Format the rates as percentages, and Sales as currency (Brazilian real).

If your version has no DAX query view, add each measure with **New measure**. Use the text after `MEASURE`, without the table name in front.

If **Item Sales** is different but **Sales** is right, check the relationship between the two fact tables.

## 5. Apply the colors
Select **View > Themes > Browse for themes** and choose `theme.json`.

## 6. Build three pages

Put two slicers at the top of the first two pages: `dim_date[month_start]` and `dim_state[state_name]`.

### Overview
| Visual | Fields |
|---|---|
| 6 cards | Sales, Orders, Average Order Value, Late Rate, Average Review, Bad Review Rate |
| Column chart | X: `dim_date[month_name]`, Y: Sales |
| Bar chart, top 10 | Y: `fact_order_items[category]`, X: Item Sales |

### Delivery performance
| Visual | Fields |
|---|---|
| Line chart | X: `dim_date[month_name]`, Y: Late Rate, plus an average line from the Analytics pane |
| Column chart | X: `fact_orders[delivery_timing]`, Y: Bad Review Rate. Filter out `Not delivered` |
| Stacked bar chart | Y: `fact_orders[delivery_status]`, X: Average Dispatch Days and Average Transit Days. Filter out `Not delivered` |
| Bar chart | Y: `dim_state[state_name]`, X: Late Rate |

### Sellers and regions
| Visual | Fields |
|---|---|
| Bar chart, top 12 by Late Orders | Y: `fact_orders[route]`, X: Late Orders, tooltip: Late Rate |
| Scatter chart | Values: `seller_name`, X: `shipped_late_pct`, Y: `bad_review_pct`, Legend: `status`. Set both to **Don't summarize** and filter out `Under 30 orders` |
| Table | `seller_name`, `seller_city`, `status`, `delivered_orders`, `late_rate_pct`, `bad_review_pct`, `health_score` |
| Line chart | X: `sales_forecast[month]`, Y: `actual_sales`, `forecast_sales`, `forecast_low`, `forecast_high` |

The seller columns cover the full period, so the date slicer doesn't change them. That is why this page has no slicers.

## 7. Save
Save the file as `olist_report.pbix` in this folder.
