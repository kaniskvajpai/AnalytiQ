"""Interactive AnalytIQ portfolio dashboard. Run: streamlit run app.py"""
from pathlib import Path
import pandas as pd
import streamlit as st
from analytiq.pipeline import clean, metrics

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title="AnalytIQ — Superstore",layout="wide")
st.title("AnalytIQ · Retail intelligence")
st.caption("Synthetic Superstore portfolio project | Exploratory data analysis and operations dashboard")
st.info("Archived synthetic data. Recorded sales include all statuses; they are not recognized revenue. The original generator omitted low-stock orders and used incorrect discount math; see the README. No real company or customer performance is claimed.")

@st.cache_data
def load_data():
    return clean(pd.read_csv(ROOT/"sample_data"/"superstore_synthetic_sanitized.csv"))

data=load_data()
with st.sidebar:
    st.header("Explore")
    period=st.date_input("Order date range",(pd.to_datetime(data.order_date.min()).date(),pd.to_datetime(data.order_date.max()).date()))
    fields={"category":"Category","region":"Region","segment":"Customer segment","status":"Order status"}
    filters={col:st.multiselect(label,sorted(data[col].unique()),default=sorted(data[col].unique())) for col,label in fields.items()}
    st.caption("All filters apply to the dashboard. No personal identifiers are displayed.")
filtered=data.copy()
if isinstance(period,(tuple,list)) and len(period)==2:
    filtered=filtered[filtered.order_date.between(str(period[0]),str(period[1]))]
for col,values in filters.items():
    filtered=filtered[filtered[col].isin(values)]
if filtered.empty:
    st.warning("No orders match these filters. Adjust the date range or selections.")
    st.stop()
m=metrics(filtered)
st.caption(f"{m['orders']:,} synthetic orders in current selection · monetary units unspecified")
cols=st.columns(5)
cols[0].metric("Recorded sales",f"{m['recorded_sales']:,.2f}")
cols[1].metric("Recorded profit",f"{m['recorded_profit']:,.2f}")
cols[2].metric("Weighted margin",f"{m['recorded_profit_margin_pct']:.2f}%" if m["recorded_profit_margin_pct"] is not None else "N/A")
cols[3].metric("Delivered order %",f"{m['delivered_order_pct']:.2f}%")
cols[4].metric("Return / cancel %",f"{m['returned_or_cancelled_pct']:.2f}%")
a,b=st.columns(2)
with a:
    st.subheader("Recorded sales over time")
    period_sales=filtered.groupby("order_month").recorded_sales.sum().rename("Recorded sales")
    delivered=filtered[filtered.status.eq("Delivered")].groupby("order_month").recorded_sales.sum().rename("Delivered recorded sales")
    st.line_chart(pd.concat([period_sales,delivered],axis=1).fillna(0))
with b:
    st.subheader("Recorded profit by category")
    st.bar_chart(filtered.groupby("category").recorded_profit.sum().sort_values(ascending=False))
a,b=st.columns(2)
with a:
    st.subheader("Regional performance")
    perf=filtered.groupby("region").agg(orders=("order_key","count"),recorded_sales=("recorded_sales","sum"),recorded_profit=("recorded_profit","sum"))
    perf["margin_%"]=(perf.recorded_profit/perf.recorded_sales.where(perf.recorded_sales.ne(0))*100)
    st.dataframe(perf.round(2))
with b:
    st.subheader("Status distribution")
    st.bar_chart(filtered.status.value_counts().rename("Orders"))
st.subheader("Customer segment performance")
perf=filtered.groupby("segment").agg(orders=("order_key","count"),recorded_sales=("recorded_sales","sum"),recorded_profit=("recorded_profit","sum"))
st.dataframe(perf.round(2))
st.subheader("Operational quality caveat")
x,y,z=st.columns(3)
x.metric("Mean order-to-ship days",f"{m['mean_order_to_ship_days']:.2f}")
y.metric("Stock-zero order rows",m["stock_zero_rows"])
z.metric("Auto-reorder order rows",m["auto_reorder_rows"])
st.caption("Shipping dates also exist for non-delivered statuses in this synthetic generator. Ship lag is not delivery duration; stock-zero order rows are not a physical inventory count. Review underlying generator limitations before drawing conclusions.")
st.download_button("Download filtered aggregate summary",pd.DataFrame([m]).to_csv(index=False),"filtered_summary.csv","text/csv")
