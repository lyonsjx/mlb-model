from pathlib import Path
import json
import subprocess

import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parent
REPORTS_PATH = PROJECT_ROOT / "reports"
BANKROLL_SETTINGS_PATH = PROJECT_ROOT / "config" / "bankroll_settings.json"
DATA_PATH = PROJECT_ROOT / "data"
BET_LOG_PATH = DATA_PATH / "bet_log.csv"


LATEST_FILES = {
    "recommended_picks_csv": REPORTS_PATH / "latest_recommended_batter_hit_picks.csv",
    "recommended_picks_md": REPORTS_PATH / "latest_recommended_batter_hit_picks.md",
    "daily_card_md": REPORTS_PATH / "latest_daily_batter_hit_card.md",
    "sgo_quality_md": REPORTS_PATH / "latest_sgo_odds_quality.md",
    "edge_report_csv": REPORTS_PATH / "latest_batter_hit_predictions_with_odds.csv",
    "evaluation_summary_md": REPORTS_PATH / "latest_batter_hit_prediction_results_summary.md",
    "evaluation_results_csv": REPORTS_PATH / "latest_batter_hit_prediction_results.csv",
    "evaluation_history_csv": REPORTS_PATH / "latest_batter_hit_evaluation_history.csv",
    "evaluation_history_md": REPORTS_PATH / "latest_batter_hit_evaluation_history_summary.md",
    "calibration_md": REPORTS_PATH / "latest_batter_hit_calibration_report.md",
    "calibration_history_csv": REPORTS_PATH / "batter_hit_calibration_history.csv",
}


# ---- Custom Dashboard CSS and Card Rendering ----

def inject_custom_css():
    """
    Adds custom CSS to make the Streamlit app feel more like a dashboard.
    """
    st.markdown(
        """
        <style>
            .main .block-container {
                padding-top: 2rem;
                padding-bottom: 3rem;
                max-width: 1500px;
            }

            h1, h2, h3 {
                letter-spacing: -0.02em;
            }

            div[data-testid="stMetric"] {
                background: #ffffff;
                border: 1px solid rgba(49, 51, 63, 0.12);
                border-radius: 16px;
                padding: 16px 18px;
                box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
            }

            div[data-testid="stMetricLabel"] p {
                font-size: 0.82rem;
                color: #6b7280;
            }

            div[data-testid="stMetricValue"] {
                font-size: 1.45rem;
                font-weight: 700;
            }

            .dashboard-card {
                background: #ffffff;
                border: 1px solid rgba(49, 51, 63, 0.12);
                border-radius: 18px;
                padding: 18px 18px 16px 18px;
                box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
                margin-bottom: 14px;
            }

            .dashboard-card-title {
                font-size: 1.05rem;
                font-weight: 750;
                margin-bottom: 4px;
            }

            .dashboard-card-subtitle {
                color: #6b7280;
                font-size: 0.88rem;
                margin-bottom: 12px;
            }

            .badge-row {
                display: flex;
                flex-wrap: wrap;
                gap: 8px;
                margin-top: 8px;
            }

            .badge {
                display: inline-block;
                border-radius: 999px;
                padding: 4px 10px;
                font-size: 0.78rem;
                font-weight: 650;
                background: #f3f4f6;
                color: #374151;
                border: 1px solid rgba(55, 65, 81, 0.10);
            }

            .badge-positive {
                background: #ecfdf5;
                color: #047857;
                border-color: rgba(4, 120, 87, 0.16);
            }

            .badge-warning {
                background: #fffbeb;
                color: #92400e;
                border-color: rgba(146, 64, 14, 0.16);
            }

            .section-note {
                color: #6b7280;
                font-size: 0.92rem;
                margin-top: -0.35rem;
                margin-bottom: 1rem;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def format_currency(value):
    """
    Formats a number as dollars.
    """
    if pd.isna(value):
        return "N/A"

    return f"${float(value):,.2f}"


def format_percent(value):
    """
    Formats a number as a percentage.
    """
    if pd.isna(value):
        return "N/A"

    return f"{float(value):.1f}%"


def render_pick_card(row):
    """
    Renders one recommended pick as a polished card.
    """
    batter_name = row.get("batter_name", "Unknown batter")
    team = row.get("team", "")
    opponent = row.get("opponent", "")
    sportsbook = row.get("sportsbook", "")
    american_odds = row.get("american_odds", "")
    edge_pct = row.get("model_edge_pct", None)
    model_probability = row.get("calibrated_hit_probability_pct", None)
    implied_probability = row.get("sportsbook_implied_probability_pct", None)
    batting_order = row.get("batting_order", "")
    pitcher_name = row.get("opposing_starting_pitcher_name", "")

    odds_text = str(int(float(american_odds))) if pd.notna(american_odds) and str(american_odds) != "" else "N/A"
    if odds_text not in ["N/A"] and not odds_text.startswith("-"):
        odds_text = f"+{odds_text}"

    st.markdown(
        f"""
        <div class="dashboard-card">
            <div class="dashboard-card-title">{batter_name}</div>
            <div class="dashboard-card-subtitle">{team} vs {opponent} · Batting order: {batting_order} · Opposing SP: {pitcher_name}</div>
            <div class="badge-row">
                <span class="badge badge-positive">Edge {format_percent(edge_pct)}</span>
                <span class="badge">Model {format_percent(model_probability)}</span>
                <span class="badge">Implied {format_percent(implied_probability)}</span>
                <span class="badge badge-warning">{sportsbook} {odds_text}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def file_status(path):
    """
    Returns a friendly file status string.
    """
    if not path.exists():
        return "Missing"

    modified_time = pd.Timestamp(path.stat().st_mtime, unit="s")
    age_hours = (pd.Timestamp.now() - modified_time).total_seconds() / 3600
    return f"Found, modified {modified_time.strftime('%Y-%m-%d %H:%M:%S')} ({age_hours:.1f} hours ago)"


@st.cache_data(ttl=60)
def read_markdown(path_string):
    """
    Reads a Markdown file with light caching.
    """
    path = Path(path_string)

    if not path.exists():
        return f"File not found: `{path}`"

    return path.read_text()


@st.cache_data(ttl=60)
def read_csv(path_string):
    """
    Reads a CSV file with light caching.
    """
    path = Path(path_string)

    if not path.exists():
        return pd.DataFrame()

    return pd.read_csv(path)


# ---- Bankroll & Bet Sizing utilities ----


@st.cache_data(ttl=60)
def read_bankroll_settings(path_string):
    """
    Reads bankroll settings from JSON, with safe defaults if the config file is missing.
    """
    default_settings = {
        "starting_bankroll": 1000,
        "current_bankroll": 1000,
        "unit_pct": 1.0,
        "standard_units": 1.0,
        "strong_edge_units": 1.5,
        "strong_edge_threshold_pct": 6.0,
        "max_units_per_pick": 2.0,
    }

    path = Path(path_string)

    if not path.exists():
        return default_settings, False

    try:
        loaded_settings = json.loads(path.read_text())
    except json.JSONDecodeError:
        return default_settings, False

    settings = default_settings.copy()
    settings.update(loaded_settings)
    return settings, True


# --- Save bankroll settings utility ---
def save_bankroll_settings(settings, path_string):
    """
    Saves bankroll settings to JSON and clears cached settings.
    """
    path = Path(path_string)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2))
    read_bankroll_settings.clear()


