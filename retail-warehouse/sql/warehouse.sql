CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS ops;
CREATE TABLE IF NOT EXISTS bronze.transactions(
 source_row BIGINT PRIMARY KEY,period VARCHAR NOT NULL,invoice_no VARCHAR,stock_code VARCHAR,description VARCHAR,
 quantity BIGINT,invoice_ts TIMESTAMP,unit_price_4dp BIGINT,customer_token VARCHAR,country VARCHAR,
 source_sha256 VARCHAR NOT NULL,loaded_at TIMESTAMP NOT NULL);
CREATE TABLE IF NOT EXISTS silver.lines(
 source_row BIGINT PRIMARY KEY,period VARCHAR NOT NULL,invoice_no VARCHAR NOT NULL,stock_code VARCHAR NOT NULL,description VARCHAR,
 quantity BIGINT NOT NULL,invoice_ts TIMESTAMP NOT NULL,unit_price_4dp BIGINT NOT NULL,customer_token VARCHAR,country VARCHAR NOT NULL,
 amount_4dp BIGINT NOT NULL,line_kind VARCHAR NOT NULL,duplicate_candidate BOOLEAN NOT NULL,
 missing_customer BOOLEAN NOT NULL,missing_description BOOLEAN NOT NULL);
CREATE TABLE IF NOT EXISTS silver.quarantine(source_row BIGINT PRIMARY KEY,period VARCHAR NOT NULL,reason VARCHAR NOT NULL);
CREATE TABLE IF NOT EXISTS gold.fact_retail_line(
 line_id BIGINT PRIMARY KEY,date_key INTEGER NOT NULL,period VARCHAR NOT NULL,invoice_no VARCHAR NOT NULL,product_code VARCHAR NOT NULL,
 country_key VARCHAR NOT NULL,customer_key VARCHAR,line_kind VARCHAR NOT NULL,quantity BIGINT NOT NULL,amount_4dp BIGINT NOT NULL,
 gross_4dp BIGINT NOT NULL,cancel_4dp BIGINT NOT NULL,net_4dp BIGINT NOT NULL,duplicate_candidate BOOLEAN NOT NULL);
CREATE TABLE IF NOT EXISTS gold.dim_date(date_key INTEGER PRIMARY KEY,calendar_date DATE NOT NULL,year INTEGER,month_no INTEGER,year_month VARCHAR);
CREATE TABLE IF NOT EXISTS gold.dim_product(product_code VARCHAR PRIMARY KEY,product_label VARCHAR NOT NULL);
CREATE TABLE IF NOT EXISTS gold.dim_country(country_key VARCHAR PRIMARY KEY,country_name VARCHAR NOT NULL);
CREATE TABLE IF NOT EXISTS gold.dim_customer(customer_key VARCHAR PRIMARY KEY);
CREATE TABLE IF NOT EXISTS gold.dim_line_kind(line_kind VARCHAR PRIMARY KEY,explanation VARCHAR NOT NULL);
INSERT INTO gold.dim_line_kind VALUES
 ('sale','Positive quantity, positive price, non-C invoice'),('cancellation','Negative quantity and positive price on C-prefixed invoice'),
 ('zero_price','Zero recorded price (no booked value)'),('adjustment','Other signed quantity/price combinations; not sales or cancellations')
 ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS gold.daily_country(date_key INTEGER NOT NULL,country_key VARCHAR NOT NULL,period VARCHAR NOT NULL,
 line_count BIGINT,gross_4dp HUGEINT,cancel_4dp HUGEINT,net_4dp HUGEINT,adjustment_4dp HUGEINT,missing_customer_lines BIGINT,
 PRIMARY KEY(date_key,country_key));
CREATE TABLE IF NOT EXISTS ops.loaded_batches(period VARCHAR PRIMARY KEY,sha256 VARCHAR NOT NULL,lake_sha256 VARCHAR NOT NULL,source_rows BIGINT NOT NULL,silver_rows BIGINT NOT NULL,
 quarantine_rows BIGINT NOT NULL,gold_rows BIGINT NOT NULL,loaded_at TIMESTAMP NOT NULL);
CREATE TABLE IF NOT EXISTS ops.run_log(run_id VARCHAR PRIMARY KEY,period VARCHAR,started_at TIMESTAMP,finished_at TIMESTAMP,status VARCHAR NOT NULL,
 source_rows BIGINT,inserted_silver BIGINT,inserted_gold BIGINT,quarantine BIGINT,message VARCHAR);
