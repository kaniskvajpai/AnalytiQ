-- Run on artifacts/local/analytics.sqlite created by the Python pipeline.
-- Recorded revenue covers all statuses; do not equate it with recognized revenue.
SELECT COUNT(*) AS orders,
       ROUND(SUM(recorded_sales),2) AS recorded_sales,
       ROUND(SUM(recorded_profit),2) AS recorded_profit,
       ROUND(100.0*SUM(recorded_profit)/NULLIF(SUM(recorded_sales),0),2) AS margin_pct
FROM fact_orders;

SELECT category, COUNT(*) AS orders, ROUND(SUM(recorded_sales),2) AS recorded_sales,
       ROUND(SUM(recorded_profit),2) AS recorded_profit,
       ROUND(100.0*SUM(recorded_profit)/NULLIF(SUM(recorded_sales),0),2) AS margin_pct
FROM fact_orders GROUP BY category ORDER BY recorded_profit DESC;

SELECT order_month, COUNT(*) AS orders, ROUND(SUM(recorded_sales),2) AS recorded_sales,
       ROUND(SUM(CASE WHEN status='Delivered' THEN recorded_sales ELSE 0 END),2) AS delivered_recorded_sales
FROM fact_orders GROUP BY order_month ORDER BY order_month;

SELECT status, COUNT(*) AS orders,
       ROUND(100.0*COUNT(*)/(SELECT COUNT(*) FROM fact_orders),2) AS order_pct
FROM fact_orders GROUP BY status ORDER BY orders DESC;

SELECT region, segment, COUNT(*) AS orders,
       ROUND(AVG(order_to_ship_days),2) AS mean_order_to_ship_days,
       SUM(CASE WHEN stock_left=0 THEN 1 ELSE 0 END) AS stock_zero_rows
FROM fact_orders GROUP BY region, segment ORDER BY orders DESC;
