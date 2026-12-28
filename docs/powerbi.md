# Power BI Desktop rebuild instructions

**Status:** the original `.pbix` has not been supplied. A new native PBIP/PBIR project is included and passed Microsoft's static report validation (0 errors, 0 warnings). The project owner opened it in Windows Power BI Desktop; screenshots show all three rendered pages, filtered views and headline totals consistent with the archived synthetic snapshot at displayed precision. Desktop refresh and DAX execution have not been independently automated; no separate `.pbix` export has been verified.

See the actual Desktop screenshots: [Executive overview (East)](screenshots/powerbi-executive-east.png), [Categories & segments (all data)](screenshots/powerbi-categories-segments.png), and [Fulfilment & inventory (Electronics)](screenshots/powerbi-fulfilment-electronics.png).

## Open the native project

1. Clone/download the complete repository (not just the .pbip file). Use a recent supported Power BI Desktop on Windows.
2. Open `powerbi/AnalytIQ.pbip`. Keep the Report and SemanticModel folders alongside it.
3. Select Refresh. The model uses an embedded sanitized synthetic extract by default. To use a replacement export, choose Transform data → Manage Parameters → DataFilePath and set the absolute path to an `orders_for_powerbi.csv` with the same schema; Close & Apply.
4. Confirm all three pages render, slicers update the visuals, and the overview totals match the unfiltered numbers below. Save as PBIX locally once the report is verified, if desired. Do not publish a replacement dataset without reviewing its content.

Microsoft references: [PBIP](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview), [PBIR](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report), and [semantic model files](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset).

## Independent manual rebuild
The following instructions are available if the native project needs to be repaired in Desktop.

1. In Windows Power BI Desktop, choose Get Data → Text/CSV and import the bundled `sample_data/orders_for_powerbi.csv`. This is generated from the supplied synthetic snapshot, with direct identifiers removed. Alternatively run the Python pipeline on an authorized source CSV and use `artifacts/local/orders_for_powerbi.csv`.
2. Rename the table **FactOrders**. Set order_key to whole number; order_date and ship_date to Date; recorded_sales, recorded_cost, and recorded_profit to decimal/fixed decimal number; stock_left and reorder_quantity to whole number; remaining dimensions to Text. Disable automatic date/time where practical.
3. Create a date dimension and mark it as a date table:

```dax
Date =
ADDCOLUMNS (
    CALENDAR ( MIN ( FactOrders[order_date] ), MAX ( FactOrders[order_date] ) ),
    "Year", YEAR ( [Date] ),
    "Month", FORMAT ( [Date], "YYYY-MM" ),
    "YearMonthSort", YEAR ( [Date] ) * 100 + MONTH ( [Date] )
)
```

Sort Date[Month] by Date[YearMonthSort]. Relationship: Date[Date] (1) → FactOrders[order_date] (*), single filter direction, active. One row per order in this specific data extract. Use a single table with a date dimension for this small model; expand to conformed dimensions when scale/grain require it.

## Measures (create separately)

```dax
Orders = DISTINCTCOUNT ( FactOrders[order_key] )
Recorded Sales = SUM ( FactOrders[recorded_sales] )
Recorded Profit = SUM ( FactOrders[recorded_profit] )
Recorded Margin % = DIVIDE ( [Recorded Profit], [Recorded Sales] )
Delivered Orders = CALCULATE ( [Orders], KEEPFILTERS ( FactOrders[status] = "Delivered" ) )
Delivered Order % = DIVIDE ( [Delivered Orders], [Orders] )
Returned or Cancelled Orders =
    CALCULATE ( [Orders], KEEPFILTERS ( FactOrders[status] IN { "Returned", "Cancelled" } ) )
Return or Cancel % = DIVIDE ( [Returned or Cancelled Orders], [Orders] )
Delivered Recorded Sales =
    CALCULATE ( [Recorded Sales], KEEPFILTERS ( FactOrders[status] = "Delivered" ) )
Delivered Recorded Profit =
    CALCULATE ( [Recorded Profit], KEEPFILTERS ( FactOrders[status] = "Delivered" ) )
Mean Order to Ship Days = AVERAGE ( FactOrders[order_to_ship_days] )
Stock Zero Rows = CALCULATE ( [Orders], KEEPFILTERS ( FactOrders[stock_left] = 0 ) )
Auto Reorder Rows = CALCULATE ( [Orders], KEEPFILTERS ( FactOrders[auto_reorder] = "Yes" ) )
```

Format margin and rate measures as percentages (DAX ratios are 0–1). Format monetary measures as decimals without a currency symbol until source currency is confirmed.

## Report pages

- **Executive overview:** cards (orders, recorded sales, profit, weighted margin, delivered rate), monthly line chart with recorded and delivered subset, category/region bar chart, date/region/category slicers.
- **Category & segment:** bar charts ranked by recorded profit and weighted margin, matrix by category and customer segment. Add slicers and conditional formatting for margins.
- **Operations:** status counts, return/cancel share, average order-to-ship days, stock-zero order rows and auto-reorder order rows. Avoid interpreting row-level stock counts as unique SKU inventory, and do not confuse ship lag with customer delivery duration.

## Verify before sharing

Compare totals with `reports/original_snapshot.json` and SQL queries (unfiltered original snapshot: 878 orders; 12,321,779.78 recorded sales; 3,002,066.21 recorded profit; 24.36% margin). Filter for one category and compare the counts, sums and margin. Confirm dates and month sort order, check empty filters, verify delivered measures under a status slicer, and remove all unnecessary identifiers. Save a copy locally with the authorized data, then export screenshots for the repository only if safe for public viewing. If a `.pbix` is shared publicly, treat its embedded imported rows as publicly redistributed data; aggregate-only report files are safer. Never upload customer names or supplier emails.
