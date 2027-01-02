# KPI catalog

Amounts use signed integer 1/10000 GBP, displayed as rounded pounds and pence. This dataset does **not** contain cost, profit, audited revenue, actual refund settlements, verified AOV order totals excluding fees, or carrier data.

| Metric | Definition |
|---|---|
| Gross booked value | Sum of quantity×price for positive quantity, price >0, non-C-prefixed invoices. Source fee/service codes are included if matching. |
| Cancellation value | Absolute sum for negative quantity, price >0, C-prefixed invoices. Not confirmed customer refunds. |
| Net booked value | Gross booked value minus cancellation value. |
| Other adjustment | Other signed price/quantity combinations, excluded from gross and net; retained as source lines. |
| Sale invoices | Distinct InvoiceNo among sale-classified lines. |
| Known sale customers | Distinct nonmissing customer tokens among sale lines (missing IDs not imputed). |
| Average booked invoice | Gross booked value / distinct sale invoices. |
| Cancellation value % | Cancellation value / gross booked value; not order return rate. |
| Duplicate candidates | Exact equivalent invoice/stock/description/quantity/date/price/customer/country records after first in source order. Retained because no line identifier proves duplication. |
| Missing customer | Source rows without known customer number; no fictitious ID. |
| Zero price | Retained at zero booked value. |
| Quarantine | Missing mandatory transaction fields or invalid quantity/price/timestamp. Zero rows in this exact input after structural checks; quality flags still significant. |
| Recorded lines | Accepted transaction lines, not number of orders. |

Country, month and source line class are slicers. Top-product visual uses top ten dense-rank positions with ties; source fee and manual codes can appear. Product dimension canonical labels select actual frequent sale descriptions, not invented categories. Dec 2011 ends on the 9th, so it is partial and should not be compared to complete months without accounting for coverage.