def calculate_suggested_units(edge_pct, settings):
    """
    Calculates recommended units for a pick using conservative fixed-unit rules.
    """
    if pd.isna(edge_pct):
        return 0.0

    if edge_pct >= settings["strong_edge_threshold_pct"]:
        suggested_units = settings["strong_edge_units"]
    else:
        suggested_units = settings["standard_units"]

    return min(suggested_units, settings["max_units_per_pick"])


def add_bet_sizing_columns(picks_df, settings):
    """
    Adds unit and dollar stake suggestions to recommended picks.
    """
    sized_df = picks_df.copy()

    unit_size_dollars = settings["current_bankroll"] * (settings["unit_pct"] / 100)

    if len(sized_df) == 0:
        sized_df["suggested_units"] = []
        sized_df["suggested_stake_dollars"] = []
        return sized_df, unit_size_dollars

    sized_df["suggested_units"] = sized_df["model_edge_pct"].apply(
        lambda edge_pct: calculate_suggested_units(edge_pct, settings)
    )
    sized_df["suggested_stake_dollars"] = sized_df["suggested_units"] * unit_size_dollars

    return sized_df, unit_size_dollars


# ---- Bet Tracking utilities ----

BET_LOG_COLUMNS = [
    "bet_date",
    "game_date",
    "game_pk",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "sportsbook",
    "market",
    "line",
    "american_odds",
    "stake_units",
    "stake_dollars",
    "status",
    "result",
    "profit_loss_dollars",
    "strategy_mode",
    "notes",
]


@st.cache_data(ttl=30)
def read_bet_log(path_string):
    """
    Reads the bet log CSV, returning an empty dataframe if it does not exist yet.
    """
    path = Path(path_string)

    if not path.exists():
        return pd.DataFrame(columns=BET_LOG_COLUMNS)

    df = pd.read_csv(path)

    for column in BET_LOG_COLUMNS:
        if column not in df.columns:
            df[column] = None

    return df[BET_LOG_COLUMNS]


def save_bet_log(df, path_string):
    """
    Saves the bet log CSV and clears the cache.
    """
    path = Path(path_string)
    path.parent.mkdir(parents=True, exist_ok=True)
    df[BET_LOG_COLUMNS].to_csv(path, index=False)
    read_bet_log.clear()


def american_odds_profit_on_one_unit(american_odds):
    """
    Returns profit on a 1-unit winning bet at American odds.
    """
    odds = float(american_odds)

    if odds > 0:
        return odds / 100

    return 100 / abs(odds)


def calculate_bet_profit_loss(status, result, american_odds, stake_dollars):
    """
    Calculates profit/loss for a settled bet.
    """
    if status != "Settled":
        return 0.0

    if result == "Win":
        return american_odds_profit_on_one_unit(american_odds) * stake_dollars

    if result == "Loss":
        return -stake_dollars

    if result == "Push/Void":
        return 0.0

    return 0.0


# ---- Bankroll sync from settled bets utility ----
def update_current_bankroll_from_settled_bets(settings, bet_log_df):
    """
    Updates current bankroll using starting bankroll plus settled bet P/L.
    """
    updated_settings = settings.copy()

    if len(bet_log_df) == 0:
        settled_profit_loss = 0.0
    else:
        working_df = bet_log_df.copy()
        working_df["profit_loss_dollars"] = pd.to_numeric(
            working_df["profit_loss_dollars"],
            errors="coerce",
        ).fillna(0)
        settled_profit_loss = working_df[working_df["status"] == "Settled"]["profit_loss_dollars"].sum()

    updated_settings["current_bankroll"] = float(updated_settings["starting_bankroll"]) + settled_profit_loss
    return updated_settings, settled_profit_loss



