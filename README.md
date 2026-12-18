# COVID-19 Country Explorer

A small web app that shows COVID-19 figures for every country, charts them, and lets a logged-in
user search, manage and ask an AI questions about the data. Made for CST1510 (CW2).

**Live app:** https://asp-covid-app.streamlit.app/

**Data:** COVID-19 totals per country from the disease.sh API, https://disease.sh/v3/covid-19/countries
(country, continent, cases, deaths, recovered, tests, population, active).

## Run it

```
python -m pip install -r requirements.txt
python fetch_data.py        # get the data from the API and save DATA/raw.csv (Week 8)
python load_data.py         # put it in the database (Week 10) - the app also does this itself if needed
streamlit run main.py       # start the app
```

The **first account you register is the admin**: only the admin can use the Manage page.

To use the Ask AI page, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and put your
key in it (never upload that file). Without a key the rest of the app still works.

Run the tests with `python -m pytest`. They need no internet and no API key.

## What is in it

| File | Job |
|---|---|
| `fetch_data.py` | gets the data from the API and saves `DATA/raw.csv` |
| `load_data.py` | copies the CSV into the database |
| `main.py` | home page: register and log in |
| `pages/1_Data.py` | view, search, filter and sort the data |
| `pages/2_Dashboard.py` | metrics and charts: which continent has the highest average; one-country view and highest death rates |
| `pages/3_Manage.py` | add, edit and delete rows (admin only) |
| `pages/4_Ask_AI.py` | chat with an AI about the data |
| `app_model/db.py` | connects to the SQLite database |
| `app_model/schema.py` | creates the users table |
| `app_model/users.py` | bcrypt password hashing, register, login, user SQL |
| `app_model/records.py` | read, search, add, edit and delete the data (parameterised SQL); `RecordStore` class |
| `app_model/country.py` | `Country` class: one country's figures, with death rate, recovery rate and cases per million |
| `app_model/session.py` | remembers who is logged in |
| `app_model/ai.py` | builds a summary of the data and asks the AI |
| `tests/test_project.py` | automatic checks |

## Security

- Passwords are hashed with bcrypt (salted); plain passwords are never stored.
- Every SQL value goes through a `?` placeholder; column names are checked against the real list, so SQL injection is blocked.
- Pages need a login; changing data needs the admin role.
- The API key and the database are kept out of GitHub by `.gitignore`.
