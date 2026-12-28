# Data contract and provenance

The archived input is a user-supplied, **synthetic** Superstore extract created by a Faker/random generator. The source CSV contains 878 rows × 25 columns, with no missing fields or exact duplicate rows; Order ID is unique. The original generator attempted 1,000 orders but appended records only in the `else` branch (stock ≥ 10), silently excluding low-stock rows. It also used `discount / 1000` even though Discount already represents a fraction. All archived results describe the retained synthetic values as recorded, not reconstructed intended sales. The corrected generator creates an independent, deterministic dataset.

The public CSV `sample_data/superstore_synthetic_sanitized.csv` is a reduced copy of the actual supplied synthetic dataset with surrogate order IDs; customer names, customer IDs, supplier names and emails, product IDs, product names, city and state are excluded. The Power BI-ready file is generated from the public sanitized copy.

| Input column | Output field | Meaning |
|---|---|---|
| Order ID | order_key | Unique one-row-per-order grain; surrogate replaces the actual ID |
| Order Date | order_date | dd-mm-yyyy input; ISO output |
| Ship Date | ship_date | dd-mm-yyyy input; ISO output |
| Customer Segment | segment | Business classification |
| Category | category | Product category |
| Region | region | Broad region |
| Sales Amount | recorded_sales | Recorded amount across all statuses |
| Cost Price | recorded_cost | Corresponding recorded order cost |
| Profit | recorded_profit | Recorded sales minus recorded cost |
| Delivery Status | status | Delivered, Returned, Cancelled or Pending |
| Stock Left | stock_left | Stock value recorded on an order row |
| Auto Reorder | auto_reorder | Yes/No flag |
| Reorder Quantity | reorder_quantity | Quantity recorded on an order row |

Extra fields retained in the sanitized EDA copy (not needed for the fact export): Quantity, Unit Price, Discount (fraction), Payment Mode. Derived fields: order_month (YYYY-MM) and order_to_ship_days. Source currency is unspecified. No actual transactional or customer data is represented. Shipping dates exist even for cancelled or pending orders in this synthetic generation, so order-to-ship values are descriptive only. Stock metrics count order rows, not unique SKU snapshots.
