"""
pages/2_Dashboard.py - Week 11: numbers and charts about the data.

My question: which group has the highest average value?
(Choose the group column and the value column in the sidebar.)
"""

import streamlit as st

from app_model.country import make_countries
from app_model.db import connect_database
from app_model.records import ensure_records, get_all_records
from app_model.session import require_login

st.set_page_config(page_title="Dashboard", layout="wide")
require_login()

st.title("Dashboard")
conn = connect_database()
ensure_records(conn)          # build the table if missing
df = get_all_records(conn)
conn.close()
all_rows = df.copy()          # full table for the country section

if df.empty:
    st.info("The database is empty. Run `python load_data.py` in the terminal first.")
    st.stop()

# choose what to look at
text_columns = list(df.select_dtypes(exclude="number").columns)
number_columns = [c for c in df.select_dtypes("number").columns if c != "row_id"]

# default to continent, not country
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

# One country at a time (Country class)
if {"country", "continent", "cases", "deaths"}.issubset(all_rows.columns):
    countries = make_countries(all_rows)                 # a list of Country objects, one per row
    by_name = {c.name: c for c in countries}

    st.subheader("Look at one country")
    name = st.selectbox("Country", sorted(by_name), index=sorted(by_name).index("UK") if "UK" in by_name else 0)
    country = by_name[name]                              # one Country object
    st.write(country.summary())
    m1, m2, m3 = st.columns(3)
    m1.metric("Death rate", f"{country.death_rate()}%")
    m2.metric("Recovery rate", f"{country.recovery_rate()}%")
    m3.metric("Cases per million people", f"{country.cases_per_million():,.0f}")

    st.subheader("Highest death rate (countries with at least 10,000 cases)")
    big = [c for c in countries if c.cases >= 10_000]
    top = sorted(big, key=lambda c: c.death_rate(), reverse=True)[:10]
    st.bar_chart({c.name: c.death_rate() for c in top})