def run_status_check():
    """
    Runs the existing status-check script and returns its output.
    """
    result = subprocess.run(
        ["python", "scripts/check_daily_pipeline_status.py"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )

    output = result.stdout

    if result.stderr:
        output += "\n\nSTDERR:\n" + result.stderr

    return result.returncode, output


def daily_overview_page():
    """
    Dashboard landing page with the most important daily status numbers.
    """
    st.header("Daily Overview")

    picks_df = read_csv(str(LATEST_FILES["recommended_picks_csv"]))
    calibration_df = read_csv(str(LATEST_FILES["calibration_history_csv"]))

    status_returncode, status_output = run_status_check()
    pipeline_is_healthy = status_returncode == 0 and "Status: healthy" in status_output

    metric_col1, metric_col2, metric_col3, metric_col4 = st.columns(4)

    metric_col1.metric("Recommended Picks", len(picks_df))

    if len(picks_df) > 0 and "model_edge_pct" in picks_df.columns:
        metric_col2.metric("Max Edge", f"{picks_df['model_edge_pct'].max():.1f}%")
        metric_col3.metric("Avg Edge", f"{picks_df['model_edge_pct'].mean():.1f}%")
    else:
        metric_col2.metric("Max Edge", "N/A")
        metric_col3.metric("Avg Edge", "N/A")

    metric_col4.metric("Pipeline", "Healthy" if pipeline_is_healthy else "Review")

    if pipeline_is_healthy:
        st.success("Pipeline status check is healthy.")
    else:
        st.warning("Pipeline status needs review. Open the Pipeline Status page for details.")

    st.subheader("Recommended Picks Snapshot")
    st.markdown("<div class='section-note'>Top recommended picks shown as cards. Open the raw table for full details.</div>", unsafe_allow_html=True)

    if len(picks_df) == 0:
        st.warning("No recommended picks are available.")
    else:
        top_picks_df = picks_df.sort_values("model_edge_pct", ascending=False).head(6).copy()

        for start_index in range(0, len(top_picks_df), 2):
            card_columns = st.columns(2)
            for column_index, (_, row) in enumerate(top_picks_df.iloc[start_index:start_index + 2].iterrows()):
                with card_columns[column_index]:
                    render_pick_card(row)

        with st.expander("View recommended picks as raw table"):
            display_columns = [
                "batter_name",
                "team",
                "opponent",
                "sportsbook",
                "american_odds",
                "calibrated_hit_probability_pct",
                "sportsbook_implied_probability_pct",
                "model_edge_pct",
            ]
            available_columns = [column for column in display_columns if column in picks_df.columns]
            st.dataframe(
                picks_df[available_columns].sort_values("model_edge_pct", ascending=False).head(10),
                width="stretch",
                hide_index=True,
            )

    st.subheader("Today's Games Snapshot")

    edge_df = read_csv(str(LATEST_FILES["edge_report_csv"]))

    if len(edge_df) == 0 or "team" not in edge_df.columns or "opponent" not in edge_df.columns:
        st.info("Game snapshot is not available yet.")
    else:
        game_edge_df = edge_df.copy()
        game_edge_df["matchup"] = game_edge_df["team"].astype(str) + " vs " + game_edge_df["opponent"].astype(str)

        if len(picks_df) > 0 and "team" in picks_df.columns and "opponent" in picks_df.columns:
            game_picks_df = picks_df.copy()
            game_picks_df["matchup"] = game_picks_df["team"].astype(str) + " vs " + game_picks_df["opponent"].astype(str)
        else:
            game_picks_df = pd.DataFrame(columns=["matchup"])

        matchup_options = sorted(game_edge_df["matchup"].dropna().unique().tolist())
        game_summary_rows = []

        for matchup in matchup_options:
            matchup_edge_df = game_edge_df[game_edge_df["matchup"] == matchup].copy()
            matchup_picks_df = game_picks_df[game_picks_df["matchup"] == matchup].copy() if len(game_picks_df) else pd.DataFrame()

            game_summary_rows.append(
                {
                    "matchup": matchup,
                    "recommended_picks": len(matchup_picks_df),
                    "edge_rows": len(matchup_edge_df),
                    "max_edge_pct": matchup_edge_df["model_edge_pct"].max() if "model_edge_pct" in matchup_edge_df.columns else None,
                }
            )

        game_summary_df = pd.DataFrame(game_summary_rows)
        games_with_picks = len(game_summary_df[game_summary_df["recommended_picks"] > 0]) if len(game_summary_df) else 0

        game_col1, game_col2, game_col3 = st.columns(3)
        game_col1.metric("Games / Matchups", len(game_summary_df))
        game_col2.metric("With Recommended Picks", games_with_picks)
        game_col3.metric("Full Edge Rows", len(game_edge_df))

        st.dataframe(
            game_summary_df.sort_values(["recommended_picks", "max_edge_pct"], ascending=[False, False]).head(10),
            width="stretch",
            hide_index=True,
        )

    st.subheader("Calibration Snapshot")

    if len(calibration_df) == 0:
        st.warning("Calibration history is not available yet.")
    else:
        overall_df = calibration_df[calibration_df["summary_type"] == "overall"].copy()
        unique_best_df = overall_df[overall_df["section"] == "unique_best_price_rows"].copy()

        if len(unique_best_df) == 0:
            st.info("Calibration summary exists, but the unique-best-price row was not found.")
        else:
            row = unique_best_df.iloc[0]
            cal_col1, cal_col2, cal_col3, cal_col4 = st.columns(4)
            cal_col1.metric("Calibration Rows", int(row["rows"]))
            cal_col2.metric("Actual Hit Rate", f"{row['actual_hit_rate_pct']:.1f}%")
            cal_col3.metric("Avg Model Probability", f"{row['avg_model_probability_pct']:.1f}%")
            cal_col4.metric("Calibration Error", f"{row['calibration_error_pct']:.1f}%")

            if int(row["rows"]) < 100:
                st.info("Calibration sample is still small. Treat it as a pipeline check, not a final model judgment yet.")

    st.subheader("Bet Log Snapshot")

    bet_log_df = read_bet_log(str(BET_LOG_PATH))

    if len(bet_log_df) == 0:
        st.info("No bets logged yet.")
    else:
        for column in ["stake_units", "stake_dollars", "profit_loss_dollars", "american_odds"]:
            bet_log_df[column] = pd.to_numeric(bet_log_df[column], errors="coerce").fillna(0)

        settled_df = bet_log_df[bet_log_df["status"] == "Settled"].copy()
        pending_df = bet_log_df[bet_log_df["status"] == "Pending"].copy()

        settled_profit_loss = settled_df["profit_loss_dollars"].sum()
        settled_staked = settled_df["stake_dollars"].sum()
        pending_exposure = pending_df["stake_dollars"].sum()
        settled_roi = settled_profit_loss / settled_staked * 100 if settled_staked else 0

        bet_col1, bet_col2, bet_col3, bet_col4 = st.columns(4)
        bet_col1.metric("Logged Bets", len(bet_log_df))
        bet_col2.metric("Pending Exposure", f"${pending_exposure:,.2f}")
        bet_col3.metric("Settled P/L", f"${settled_profit_loss:,.2f}")
        bet_col4.metric("Settled ROI", f"{settled_roi:.1f}%")

    st.subheader("Latest File Freshness")

    freshness_rows = []
    for label in [
        "recommended_picks_md",
        "daily_card_md",
        "sgo_quality_md",
        "evaluation_summary_md",
        "calibration_md",
    ]:
        path = LATEST_FILES[label]
        freshness_rows.append(
            {
                "file": label,
                "status": file_status(path),
                "path": str(path),
            }
        )

    st.dataframe(pd.DataFrame(freshness_rows), width="stretch", hide_index=True)


def show_markdown_report(title, path):
    """
    Displays a Markdown report.
    """
    st.subheader(title)
    st.caption(str(path))
    st.markdown(read_markdown(str(path)))


def show_dataframe_report(title, path):
    """
    Displays a CSV report as a dataframe.
    """
    st.subheader(title)
    st.caption(str(path))

    df = read_csv(str(path))

    if len(df) == 0:
        st.warning("No rows found or file is missing.")
        return

    st.dataframe(df, width="stretch", hide_index=True)



def recommended_picks_page():
    """
    Recommended picks page.
    """
    st.header("Recommended Batter Hit Picks")

    picks_df = read_csv(str(LATEST_FILES["recommended_picks_csv"]))

    if len(picks_df) == 0:
        st.warning("No recommended picks found.")
        show_markdown_report("Recommended Picks Report", LATEST_FILES["recommended_picks_md"])
        return

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Recommended Picks", len(picks_df))
    col2.metric("Sportsbooks", picks_df["sportsbook"].nunique() if "sportsbook" in picks_df.columns else "N/A")
    col3.metric("Avg Edge", f"{picks_df['model_edge_pct'].mean():.1f}%" if "model_edge_pct" in picks_df.columns else "N/A")
    col4.metric("Max Edge", f"{picks_df['model_edge_pct'].max():.1f}%" if "model_edge_pct" in picks_df.columns else "N/A")

    st.subheader("Filters")

    filter_col1, filter_col2, filter_col3, filter_col4 = st.columns(4)

    team_options = sorted(picks_df["team"].dropna().unique().tolist()) if "team" in picks_df.columns else []
    sportsbook_options = sorted(picks_df["sportsbook"].dropna().unique().tolist()) if "sportsbook" in picks_df.columns else []

    selected_teams = filter_col1.multiselect(
        "Teams",
        options=team_options,
        default=team_options,
    )
    selected_sportsbooks = filter_col2.multiselect(
        "Sportsbooks",
        options=sportsbook_options,
        default=sportsbook_options,
    )

    min_edge = filter_col3.slider(
        "Minimum edge %",
        min_value=0.0,
        max_value=float(max(20.0, picks_df["model_edge_pct"].max())) if "model_edge_pct" in picks_df.columns else 20.0,
        value=0.0,
        step=0.5,
    )
    min_probability = filter_col4.slider(
        "Minimum model probability %",
        min_value=0.0,
        max_value=100.0,
        value=0.0,
        step=1.0,
    )

    show_other_books = st.checkbox("Show other available prices", value=False)

    filtered_picks_df = picks_df.copy()

    if "team" in filtered_picks_df.columns and selected_teams:
        filtered_picks_df = filtered_picks_df[filtered_picks_df["team"].isin(selected_teams)].copy()

    if "sportsbook" in filtered_picks_df.columns and selected_sportsbooks:
        filtered_picks_df = filtered_picks_df[filtered_picks_df["sportsbook"].isin(selected_sportsbooks)].copy()

    if "model_edge_pct" in filtered_picks_df.columns:
        filtered_picks_df = filtered_picks_df[filtered_picks_df["model_edge_pct"] >= min_edge].copy()

    if "calibrated_hit_probability_pct" in filtered_picks_df.columns:
        filtered_picks_df = filtered_picks_df[
            filtered_picks_df["calibrated_hit_probability_pct"] >= min_probability
        ].copy()

    st.caption(f"Showing {len(filtered_picks_df)} of {len(picks_df)} recommended picks after filters.")

    display_columns = [
        "batter_name",
        "team",
        "opponent",
        "batting_order",
        "opposing_starting_pitcher_name",
        "sportsbook",
        "american_odds",
        "calibrated_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "model_edge_pct",
        "available_books_count",
    ]
    available_columns = [column for column in display_columns if column in picks_df.columns]

    if show_other_books and "other_books" in picks_df.columns:
        available_columns.append("other_books")

    if len(filtered_picks_df) == 0:
        st.warning("No recommended picks match the selected filters.")
    else:
        st.dataframe(
            filtered_picks_df[available_columns].sort_values("model_edge_pct", ascending=False),
            width="stretch",
            hide_index=True,
        )

    with st.expander("Markdown recommended-picks report"):
        st.markdown(read_markdown(str(LATEST_FILES["recommended_picks_md"])))


# ---- Today's Games page ----

def todays_games_page():
    """
    Groups today's latest edges and recommended picks by matchup.
    """
    st.header("Today's Games")
    st.caption("Review recommended picks in game context using the latest odds and edge reports.")

    picks_df = read_csv(str(LATEST_FILES["recommended_picks_csv"]))
    edge_df = read_csv(str(LATEST_FILES["edge_report_csv"]))

    if len(edge_df) == 0:
        st.warning("Latest full edge report is missing or empty.")
        return

    required_columns = ["team", "opponent"]
    missing_columns = [column for column in required_columns if column not in edge_df.columns]

    if missing_columns:
        st.warning(f"Cannot group games because these columns are missing: {missing_columns}")
        st.dataframe(edge_df, width="stretch", hide_index=True)
        return

    edge_df = edge_df.copy()
    edge_df["matchup"] = edge_df["team"].astype(str) + " vs " + edge_df["opponent"].astype(str)

    if len(picks_df) > 0 and "team" in picks_df.columns and "opponent" in picks_df.columns:
        picks_df = picks_df.copy()
        picks_df["matchup"] = picks_df["team"].astype(str) + " vs " + picks_df["opponent"].astype(str)
    else:
        picks_df = pd.DataFrame()

    matchup_options = sorted(edge_df["matchup"].dropna().unique().tolist())

    summary_rows = []
    for matchup in matchup_options:
        matchup_edge_df = edge_df[edge_df["matchup"] == matchup].copy()
        matchup_picks_df = picks_df[picks_df["matchup"] == matchup].copy() if len(picks_df) else pd.DataFrame()

        summary_rows.append(
            {
                "matchup": matchup,
                "recommended_picks": len(matchup_picks_df),
                "edge_rows": len(matchup_edge_df),
                "max_edge_pct": matchup_edge_df["model_edge_pct"].max() if "model_edge_pct" in matchup_edge_df.columns else None,
                "avg_edge_pct": matchup_edge_df["model_edge_pct"].mean() if "model_edge_pct" in matchup_edge_df.columns else None,
            }
        )

    summary_df = pd.DataFrame(summary_rows)

    col1, col2, col3 = st.columns(3)
    col1.metric("Games / Matchups", len(summary_df))
    col2.metric("Recommended Picks", len(picks_df))
    col3.metric("Full Edge Rows", len(edge_df))

    st.subheader("Game Summary")
    st.dataframe(
        summary_df.sort_values(["recommended_picks", "max_edge_pct"], ascending=[False, False]),
        width="stretch",
        hide_index=True,
    )

    st.subheader("Game Detail")

    selected_matchups = st.multiselect(
        "Choose matchups to show",
        options=matchup_options,
        default=[matchup for matchup in matchup_options if matchup in picks_df["matchup"].unique().tolist()] if len(picks_df) else matchup_options[:3],
    )

    if not selected_matchups:
        st.info("Select at least one matchup to view details.")
        return

    pick_columns = [
        "batter_name",
        "team",
        "opponent",
        "batting_order",
        "opposing_starting_pitcher_name",
        "sportsbook",
        "american_odds",
        "calibrated_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "model_edge_pct",
        "available_books_count",
    ]

    edge_columns = [
        "batter_name",
        "team",
        "opponent",
        "batting_order",
        "opposing_starting_pitcher_name",
        "sportsbook",
        "american_odds",
        "calibrated_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "model_edge_pct",
        "data_quality_flag",
    ]

    for matchup in selected_matchups:
        matchup_edge_df = edge_df[edge_df["matchup"] == matchup].copy()
        matchup_picks_df = picks_df[picks_df["matchup"] == matchup].copy() if len(picks_df) else pd.DataFrame()

        with st.expander(f"{matchup} — {len(matchup_picks_df)} recommended pick(s), {len(matchup_edge_df)} edge row(s)", expanded=len(matchup_picks_df) > 0):
            st.markdown("**Recommended picks**")

            if len(matchup_picks_df) == 0:
                st.info("No recommended picks for this matchup.")
            else:
                available_pick_columns = [column for column in pick_columns if column in matchup_picks_df.columns]
                st.dataframe(
                    matchup_picks_df[available_pick_columns].sort_values("model_edge_pct", ascending=False),
                    width="stretch",
                    hide_index=True,
                )

            st.markdown("**Full edge rows**")
            available_edge_columns = [column for column in edge_columns if column in matchup_edge_df.columns]
            st.dataframe(
                matchup_edge_df[available_edge_columns].sort_values("model_edge_pct", ascending=False),
                width="stretch",
                hide_index=True,
            )


def reports_page():
    """
    Raw report viewer page.
    """
    st.header("Reports")

    report_choice = st.selectbox(
        "Choose a report",
        [
            "Daily Batter Hit Card",
            "SportsGameOdds Quality Report",
            "Evaluation Summary",
            "Evaluation History Summary",
            "Calibration Report",
        ],
    )

    report_paths = {
        "Daily Batter Hit Card": LATEST_FILES["daily_card_md"],
        "SportsGameOdds Quality Report": LATEST_FILES["sgo_quality_md"],
        "Evaluation Summary": LATEST_FILES["evaluation_summary_md"],
        "Evaluation History Summary": LATEST_FILES["evaluation_history_md"],
        "Calibration Report": LATEST_FILES["calibration_md"],
    }

    show_markdown_report(report_choice, report_paths[report_choice])


def data_page():
    """
    CSV data viewer page.
    """
    st.header("CSV Data")

    data_choice = st.selectbox(
        "Choose a CSV",
        [
            "Recommended Picks",
            "Full Edge Report",
            "Evaluation Results",
            "Evaluation History",
        ],
    )

    csv_paths = {
        "Recommended Picks": LATEST_FILES["recommended_picks_csv"],
        "Full Edge Report": LATEST_FILES["edge_report_csv"],
        "Evaluation Results": LATEST_FILES["evaluation_results_csv"],
        "Evaluation History": LATEST_FILES["evaluation_history_csv"],
    }

    show_dataframe_report(data_choice, csv_paths[data_choice])



def calibration_page():
    """
    Calibration chart and report page.
    """
    st.header("Calibration")
    st.caption("Compares model hit probabilities against actual hit rates by probability bucket.")

    calibration_df = read_csv(str(LATEST_FILES["calibration_history_csv"]))

    if len(calibration_df) == 0:
        st.warning("Calibration history CSV is missing or empty.")
        show_markdown_report("Calibration Report", LATEST_FILES["calibration_md"])
        return

    bucket_df = calibration_df[calibration_df["summary_type"] == "probability_bucket"].copy()
    bucket_df = bucket_df[bucket_df["rows"].fillna(0) > 0].copy()

    if len(bucket_df) == 0:
        st.warning("No populated probability buckets found yet.")
        show_markdown_report("Calibration Report", LATEST_FILES["calibration_md"])
        return

    chart_columns = [
        "probability_bucket",
        "actual_hit_rate_pct",
        "avg_model_probability_pct",
    ]
    chart_df = bucket_df[chart_columns].copy()
    chart_df = chart_df.rename(
        columns={
            "probability_bucket": "Probability Bucket",
            "actual_hit_rate_pct": "Actual Hit Rate %",
            "avg_model_probability_pct": "Avg Model Probability %",
        }
    )
    chart_df = chart_df.set_index("Probability Bucket")

    st.subheader("Actual Hit Rate vs Model Probability")
    st.line_chart(chart_df, height=360)

    col1, col2, col3 = st.columns(3)
    col1.metric("Buckets with Data", len(bucket_df))
    col2.metric("Rows", int(bucket_df["rows"].sum()))
    col3.metric(
        "Avg Calibration Error",
        f"{bucket_df['calibration_error_pct'].mean():.1f}%" if "calibration_error_pct" in bucket_df.columns else "N/A",
    )

    st.subheader("Probability Bucket Table")
    display_columns = [
        "probability_bucket",
        "rows",
        "actual_hit_rate_pct",
        "avg_model_probability_pct",
        "calibration_error_pct",
        "avg_edge_pct",
        "unit_profit",
        "roi_pct",
        "brier_score",
        "log_loss",
    ]
    available_columns = [column for column in display_columns if column in bucket_df.columns]
    st.dataframe(bucket_df[available_columns], width="stretch", hide_index=True)

    with st.expander("Markdown calibration report"):
        st.markdown(read_markdown(str(LATEST_FILES["calibration_md"])))


# ---- Bankroll page ----

def bankroll_page():
    """
    Bankroll and conservative bet-sizing page.
    """
    st.header("Bankroll & Bet Sizing")
    st.caption("Conservative fixed-unit staking for recommended picks. This is a risk-management calculator, not betting advice.")

    settings, config_found = read_bankroll_settings(str(BANKROLL_SETTINGS_PATH))
    picks_df = read_csv(str(LATEST_FILES["recommended_picks_csv"]))

    if config_found:
        st.success(f"Loaded bankroll settings from `{BANKROLL_SETTINGS_PATH}`")
    else:
        st.warning(f"Bankroll settings file not found or invalid. Using defaults. Expected path: `{BANKROLL_SETTINGS_PATH}`")

    with st.expander("Edit bankroll settings"):
        edit_col1, edit_col2, edit_col3 = st.columns(3)

        edited_starting_bankroll = edit_col1.number_input(
            "Starting bankroll",
            min_value=0.0,
            value=float(settings["starting_bankroll"]),
            step=50.0,
            format="%.2f",
        )
        edited_current_bankroll = edit_col2.number_input(
            "Current bankroll",
            min_value=0.0,
            value=float(settings["current_bankroll"]),
            step=50.0,
            format="%.2f",
        )
        edited_unit_pct = edit_col3.number_input(
            "Unit % of bankroll",
            min_value=0.0,
            max_value=10.0,
            value=float(settings["unit_pct"]),
            step=0.25,
            format="%.2f",
        )

        edit_col4, edit_col5, edit_col6, edit_col7 = st.columns(4)

        edited_standard_units = edit_col4.number_input(
            "Standard pick units",
            min_value=0.0,
            max_value=10.0,
            value=float(settings["standard_units"]),
            step=0.25,
            format="%.2f",
        )
        edited_strong_edge_units = edit_col5.number_input(
            "Strong edge units",
            min_value=0.0,
            max_value=10.0,
            value=float(settings["strong_edge_units"]),
            step=0.25,
            format="%.2f",
        )
        edited_strong_edge_threshold_pct = edit_col6.number_input(
            "Strong edge threshold %",
            min_value=0.0,
            max_value=50.0,
            value=float(settings["strong_edge_threshold_pct"]),
            step=0.5,
            format="%.1f",
        )
        edited_max_units_per_pick = edit_col7.number_input(
            "Max units per pick",
            min_value=0.0,
            max_value=10.0,
            value=float(settings["max_units_per_pick"]),
            step=0.25,
            format="%.2f",
        )

        if st.button("Save bankroll settings"):
            updated_settings = {
                "starting_bankroll": edited_starting_bankroll,
                "current_bankroll": edited_current_bankroll,
                "unit_pct": edited_unit_pct,
                "standard_units": edited_standard_units,
                "strong_edge_units": edited_strong_edge_units,
                "strong_edge_threshold_pct": edited_strong_edge_threshold_pct,
                "max_units_per_pick": edited_max_units_per_pick,
            }
            save_bankroll_settings(updated_settings, str(BANKROLL_SETTINGS_PATH))
            st.success("Bankroll settings saved. Refreshing values...")
            st.rerun()

    starting_bankroll = float(settings["starting_bankroll"])
    current_bankroll = float(settings["current_bankroll"])
    unit_pct = float(settings["unit_pct"])
    unit_size_dollars = current_bankroll * (unit_pct / 100)
    profit_loss_dollars = current_bankroll - starting_bankroll
    profit_loss_units = profit_loss_dollars / unit_size_dollars if unit_size_dollars else 0
    roi_pct = (profit_loss_dollars / starting_bankroll * 100) if starting_bankroll else 0

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Starting Bankroll", f"${starting_bankroll:,.2f}")
    col2.metric("Current Bankroll", f"${current_bankroll:,.2f}")
    col3.metric("Unit Size", f"${unit_size_dollars:,.2f}", help=f"{unit_pct:.2f}% of current bankroll")
    col4.metric("ROI", f"{roi_pct:.1f}%")

    pnl_col1, pnl_col2, pnl_col3, pnl_col4 = st.columns(4)
    pnl_col1.metric("Net P/L", f"${profit_loss_dollars:,.2f}")
    pnl_col2.metric("Net Units", f"{profit_loss_units:.2f}")
    pnl_col3.metric("Standard Stake", f"{float(settings['standard_units']):.2f} units")
    pnl_col4.metric("Strong Edge Stake", f"{float(settings['strong_edge_units']):.2f} units")

    st.subheader("Sizing Rules")
    st.markdown(
        f"""
- Standard pick: **{float(settings['standard_units']):.2f} units**
- Strong edge threshold: **{float(settings['strong_edge_threshold_pct']):.1f}% model edge**
- Strong edge pick: **{float(settings['strong_edge_units']):.2f} units**
- Max stake cap: **{float(settings['max_units_per_pick']):.2f} units**
- Unit size: **{unit_pct:.2f}% of current bankroll**
        """
    )

    st.subheader("Suggested Stakes for Recommended Picks")

    if len(picks_df) == 0:
        st.warning("No recommended picks found.")
        return

    sized_df, unit_size_dollars = add_bet_sizing_columns(picks_df, settings)

    display_columns = [
        "batter_name",
        "team",
        "opponent",
        "sportsbook",
        "american_odds",
        "calibrated_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "model_edge_pct",
        "suggested_units",
        "suggested_stake_dollars",
    ]
    available_columns = [column for column in display_columns if column in sized_df.columns]

    st.dataframe(
        sized_df[available_columns].sort_values("model_edge_pct", ascending=False),
        width="stretch",
        hide_index=True,
    )

    total_staked = sized_df["suggested_stake_dollars"].sum()
    total_units = sized_df["suggested_units"].sum()

    exposure_col1, exposure_col2, exposure_col3 = st.columns(3)
    exposure_col1.metric("Total Suggested Units", f"{total_units:.2f}")
    exposure_col2.metric("Total Suggested Stake", f"${total_staked:,.2f}")
    exposure_col3.metric("Exposure % of Bankroll", f"{(total_staked / current_bankroll * 100):.1f}%" if current_bankroll else "N/A")

    with st.expander("Current bankroll settings JSON"):
        st.code(json.dumps(settings, indent=2), language="json")


# ---- Bet Tracking page ----

def bet_tracking_page():
    """
    Manual bet tracker page.
    """
    st.header("Bet Tracking")
    st.caption("Track which recommended picks you actually bet, then record outcomes and profit/loss.")

    settings, _ = read_bankroll_settings(str(BANKROLL_SETTINGS_PATH))
    picks_df = read_csv(str(LATEST_FILES["recommended_picks_csv"]))
    bet_log_df = read_bet_log(str(BET_LOG_PATH))

    unit_size_dollars = float(settings["current_bankroll"]) * (float(settings["unit_pct"]) / 100)

    st.subheader("Add Bets from Recommended Picks")

    if len(picks_df) == 0:
        st.warning("No recommended picks are available to prefill from.")
    else:
        sized_picks_df, _ = add_bet_sizing_columns(picks_df, settings)
        selectable_picks_df = sized_picks_df.copy().sort_values("model_edge_pct", ascending=False).reset_index(drop=True)
        selectable_picks_df.insert(0, "add_to_bet_log", False)

        display_columns = [
            "add_to_bet_log",
            "batter_id",
            "batter_name",
            "team",
            "opponent",
            "sportsbook",
            "american_odds",
            "calibrated_hit_probability_pct",
            "sportsbook_implied_probability_pct",
            "model_edge_pct",
            "suggested_units",
            "suggested_stake_dollars",
        ]
        available_display_columns = [column for column in display_columns if column in selectable_picks_df.columns]

        edited_picks_df = st.data_editor(
            selectable_picks_df[available_display_columns],
            width="stretch",
            hide_index=True,
            column_config={
                "add_to_bet_log": st.column_config.CheckboxColumn("Add", default=False),
                "suggested_units": st.column_config.NumberColumn("Stake units", min_value=0.0, step=0.25, format="%.2f"),
                "suggested_stake_dollars": st.column_config.NumberColumn("Stake dollars", min_value=0.0, step=1.0, format="$%.2f"),
            },
            disabled=[
                column
                for column in available_display_columns
                if column not in ["add_to_bet_log", "suggested_units", "suggested_stake_dollars"]
            ],
        )

        selected_rows_df = edited_picks_df[edited_picks_df["add_to_bet_log"]].copy()
        st.caption(f"Selected {len(selected_rows_df)} pick(s) to add to the bet log.")

        bulk_col1, bulk_col2 = st.columns(2)
        bulk_bet_date = bulk_col1.date_input("Bet date for selected picks", value=pd.Timestamp.today().date())
        bulk_notes = bulk_col2.text_input("Notes for selected picks", value="")

        if st.button("Add selected picks as pending bets"):
            if len(selected_rows_df) == 0:
                st.warning("Select at least one pick first.")
            else:
                new_rows = []

                for _, row in selected_rows_df.iterrows():
                    new_rows.append(
                        {
                            "bet_date": str(bulk_bet_date),
                            "game_date": row.get("game_date", ""),
                            "batter_id": row.get("batter_id", ""),
                            "batter_name": row.get("batter_name", ""),
                            "team": row.get("team", ""),
                            "opponent": row.get("opponent", ""),
                            "sportsbook": row.get("sportsbook", ""),
                            "market": row.get("market", "over_hits"),
                            "line": row.get("line", 0.5),
                            "american_odds": row.get("american_odds", 0),
                            "stake_units": row.get("suggested_units", 0),
                            "stake_dollars": row.get("suggested_stake_dollars", 0),
                            "status": "Pending",
                            "result": "Pending",
                            "profit_loss_dollars": 0.0,
                            "notes": bulk_notes,
                        }
                    )

                updated_log_df = pd.concat([bet_log_df, pd.DataFrame(new_rows)], ignore_index=True)
                save_bet_log(updated_log_df, str(BET_LOG_PATH))
                st.success(f"Added {len(new_rows)} pending bet(s) to the bet log.")
                st.rerun()

    with st.expander("Manual single-bet entry"):
        with st.form("add_manual_bet_form"):
            manual_col1, manual_col2, manual_col3 = st.columns(3)

            bet_date = manual_col1.date_input("Manual bet date", value=pd.Timestamp.today().date())
            game_date = manual_col2.text_input("Manual game date", value="")
            sportsbook = manual_col3.text_input("Manual sportsbook", value="")

            manual_col4, manual_col5, manual_col6 = st.columns(3)

            batter_name = manual_col4.text_input("Manual batter", value="")
            team = manual_col5.text_input("Manual team", value="")
            opponent = manual_col6.text_input("Manual opponent", value="")

            batter_id = st.text_input("Manual batter ID", value="")

            manual_col7, manual_col8, manual_col9 = st.columns(3)

            market = manual_col7.text_input("Manual market", value="over_hits")
            line = manual_col8.number_input("Manual line", value=0.5, step=0.5)
            american_odds = manual_col9.number_input("Manual American odds", value=-200, step=5)

            manual_col10, manual_col11, manual_col12 = st.columns(3)

            stake_units = manual_col10.number_input("Manual stake units", min_value=0.0, value=1.0, step=0.25, format="%.2f")
            stake_dollars = manual_col11.number_input("Manual stake dollars", min_value=0.0, value=float(stake_units * unit_size_dollars), step=1.0, format="%.2f")
            status = manual_col12.selectbox("Manual status", options=["Pending", "Settled"], index=0)

            result = st.selectbox("Manual result", options=["Pending", "Win", "Loss", "Push/Void"], index=0)
            notes = st.text_area("Manual notes", value="")

            submitted = st.form_submit_button("Add manual bet")

            if submitted:
                profit_loss_dollars = calculate_bet_profit_loss(
                    status=status,
                    result=result,
                    american_odds=american_odds,
                    stake_dollars=stake_dollars,
                )

                new_row = pd.DataFrame(
                    [
                        {
                            "bet_date": str(bet_date),
                            "game_date": game_date,
                            "batter_id": batter_id,
                            "batter_name": batter_name,
                            "team": team,
                            "opponent": opponent,
                            "sportsbook": sportsbook,
                            "market": market,
                            "line": line,
                            "american_odds": american_odds,
                            "stake_units": stake_units,
                            "stake_dollars": stake_dollars,
                            "status": status,
                            "result": result,
                            "profit_loss_dollars": profit_loss_dollars,
                            "notes": notes,
                        }
                    ]
                )

                updated_log_df = pd.concat([bet_log_df, new_row], ignore_index=True)
                save_bet_log(updated_log_df, str(BET_LOG_PATH))
                st.success("Manual bet added to bet log.")
                st.rerun()

    st.subheader("Bet Log Summary")

    bet_log_df = read_bet_log(str(BET_LOG_PATH))

    if len(bet_log_df) == 0:
        st.info("No bets logged yet.")
        return

    numeric_columns = ["stake_units", "stake_dollars", "profit_loss_dollars", "american_odds"]
    for column in numeric_columns:
        bet_log_df[column] = pd.to_numeric(bet_log_df[column], errors="coerce").fillna(0)

    settled_df = bet_log_df[bet_log_df["status"] == "Settled"].copy()
    pending_df = bet_log_df[bet_log_df["status"] == "Pending"].copy()

    settled_profit_loss = settled_df["profit_loss_dollars"].sum()
    settled_staked = settled_df["stake_dollars"].sum()
    pending_exposure = pending_df["stake_dollars"].sum()
    settled_roi = settled_profit_loss / settled_staked * 100 if settled_staked else 0

    summary_col1, summary_col2, summary_col3, summary_col4 = st.columns(4)
    summary_col1.metric("Logged Bets", len(bet_log_df))
    summary_col2.metric("Settled P/L", f"${settled_profit_loss:,.2f}")
    summary_col3.metric("Settled ROI", f"{settled_roi:.1f}%")
    summary_col4.metric("Pending Exposure", f"${pending_exposure:,.2f}")

    sync_col1, sync_col2 = st.columns(2)

    if sync_col1.button("Update bankroll from settled bets"):
        updated_settings, synced_profit_loss = update_current_bankroll_from_settled_bets(settings, bet_log_df)
        save_bankroll_settings(updated_settings, str(BANKROLL_SETTINGS_PATH))
        st.success(
            f"Updated current bankroll to ${updated_settings['current_bankroll']:,.2f} "
            f"using settled P/L of ${synced_profit_loss:,.2f}."
        )
        st.rerun()

    sync_col2.caption(
        "Current bankroll will be set to starting bankroll plus settled P/L from the bet log."
    )

    st.subheader("Bet Log")
    st.caption("Edit status/result/stakes here, then click Save Bet Log Changes. P/L is recalculated automatically for settled bets.")

    editable_bet_log_df = bet_log_df.sort_values(
        ["bet_date", "batter_name"],
        ascending=[False, True],
    ).reset_index(drop=True)
    editable_bet_log_df.insert(0, "delete_bet", False)

    edited_bet_log_df = st.data_editor(
        editable_bet_log_df,
        width="stretch",
        hide_index=True,
        column_config={
            "delete_bet": st.column_config.CheckboxColumn(
                "Delete",
                default=False,
                help="Check this box, then click Delete Selected Bets to remove the row from the bet log.",
            ),
            "status": st.column_config.SelectboxColumn(
                "Status",
                options=["Pending", "Settled"],
                required=True,
            ),
            "result": st.column_config.SelectboxColumn(
                "Result",
                options=["Pending", "Win", "Loss", "Push/Void"],
                required=True,
            ),
            "stake_units": st.column_config.NumberColumn(
                "Stake units",
                min_value=0.0,
                step=0.25,
                format="%.2f",
            ),
            "stake_dollars": st.column_config.NumberColumn(
                "Stake dollars",
                min_value=0.0,
                step=1.0,
                format="$%.2f",
            ),
            "american_odds": st.column_config.NumberColumn(
                "American odds",
                step=5,
            ),
            "profit_loss_dollars": st.column_config.NumberColumn(
                "P/L dollars",
                format="$%.2f",
                disabled=True,
            ),
        },
        disabled=[
            column
            for column in editable_bet_log_df.columns
            if column not in [
                "delete_bet",
                "status",
                "result",
                "stake_units",
                "stake_dollars",
                "american_odds",
                "notes",
            ]
        ],
    )

    save_col1, save_col2, save_col3 = st.columns(3)

    if save_col1.button("Save Bet Log Changes"):
        updated_bet_log_df = edited_bet_log_df.copy()
        updated_bet_log_df = updated_bet_log_df.drop(columns=["delete_bet"], errors="ignore")

        for column in ["stake_units", "stake_dollars", "profit_loss_dollars", "american_odds"]:
            updated_bet_log_df[column] = pd.to_numeric(updated_bet_log_df[column], errors="coerce").fillna(0)

        updated_bet_log_df["profit_loss_dollars"] = updated_bet_log_df.apply(
            lambda row: calculate_bet_profit_loss(
                status=row["status"],
                result=row["result"],
                american_odds=row["american_odds"],
                stake_dollars=row["stake_dollars"],
            ),
            axis=1,
        )

        save_bet_log(updated_bet_log_df, str(BET_LOG_PATH))
        st.success("Bet log changes saved and P/L recalculated.")
        st.rerun()

    if save_col2.button("Recalculate settled P/L"):
        recalculated_df = bet_log_df.copy()
        recalculated_df = recalculated_df.drop(columns=["delete_bet"], errors="ignore")
        recalculated_df["profit_loss_dollars"] = recalculated_df.apply(
            lambda row: calculate_bet_profit_loss(
                status=row["status"],
                result=row["result"],
                american_odds=row["american_odds"],
                stake_dollars=row["stake_dollars"],
            ),
            axis=1,
        )
        save_bet_log(recalculated_df, str(BET_LOG_PATH))
        st.success("Bet log P/L recalculated.")
        st.rerun()

    if save_col3.button("Delete Selected Bets"):
        selected_delete_count = int(edited_bet_log_df["delete_bet"].sum())

        if selected_delete_count == 0:
            st.warning("No bets selected for deletion.")
        else:
            kept_bet_log_df = edited_bet_log_df[~edited_bet_log_df["delete_bet"]].copy()
            kept_bet_log_df = kept_bet_log_df.drop(columns=["delete_bet"], errors="ignore")
            save_bet_log(kept_bet_log_df, str(BET_LOG_PATH))
            st.success(f"Deleted {selected_delete_count} bet(s) from the bet log.")
            st.rerun()

    with st.expander("Bet log file path"):
        st.code(str(BET_LOG_PATH))


def status_page():
    """
    Status page.
    """
    st.header("Pipeline Status")

    if st.button("Run status check"):
        returncode, output = run_status_check()

        if returncode == 0 and "Status: healthy" in output:
            st.success("Pipeline status is healthy.")
        elif returncode == 0:
            st.warning("Status check completed with warnings or review items.")
        else:
            st.error("Status check failed.")

        st.code(output)

    st.subheader("Latest File Checklist")

    rows = []
    for label, path in LATEST_FILES.items():
        rows.append(
            {
                "file": label,
                "path": str(path),
                "status": file_status(path),
            }
        )

    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def main():
    st.set_page_config(
        page_title="MLB Batter Hit Dashboard",
        page_icon="⚾",
        layout="wide",
    )
    inject_custom_css()

    st.title("MLB Batter Hit Dashboard")
    st.caption("Local dashboard for daily hit-prop screening, reports, and pipeline status.")

    page = st.sidebar.radio(
        "Navigation",
        [
            "Daily Overview",
            "Recommended Picks",
            "Today's Games",
            "Bankroll & Bet Sizing",
            "Bet Tracking",
            "Calibration",
            "Reports",
            "CSV Data",
            "Pipeline Status",
        ],
    )

    st.sidebar.divider()
    st.sidebar.caption(f"Project: `{PROJECT_ROOT}`")

    if page == "Daily Overview":
        daily_overview_page()
    elif page == "Recommended Picks":
        recommended_picks_page()
    elif page == "Today's Games":
        todays_games_page()
    elif page == "Bankroll & Bet Sizing":
        bankroll_page()
    elif page == "Bet Tracking":
        bet_tracking_page()
    elif page == "Calibration":
        calibration_page()
    elif page == "Reports":
        reports_page()
    elif page == "CSV Data":
        data_page()
    elif page == "Pipeline Status":
        status_page()


if __name__ == "__main__":
    main()
