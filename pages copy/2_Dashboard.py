"""
pages/2_Dashboard.py - Week 11: numbers and charts about the data.

My question: which group has the highest average value?
(Choose the group column and the value column in the sidebar.)
"""

import streamlit as st

from app_model.db import connect_database
from app_model.records import ensure_records, get_all_records
from app_model.session import require_login

st.set_page_config(page_title="Dashboard", layout="wide")
require_login()

st.title("Dashboard")
conn = connect_database()
ensure_records(conn)          # builds the table from raw.csv on a fresh deploy
df = get_all_records(conn)
conn.close()

if df.empty:
    st.info("The database is empty. Run `python load_data.py` in the terminal first.")
    st.stop()

# choose what to look at
text_columns = list(df.select_dtypes(exclude="number").columns)
number_columns = [c for c in df.select_dtypes("number").columns if c != "row_id"]

# start on the text column with the fewest different values (continent), not one with a value per row (country)
default_group = min(range(len(text_columns)), key=lambda i: df[text_columns[i]].nunique())
category = st.sidebar.selectbox("Group by (text column)", text_columns, index=default_group)
value = st.sidebar.selectbox("Measure (number column)", number_columns)

# filter
choices = sorted(df[category].dropna().unique())
chosen = st.sidebar.multiselect(f"Show these {category} values", choices, default=choices)
df = df[df[category].isin(chosen)].dropna(subset=[value])

if df.empty:
    st.warning("No rows match these filters.")
    st.stop()

# headline numbers
c1, c2, c3 = st.columns(3)
c1.metric("Rows", len(df))
c2.metric(f"Average {value}", round(df[value].mean(), 2))
c3.metric(f"Highest {value}", df[value].max())

# Exercise: answer my question
averages = df.groupby(category)[value].mean().sort_values(ascending=False)
st.success(f"Answer: **{averages.index[0]}** has the highest average {value} ({averages.iloc[0]:.2f}).")

# charts
left, right = st.columns(2)
left.subheader(f"Rows per {category}")
left.bar_chart(df[category].value_counts())
right.subheader(f"Average {value} per {category}")
right.bar_chart(averages)

st.subheader(f"Every row: {value}")
st.line_chart(df[value].reset_index(drop=True))
