import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

st.set_page_config(page_title="Havlena-Odeh MBE Dashboard", layout="wide")
st.title("Reservoir Engineering Dashboard: Havlena-Odeh Material Balance")

uploaded_file = st.file_uploader("Upload Reservoir Excel File (.xlsx)", type=["xlsx"])

if uploaded_file is not None:
    # Read ONLY the first two sheets
    df_raw = pd.read_excel(uploaded_file, sheet_name=0)
    params_df = pd.read_excel(uploaded_file, sheet_name=1)

    # Clean Production Data: keep only valid numeric Pressure rows
    df = df_raw[pd.to_numeric(df_raw["Pressure"], errors="coerce").notnull()].copy()
    for col in ["Pressure", "Rs", "Bo", "Bg", "Np", "Gp"]:
        df[col] = pd.to_numeric(df[col])

    # Clean Parameters Data
    params_df["Property"] = params_df["Property"].astype(str).str.strip()
    params = dict(zip(params_df["Property"], params_df["Value"]))

    pi = float(params["pi"])
    Boi = float(params["Boi"])
    Bgi = float(params["Bgi"])
    Rsi = float(params["Rsi"])
    Swc = float(params.get("Swc", 0.0))
    Cw = float(params.get("Cw", 0.0))
    Cf = float(params.get("Cf", 0.0))

    # Filter out initial pressure row (Np = 0)
    calc_df = df[df["Np"] > 0].copy()

    # Calculations
    calc_df["Rp"] = calc_df["Gp"] / calc_df["Np"]
    calc_df["F"] = calc_df["Np"] * (calc_df["Bo"] + (calc_df["Rp"] - calc_df["Rs"]) * calc_df["Bg"])
    calc_df["Eo"] = (calc_df["Bo"] - Boi) + (Rsi - calc_df["Rs"]) * calc_df["Bg"]
    calc_df["Eg"] = ((calc_df["Bg"] / Bgi) - 1.0) * Boi
    calc_df["Efw"] = Boi * ((Cw * Swc + Cf) / (1.0 - Swc)) * (pi - calc_df["Pressure"])
    calc_df["X"] = (calc_df["Eg"] + calc_df["Efw"]) / (calc_df["Eo"] + calc_df["Efw"])
    calc_df["Y"] = calc_df["F"] / (calc_df["Eo"] + calc_df["Efw"])

    # Linear Regression: Y = N + (m*N)*X
    slope, intercept = np.polyfit(calc_df["X"], calc_df["Y"], 1)
    y_pred = intercept + slope * calc_df["X"]

    # R-squared calculation
    ss_res = np.sum((calc_df["Y"] - y_pred) ** 2)
    ss_tot = np.sum((calc_df["Y"] - np.mean(calc_df["Y"])) ** 2)
    r_squared = 1.0 - (ss_res / ss_tot)

    # Final Reserves
    N = intercept
    m = slope / N
    G = (m * N * Boi / Bgi) / 1000.0

    # Display Metrics
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Original oil in place, N", f"{N:.2f} MMSTB")
    col2.metric("Gas-cap ratio, m", f"{m:.3f}")
    col3.metric("Gas-cap gas in place, G", f"{G:.2f} Bscf")
    col4.metric("Fit quality, R²", f"{r_squared:.4f}")

    # Plot Havlena-Odeh Straight Line
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=calc_df["X"], y=calc_df["Y"],
        mode="markers", name="Calculated Data Points",
        marker=dict(size=10, color="blue")
    ))
    fig.add_trace(go.Scatter(
        x=calc_df["X"], y=y_pred,
        mode="lines", name=f"Best Fit: Y = {N:.2f} + {slope:.2f}X",
        line=dict(color="red", dash="dash")
    ))
    fig.update_layout(
        title="Havlena-Odeh Straight Line Plot: F/(Eo+Efw) vs (Eg+Efw)/(Eo+Efw)",
        xaxis_title="(Eg + Efw) / (Eo + Efw)",
        yaxis_title="F / (Eo + Efw) [MMSTB]",
        template="plotly_white"
    )
    st.plotly_chart(fig, use_container_width=True)

    # Show Calculation Table
    st.subheader("Step-by-Step Material Balance Calculation Table")
    st.dataframe(calc_df[["Pressure", "Np", "Gp", "Rp", "F", "Eo", "Eg", "Efw", "X", "Y"]].round(5))