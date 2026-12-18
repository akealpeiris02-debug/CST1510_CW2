"""
ai.py - Week 12: ask an AI model questions about the COVID-19 data.

Groq (free tier) and OpenAI both use the `openai` library, so the code is the same.
Only the settings below change.
"""

from openai import OpenAI, OpenAIError

# ---- Settings ------------------------------------------------------------------
AI_PROVIDER = "groq"            # "groq" or "openai"
AI_SETTINGS = {
    "groq":   {"base_url": "https://api.groq.com/openai/v1", "model": "llama-3.3-70b-versatile"},
    "openai": {"base_url": None,                              "model": "gpt-4o-mini"},
}
# Model names change over time. If you get a "model not found" error, look at the
# provider's current model list and paste a current name into "model" above.

SYSTEM_PROMPT = (
    "You are a careful data assistant inside a small app about COVID-19 figures per country. "
    "You are given a summary of the app's dataset. Answer using only that summary. "
    "If the summary does not contain the answer, say so instead of guessing. Keep answers short."
)


def build_data_summary(df, sample_rows=5, top_n=5):
    """Turn a DataFrame into a short piece of text the AI can read.

    We send a SUMMARY, not the whole table: it is cheaper and faster,
    fits the AI's size limit, and keeps the rest of the data private.
    """
    lines = [f"The dataset has {len(df)} rows and these columns: {', '.join(df.columns)}."]

    numbers = df.select_dtypes("number").drop(columns=["row_id"], errors="ignore")
    text_columns = list(df.select_dtypes(exclude="number").columns)

    if not numbers.empty:
        lines.append("Numeric columns (count, mean, min, max):")
        stats = numbers.describe().loc[["count", "mean", "min", "max"]]
        lines.append(stats.to_string(float_format=lambda v: f"{v:,.2f}"))   # 111,820,082.00 not 1.1e+08

    # Short category columns (e.g. continent): how many rows, and the totals per category
    for column in text_columns:
        if 1 < df[column].nunique() <= 20:
            counts = df[column].value_counts().head(10)
            lines.append(f"Rows per {column}: " + ", ".join(f"{k}: {v}" for k, v in counts.items()))
            if not numbers.empty:
                totals = df.groupby(column)[list(numbers.columns)].sum()
                lines.append(f"Totals per {column}:")
                lines.append(totals.to_string())

    # A name column (e.g. country): the top rows for each number, so "which country has the most ..." can be answered
    label_columns = [c for c in text_columns if df[c].nunique() > 20]
    if label_columns and not numbers.empty:
        label = label_columns[0]
        for column in numbers.columns:
            top = df.nlargest(top_n, column)
            lines.append(f"Top {top_n} {label} by {column}: "
                         + ", ".join(f"{name} ({value})" for name, value in zip(top[label], top[column])))

    lines.append(f"First {sample_rows} rows:")
    lines.append(df.head(sample_rows).to_string(index=False))
    return "\n".join(lines)


def make_client(api_key):
    """Create the AI client for the provider chosen above."""
    settings = AI_SETTINGS[AI_PROVIDER]
    return OpenAI(api_key=api_key, base_url=settings["base_url"])


def ask_ai(question, df, api_key=None, history=None, client=None):
    """Ask one question about the data. Returns the answer as text.

    history: the earlier chat, a list of {"role": ..., "content": ...} dictionaries.
    client:  can be passed in for testing, so no real network call is made.
    """
    if client is None:
        if not api_key:
            return "No API key found. See the Ask AI page for how to add one."
        client = make_client(api_key)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": build_data_summary(df)},
    ]
    messages += history or []
    messages.append({"role": "user", "content": question})

    try:
        response = client.chat.completions.create(
            model=AI_SETTINGS[AI_PROVIDER]["model"],
            messages=messages,
            temperature=0.2,          # low = steady, factual answers
        )
    except OpenAIError as error:
        return f"The AI service returned an error: {error}"
    return response.choices[0].message.content
