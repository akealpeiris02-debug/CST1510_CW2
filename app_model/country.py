"""country.py - Country class: one country's COVID-19 figures and rates."""

import math


def _number(value):
    """Turn a value into a float. Missing or bad values (None, NaN, text) become 0."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if math.isnan(number) else number


class Country:
    """One country and its COVID-19 totals."""

    def __init__(self, name, continent, cases, deaths, recovered=0, tests=0, population=0, active=0):
        self.name = str(name)
        self.continent = str(continent)
        self.cases = _number(cases)
        self.deaths = _number(deaths)
        self.recovered = _number(recovered)
        self.tests = _number(tests)
        self.population = _number(population)
        self.active = _number(active)

    @classmethod
    def from_row(cls, row):
        """Build a Country from one row of the table (a dict or a pandas row)."""
        return cls(
            name=row["country"],
            continent=row["continent"],
            cases=row["cases"],
            deaths=row["deaths"],
            recovered=row.get("recovered", 0),
            tests=row.get("tests", 0),
            population=row.get("population", 0),
            active=row.get("active", 0),
        )

    def death_rate(self):
        """Deaths as a % of cases. 0 if there are no cases (avoids dividing by zero)."""
        if self.cases == 0:
            return 0.0
        return round(self.deaths / self.cases * 100, 2)

    def recovery_rate(self):
        """Recovered people as a % of cases."""
        if self.cases == 0:
            return 0.0
        return round(self.recovered / self.cases * 100, 2)

    def cases_per_million(self):
        """Cases for every 1 million people, so big and small countries can be compared fairly."""
        if self.population == 0:
            return 0.0
        return round(self.cases / self.population * 1_000_000, 1)

    def summary(self):
        """A one-line description, e.g. for the screen or the AI."""
        return (f"{self.name} ({self.continent}): {int(self.cases):,} cases, {int(self.deaths):,} deaths, "
                f"death rate {self.death_rate()}%")

    def __repr__(self):
        return f"Country({self.name!r})"


def make_countries(df):
    """Turn every row of the table into a Country object. Returns a list of Country objects."""
    return [Country.from_row(row) for _, row in df.iterrows()]
