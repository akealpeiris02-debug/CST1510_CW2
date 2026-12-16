"""
pages/1_Data.py - Week 11: look at the data, search it and sort it.
"""

import streamlit as st

from app_model.db import connect_database
from app_model.records import ensure_records, count_records, get_all_records, get_columns, search_records
from app_model.session import require_login

st.set_page_config(page_title="Data", layout="wide")
require_login()

st.title("Data")
conn = connect_database()
ensure_records(conn)          # builds the table from raw.csv on a fresh deploy

try:
    df = get_all_records(conn)
except Exception:          # the records table does not exist yet
    st.info("The database has no data yet. Run `python load_data.py` in the terminal first.")
    st.stop()

# search
left, right = st.columns([1, 2])
search_column = left.selectbox("Search in column", get_columns(conn))
search_text = right.text_input("Contains")
if search_text:
    df = search_records(conn, search_column, search_text)

# Exercise: a slider that keeps only rows inside a range of one number column
number_columns = [c for c in df.select_dtypes("number").columns if c != "row_id"]
if number_columns and not df.empty:
    slider_column = left.selectbox("Filter by number column", number_columns)
    low, high = float(df[slider_column].min()), float(df[slider_column].max())
    if low < high:
        chosen = right.slider(f"{slider_column} range", low, high, (low, high))
        df = df[df[slider_column].between(*chosen)]

# sort
sort_column = st.selectbox("Sort by", df.columns)
largest_first = st.checkbox("Largest first", value=True)
df = df.sort_values(sort_column, ascending=not largest_first)

st.caption(f"Showing {len(df)} of {count_records(conn)} rows")
st.dataframe(df, hide_index=True)
conn.close()
