
import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, date, time, timedelta
import os

st.set_page_config(page_title="DWY Registry", page_icon="📘", layout="wide")

# --------------------- Constants ---------------------
BASE_COLUMNS = [
    "Date","StartTime","EndTime","Project","TaskDescription",
    "FocusedHours","CognitiveIntensity","OutputScore","Notes",
    "EnergyLevel","Distractions","ContextNotes"
]
DERIVED_COLUMNS = ["DWY","Efficiency","CumulativeDWY","DailyAverageEfficiency"]
ALL_COLUMNS = BASE_COLUMNS + DERIVED_COLUMNS

PROJECT_OPTIONS = ["SEN","BI","PPEA","custom"]

# --------------------- Helpers ---------------------
def init_csv(path: str):
    if not os.path.exists(path):
        df = pd.DataFrame(columns=ALL_COLUMNS)
        df.to_csv(path, index=False)

def load_csv(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        return pd.DataFrame(columns=ALL_COLUMNS)
    df = pd.read_csv(path)
    # Ensure schema
    for c in ALL_COLUMNS:
        if c not in df.columns:
            df[c] = np.nan
    return df[ALL_COLUMNS]

def compute_derived(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    # Coerce numeric fields
    for col in ["FocusedHours","CognitiveIntensity","OutputScore","EnergyLevel","Distractions"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    # DWY and Efficiency
    df["DWY"] = (df["FocusedHours"] * df["CognitiveIntensity"] * df["OutputScore"]).round(3)
    df["Efficiency"] = (df["DWY"] / df["FocusedHours"]).replace([np.inf, -np.inf], np.nan).round(3)
    # Daily aggregates
    daily = df.groupby("Date").agg(
        CumulativeDWY=("DWY","sum"),
        DailyAverageEfficiency=("Efficiency","mean")
    ).reset_index()
    df = df.merge(daily, on="Date", how="left")
    return df

def append_entry(path: str, row: dict):
    df = load_csv(path)
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    df = compute_derived(df)
    df.to_csv(path, index=False)
    return df

def hours_between(t1: time, t2: time) -> float:
    dt1 = datetime.combine(date.today(), t1)
    dt2 = datetime.combine(date.today(), t2)
    if dt2 < dt1:  # crossed midnight
        dt2 += timedelta(days=1)
    return round((dt2 - dt1).total_seconds()/3600.0, 2)

# --------------------- Sidebar: CSV chooser ---------------------
st.sidebar.header("Database")
csv_mode = st.sidebar.radio("Choose CSV Source", ["Path on Disk", "Upload (load & save copy)"], horizontal=True)

if "csv_path" not in st.session_state:
    st.session_state.csv_path = "DWY_Tracker.csv"

if csv_mode == "Path on Disk":
    csv_path = st.sidebar.text_input("CSV path", value=st.session_state.csv_path, help="Absolute or relative path on your machine")
    create_if_missing = st.sidebar.checkbox("Create if missing", value=True)
    if st.sidebar.button("Load / Create"):
        st.session_state.csv_path = csv_path
        if create_if_missing:
            init_csv(st.session_state.csv_path)
        st.sidebar.success(f"Ready: {st.session_state.csv_path}")
else:
    up = st.sidebar.file_uploader("Upload existing CSV (optional)", type=["csv"])
    target_path = st.sidebar.text_input("Save a working copy to this path", value=st.session_state.csv_path)
    if st.sidebar.button("Load Upload & Save Copy"):
        if up is not None:
            df_up = pd.read_csv(up)
            # Ensure schema
            for c in ALL_COLUMNS:
                if c not in df_up.columns:
                    df_up[c] = np.nan
            df_up = df_up[ALL_COLUMNS]
            df_up.to_csv(target_path, index=False)
            st.session_state.csv_path = target_path
            st.sidebar.success(f"Copied and ready at: {target_path}")
        else:
            st.sidebar.warning("Please upload a CSV first.")

# Show current CSV path and a peek
st.sidebar.markdown(f"**Current CSV:** `{st.session_state.csv_path}`")
if os.path.exists(st.session_state.csv_path):
    try:
        df_preview = load_csv(st.session_state.csv_path)
        st.sidebar.caption("Last 5 rows:")
        st.sidebar.dataframe(df_preview.tail(5), use_container_width=True, height=200)
    except Exception as e:
        st.sidebar.error(f"Failed to read CSV: {e}")

# --------------------- Tabs ---------------------
tab_registry, tab_analysis, tab_viz = st.tabs(["Registry", "Analysis", "Visualization"])

# --------------------- Registry ---------------------
with tab_registry:
    st.subheader("Add New Entry")
    with st.form("registry_form", clear_on_submit=True):
        # Row 1: Date | StartTime | EndTime
        r1c1, r1c2, r1c3 = st.columns([1,1,1])
        with r1c1:
            d = st.date_input("Date", value=date.today())
        with r1c2:
            start = st.time_input("StartTime", value=time(14,0))
        with r1c3:
            end = st.time_input("EndTime", value=time(19,0))

        # Row 2: Project (dropdown + custom) | FocusedHours | OutputScore
        r2c1, r2c2, r2c3 = st.columns([1.2,1,1])
        with r2c1:
            proj_choice = st.selectbox("Project", options=PROJECT_OPTIONS, index=0, help="Choose 'custom' to enter a new project name")
            if proj_choice == "custom":
                project = st.text_input("Custom Project", placeholder="Type project name...")
            else:
                project = proj_choice
        with r2c2:
            fh_user = st.text_input("FocusedHours (optional; auto if blank)", value="")
        with r2c3:
            output = st.number_input("OutputScore (0–10)", min_value=0.0, max_value=10.0, step=0.5, value=5.0)

        # Row 3: CognitiveIntensity | Distractions | EnergyLevel
        r3c1, r3c2, r3c3 = st.columns([1,1,1])
        with r3c1:
            intensity = st.number_input("CognitiveIntensity (0.8–1.5)", min_value=0.8, max_value=1.5, step=0.1, value=1.2)
        with r3c2:
            distractions = st.number_input("Distractions (minutes lost)", min_value=0, step=1, value=0)
        with r3c3:
            energy = st.slider("EnergyLevel (1–5)", 1, 5, 3)

        # Row 4: TaskDescription | Notes | ContextNotes
        r4c1 = st.text_input("TaskDescription", placeholder="e.g., 'SEN: automation module'")
        r4c2 = st.text_area("Notes", placeholder="Short notes if needed", height=80)
        r4c3 = st.text_area("ContextNotes", placeholder="Location, sleep, caffeine timing, blockers...", height=80)

        submitted = st.form_submit_button("Append to CSV")
        if submitted:
            # Validation
            if proj_choice == "custom" and not project.strip():
                st.error("Please enter a custom project name.")
                st.stop()

            # Decide FocusedHours
            if fh_user.strip():
                try:
                    fh = float(fh_user)
                except:
                    st.error("FocusedHours must be numeric or left blank.")
                    st.stop()
            else:
                fh = hours_between(start, end)

            row = {
                "Date": d.isoformat(),
                "StartTime": start.strftime("%H:%M"),
                "EndTime": end.strftime("%H:%M"),
                "Project": project.strip(),
                "TaskDescription": r4c1.strip(),
                "FocusedHours": fh,
                "CognitiveIntensity": float(intensity),
                "OutputScore": float(output),
                "Notes": r4c2.strip(),
                "EnergyLevel": int(energy),
                "Distractions": int(distractions),
                "ContextNotes": r4c3.strip(),
                # derived placeholders (computed after append)
                "DWY": np.nan,
                "Efficiency": np.nan,
                "CumulativeDWY": np.nan,
                "DailyAverageEfficiency": np.nan,
            }

            # Ensure CSV exists then append
            init_csv(st.session_state.csv_path)
            df = append_entry(st.session_state.csv_path, row)
            st.success("Entry appended.")
            st.dataframe(df.tail(10), use_container_width=True)

# --------------------- Analysis (placeholder) ---------------------
with tab_analysis:
    st.subheader("Analysis (coming next)")
    st.info("We will add summaries, weekly reviews, and predictive insights here.")

# --------------------- Visualization (placeholder) ---------------------
with tab_viz:
    st.subheader("Visualization (coming next)")
    st.info("We will add plots: Daily DWY, Efficiency trends, and project comparisons.")
