"""tests/test_project.py - run with: python -m pytest"""

import pandas as pd
import pytest
import requests

import fetch_data
from app_model.ai import ask_ai, build_data_summary
from app_model.db import connect_database
from app_model.records import (add_record, count_records, delete_record, ensure_records, get_all_records,
                               search_records, table_exists, update_record)
from app_model.schema import create_user_table
from app_model.users import generate_hash, get_user, is_valid_hash, login_user, register_user


def make_db(tmp_path):
    """A fresh, empty database in a temporary folder for each test."""
    conn = connect_database(tmp_path / "test.db")
    create_user_table(conn)
    return conn


def make_records(tmp_path):
    conn = make_db(tmp_path)
    pd.DataFrame({"country": ["France", "Japan"], "cases": [10, 20]}).to_sql("records", conn, index=False)
    return conn


# ---- passwords and users ---------------------------------------------------------

def test_hash_is_not_the_password_and_checks_correctly():
    hashed = generate_hash("longenough1")
    assert hashed != "longenough1"
    assert is_valid_hash("longenough1", hashed)
    assert not is_valid_hash("wrong-password", hashed)


def test_same_password_gives_different_hashes():          # because of the random salt
    assert generate_hash("longenough1") != generate_hash("longenough1")


def test_register_then_login(tmp_path):
    conn = make_db(tmp_path)
    assert register_user(conn, "anna", "longenough1")[0] is True
    assert login_user(conn, "anna", "longenough1")[0] is True


def test_wrong_password_is_refused(tmp_path):
    conn = make_db(tmp_path)
    register_user(conn, "anna", "longenough1")
    assert login_user(conn, "anna", "not-the-password")[0] is False


def test_unknown_user_gets_the_same_message_as_wrong_password(tmp_path):
    conn = make_db(tmp_path)
    register_user(conn, "anna", "longenough1")
    assert login_user(conn, "nobody", "longenough1")[1] == login_user(conn, "anna", "bad-password")[1]


def test_duplicate_username_is_refused(tmp_path):
    conn = make_db(tmp_path)
    register_user(conn, "anna", "longenough1")
    assert register_user(conn, "ANNA", "longenough1")[0] is False


def test_short_and_too_long_passwords_are_refused(tmp_path):
    conn = make_db(tmp_path)
    assert register_user(conn, "anna", "short")[0] is False
    assert register_user(conn, "anna", "x" * 80)[0] is False      # over bcrypt's 72-byte limit, no crash


def test_password_is_not_stored_as_plain_text(tmp_path):
    conn = make_db(tmp_path)
    register_user(conn, "anna", "longenough1")
    assert "longenough1" not in get_user(conn, "anna")[2]


def test_first_user_is_admin_and_later_users_are_not(tmp_path):
    conn = make_db(tmp_path)
    register_user(conn, "first", "longenough1")
    register_user(conn, "second", "longenough1")
    assert get_user(conn, "first")[3] == "admin"
    assert get_user(conn, "second")[3] == "user"


def test_sql_injection_in_login_does_not_work(tmp_path):
    conn = make_db(tmp_path)
    register_user(conn, "anna", "longenough1")
    assert login_user(conn, "anna' OR '1'='1", "anything")[0] is False


# ---- data --------------------------------------------------------------------------

def test_add_update_delete(tmp_path):
    conn = make_records(tmp_path)
    add_record(conn, {"country": "Peru", "cases": 30})
    assert count_records(conn) == 3
    update_record(conn, 1, "cases", 99)
    assert get_all_records(conn).iloc[0]["cases"] == 99
    delete_record(conn, 1)
    assert count_records(conn) == 2


def test_search_finds_a_known_row(tmp_path):
    conn = make_records(tmp_path)
    assert list(search_records(conn, "country", "jap")["country"]) == ["Japan"]


def test_unknown_column_is_blocked(tmp_path):
    conn = make_records(tmp_path)
    with pytest.raises(ValueError):
        search_records(conn, "cases; DROP TABLE records", "x")
    assert table_exists(conn)                      # the table is still there


def test_fresh_database_is_filled_from_the_csv(tmp_path):
    csv = tmp_path / "raw.csv"
    pd.DataFrame({"country": ["A", "B", "C"], "cases": [1, 2, 3]}).to_csv(csv, index=False)
    conn = make_db(tmp_path)
    assert not table_exists(conn)
    assert ensure_records(conn, csv) is True
    assert count_records(conn) == 3
    ensure_records(conn, csv)                      # running it again does not add the rows twice
    assert count_records(conn) == 3


# ---- fetching from the API (the network is faked with monkeypatch) ------------------

class FakeResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def test_get_data_returns_the_json(monkeypatch):
    fake = [{"country": "France", "continent": "Europe", "cases": 5}]
    monkeypatch.setattr(fetch_data.requests, "get", lambda url, params, timeout: FakeResponse(fake))
    assert fetch_data.get_data("http://fake", {}) == fake


def test_get_data_returns_none_when_the_network_fails(monkeypatch):
    def broken(url, params, timeout):
        raise requests.ConnectionError("no internet")
    monkeypatch.setattr(fetch_data.requests, "get", broken)
    assert fetch_data.get_data("http://fake", {}) is None


def test_tidy_data_keeps_the_columns_and_drops_empty_rows():
    row = {c: 1 for c in fetch_data.KEEP}
    df = pd.DataFrame([dict(row, country="A", continent="Asia", extra=0),
                       dict(row, country="B", continent=None)])
    tidy = fetch_data.tidy_data(df)
    assert list(tidy.columns) == fetch_data.KEEP
    assert list(tidy["country"]) == ["A"]


# ---- AI (no network: a fake client stands in) ---------------------------------------

class FakeClient:
    """Pretends to be the AI client and remembers what it was sent."""

    def __init__(self):
        self.sent = None
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.sent = kwargs["messages"]
        message = type("Message", (), {"content": "fake answer"})()
        choice = type("Choice", (), {"message": message})()
        return type("Response", (), {"choices": [choice]})()


def test_summary_mentions_rows_and_columns():
    text = build_data_summary(pd.DataFrame({"x": [1, 2, 3]}))
    assert "3 rows" in text and "x" in text


def test_summary_counts_and_totals_the_categories():
    df = pd.DataFrame({"continent": ["Asia", "Asia", "Europe"], "cases": [1, 2, 10]})
    text = build_data_summary(df)
    assert "Asia: 2" in text and "Europe: 1" in text
    assert "Totals per continent" in text


def test_summary_lists_the_top_countries():
    df = pd.DataFrame({"country": [f"C{i}" for i in range(30)], "cases": range(30)})
    assert "Top 5 country by cases: C29 (29)" in build_data_summary(df)


def test_ask_ai_sends_the_question_and_history_and_returns_the_answer():
    client = FakeClient()
    history = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    answer = ask_ai("How many rows?", pd.DataFrame({"x": [1, 2]}), history=history, client=client)
    assert answer == "fake answer"
    assert client.sent[2:4] == history
    assert client.sent[-1] == {"role": "user", "content": "How many rows?"}


def test_ask_ai_without_a_key_does_not_crash():
    assert "No API key" in ask_ai("hi", pd.DataFrame({"x": [1]}))


# ---- classes: Country and RecordStore ------------------------------------------------

from app_model.country import Country, make_countries
from app_model.records import RecordStore


def test_country_stores_its_data_and_works_out_rates():
    c = Country("Testland", "Europe", cases=1000, deaths=20, recovered=900, population=2_000_000)
    assert c.name == "Testland" and c.continent == "Europe"
    assert c.death_rate() == 2.0                 # 20 / 1000 * 100
    assert c.recovery_rate() == 90.0
    assert c.cases_per_million() == 500.0        # 1000 / 2,000,000 * 1,000,000


def test_country_with_no_cases_or_population_does_not_divide_by_zero():
    c = Country("Empty", "Asia", cases=0, deaths=0, population=0)
    assert c.death_rate() == 0.0
    assert c.cases_per_million() == 0.0


def test_country_turns_missing_or_bad_values_into_zero():
    c = Country("Gaps", "Africa", cases=None, deaths="not a number", population=float("nan"))
    assert (c.cases, c.deaths, c.population) == (0.0, 0.0, 0.0)


def test_make_countries_builds_one_object_per_row():
    df = pd.DataFrame({"country": ["A", "B"], "continent": ["Asia", "Europe"],
                       "cases": [100, 200], "deaths": [1, 10]})
    countries = make_countries(df)
    assert len(countries) == 2
    assert countries[1].name == "B" and countries[1].death_rate() == 5.0


def test_record_store_add_update_delete(tmp_path):
    store = RecordStore(make_records(tmp_path))
    store.add({"country": "Peru", "cases": 30})
    assert store.count() == 3
    assert store.update(1, "cases", 99) is True
    assert store.all().iloc[0]["cases"] == 99
    assert store.delete(1) is True
    assert store.count() == 2


def test_record_store_reports_a_missing_row(tmp_path):
    store = RecordStore(make_records(tmp_path))
    assert store.update(999, "cases", 1) is False   # no row 999, nothing changed
    assert store.delete(999) is False
