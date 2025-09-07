from flask import Flask, render_template
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

app = Flask(__name__)

DATA_PATH = Path("d:/covid 19 data analysis/country_wise_latest.csv")


def load_country_snapshot() -> pd.DataFrame:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATA_PATH}")
    df = pd.read_csv(DATA_PATH)
    # Basic cleaning: standardize column names
    df.columns = [c.strip().replace(" ", "_").lower() for c in df.columns]

    # Expected common columns in many COVID datasets
    # Try to map to canonical names with fallbacks
    col_map_candidates = {
        "country": ["country", "country/region", "location"],
        "confirmed": ["confirmed", "total_confirmed", "cases", "confirmedcases"],
        "deaths": ["deaths", "total_deaths", "death"],
        "recovered": ["recovered", "total_recovered"],
        "active": ["active", "activecases"],
    }

    def pick(cols):
        for c in cols:
            if c in df.columns:
                return c
        return None

    cols = {k: pick(v) for k, v in col_map_candidates.items()}

    # Build a minimal view; drop rows missing the country
    if not cols["country"]:
        raise ValueError("Could not find a country column in the dataset.")

    keep = [c for c in [cols["country"], cols["confirmed"], cols["deaths"], cols["recovered"], cols["active"]] if c]
    data = df[keep].copy()
    data.rename(columns={
        cols["country"]: "country",
        **({cols["confirmed"]: "confirmed"} if cols["confirmed"] else {}),
        **({cols["deaths"]: "deaths"} if cols["deaths"] else {}),
        **({cols["recovered"]: "recovered"} if cols["recovered"] else {}),
        **({cols["active"]: "active"} if cols["active"] else {}),
    }, inplace=True)

    # Fill missing numeric values with 0
    for c in ["confirmed", "deaths", "recovered", "active"]:
        if c in data.columns:
            data[c] = pd.to_numeric(data[c], errors="coerce").fillna(0).astype(int)

    # Remove aggregate rows if present
    data = data[~data["country"].str.contains("world|total", case=False, na=False)]

    return data


def make_bar_by_country(df: pd.DataFrame, value_col: str, title: str, top_n: int = 15) -> str:
    if value_col not in df.columns:
        return ""
    top = df.sort_values(value_col, ascending=False).head(top_n)
    fig = px.bar(
        top[::-1],  # reverse for horizontal order
        x=value_col,
        y="country",
        orientation="h",
        text=value_col,
        title=title,
        color=value_col,
        color_continuous_scale="Reds" if value_col == "deaths" else "Blues",
        height=500,
    )
    fig.update_layout(margin=dict(l=10, r=10, t=60, b=10))
    fig.update_traces(texttemplate="%{text:,}", textposition="outside", cliponaxis=False)
    return fig.to_html(include_plotlyjs="cdn", full_html=False)


def compute_summary(df: pd.DataFrame) -> dict:
    summary = {}
    for c in ["confirmed", "deaths", "recovered", "active"]:
        if c in df.columns:
            summary[c] = int(df[c].sum())
    summary["countries"] = df["country"].nunique()
    # Simple fatality rate (deaths / confirmed)
    if "deaths" in summary and "confirmed" in summary and summary["confirmed"]:
        summary["fatality_rate"] = round(100 * summary["deaths"] / summary["confirmed"], 2)
    else:
        summary["fatality_rate"] = None
    return summary


@app.route("/")
def index():
    df = load_country_snapshot()
    summary = compute_summary(df)

    bars = {
        "confirmed": make_bar_by_country(df, "confirmed", "Top Countries by Confirmed Cases"),
        "deaths": make_bar_by_country(df, "deaths", "Top Countries by Deaths"),
    }

    return render_template(
        "index.html",
        summary=summary,
        bars=bars,
    )


if __name__ == "__main__":
    # Debug server for local development
    app.run(host="0.0.0.0", port=5000, debug=True)