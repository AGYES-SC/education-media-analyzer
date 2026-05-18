import pandas as pd
import plotly.express as px
import requests
import streamlit as st

GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
QUERY = "school funding OR underfunded schools OR education budget cuts"
START = "20200101000000"
END = "20241231235959"

st.set_page_config(
    page_title="Education Funding Media Tracker",
    page_icon="🏫",
    layout="wide",
)

st.title("🏫 Education Funding in the News (2020–2024)")
st.caption(
    "Data from the GDELT DOC 2.0 API · "
    "Query: _school funding OR underfunded schools OR education budget cuts_"
)


# ── Data fetching ────────────────────────────────────────────────────────────

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_timeline() -> pd.DataFrame:
    r = requests.get(
        GDELT_URL,
        params={
            "query": QUERY,
            "mode": "TimelineVolRaw",
            "startdatetime": START,
            "enddatetime": END,
            "format": "json",
        },
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()

    rows = []
    for series in data.get("timeline", []):
        for point in series.get("data", []):
            rows.append({
                "date": pd.to_datetime(point["date"], format="%Y%m%d%H%M%S"),
                "articles": int(point["value"]),
            })

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("date").reset_index(drop=True)
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_sources() -> pd.DataFrame:
    r = requests.get(
        GDELT_URL,
        params={
            "query": QUERY,
            "mode": "SourceAgg",
            "startdatetime": START,
            "enddatetime": END,
            "format": "json",
        },
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()

    rows = [
        {"outlet": item["value"], "articles": int(item["count"])}
        for item in data.get("counts", [])
    ]
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("articles", ascending=False).reset_index(drop=True)
        df.index += 1  # 1-based rank
    return df


# ── Load data ────────────────────────────────────────────────────────────────

with st.spinner("Fetching data from GDELT…"):
    try:
        timeline_df = fetch_timeline()
        sources_df = fetch_sources()
        load_error = None
    except requests.exceptions.ConnectionError:
        load_error = "Could not reach the GDELT API. Check your network connection."
    except requests.exceptions.HTTPError as e:
        load_error = f"GDELT API returned an error: {e}"
    except Exception as e:
        load_error = f"Unexpected error: {e}"

if load_error:
    st.error(load_error)
    st.stop()

if timeline_df.empty:
    st.warning("No timeline data returned by GDELT for this query and date range.")
    st.stop()


# ── Summary metrics ──────────────────────────────────────────────────────────

total_articles = timeline_df["articles"].sum()
peak_row = timeline_df.loc[timeline_df["articles"].idxmax()]
unique_outlets = len(sources_df)

col1, col2, col3 = st.columns(3)
col1.metric("Total Articles", f"{total_articles:,}")
col2.metric("Peak Day", peak_row["date"].strftime("%b %-d, %Y"), f"{int(peak_row['articles']):,} articles")
col3.metric("Unique Outlets", f"{unique_outlets:,}")

st.divider()


# ── Panel 1 · Article volume over time ──────────────────────────────────────

st.subheader("Article Volume Over Time")

fig_line = px.line(
    timeline_df,
    x="date",
    y="articles",
    labels={"date": "Date", "articles": "Articles"},
    template="plotly_white",
)
fig_line.update_traces(line_color="#2563EB", line_width=1.5)
fig_line.update_layout(
    hovermode="x unified",
    margin=dict(l=0, r=0, t=10, b=0),
)
st.plotly_chart(fig_line, use_container_width=True)


# ── Panel 2 · Top outlet domains ────────────────────────────────────────────

st.subheader("Top Outlet Domains by Article Count")

top_n = st.slider("Show top N outlets", min_value=5, max_value=50, value=20, step=5)
display_df = sources_df.head(top_n).copy()
display_df.index.name = "Rank"
display_df.columns = ["Outlet", "Articles"]

st.dataframe(
    display_df,
    use_container_width=True,
    column_config={
        "Articles": st.column_config.ProgressColumn(
            "Articles",
            format="%d",
            min_value=0,
            max_value=int(display_df["Articles"].max()),
        )
    },
)


# ── Panel 3 · Monthly volume bar chart ──────────────────────────────────────

st.subheader("Article Volume by Month")

monthly_df = (
    timeline_df
    .assign(month=timeline_df["date"].dt.to_period("M"))
    .groupby("month", as_index=False)["articles"]
    .sum()
)
monthly_df["month_str"] = monthly_df["month"].dt.strftime("%b %Y")

fig_bar = px.bar(
    monthly_df,
    x="month_str",
    y="articles",
    labels={"month_str": "Month", "articles": "Articles"},
    template="plotly_white",
)
fig_bar.update_traces(marker_color="#2563EB")
fig_bar.update_layout(
    xaxis_tickangle=-45,
    bargap=0.2,
    margin=dict(l=0, r=0, t=10, b=0),
)
st.plotly_chart(fig_bar, use_container_width=True)
