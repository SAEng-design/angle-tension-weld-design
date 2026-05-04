import streamlit as st
import pandas as pd

# --- Page config ---
st.set_page_config(
    page_title="Angle in Tension — Welded",
    page_icon="⚙️",
    layout="wide"
)
st.title("Welded Angle Section — Tensile Resistance")
st.caption("Per SANS 10162-1 | Cl. 12.3.3 & Cl. 13.2 | Equal and Unequal Leg Angles")

# --- Load section databases ---
@st.cache_data
def load_sections():
    import os

    local_path = r"W:\Central Information\DESIGN\VIKO Design Tool\Angles Tension Design"

    if os.path.exists(local_path):
        eq = pd.read_csv(local_path + r"\equal_angles.csv", sep=";", decimal=",", encoding="utf-8-sig", dtype=str)
        uq = pd.read_csv(local_path + r"\unequal_angles.csv", sep=";", decimal=",", encoding="utf-8-sig", dtype=str)
    else:
        eq = pd.read_csv("equal_angles.csv", sep=";", decimal=",", encoding="utf-8-sig", dtype=str)
        uq = pd.read_csv("unequal_angles.csv", sep=";", decimal=",", encoding="utf-8-sig", dtype=str)

    eq.columns = eq.columns.str.strip()
    uq.columns = uq.columns.str.strip()

    # Convert all columns except designation to numeric
    for df in [eq, uq]:
        for col in df.columns:
            if col != "designation":
                df[col] = pd.to_numeric(df[col].str.replace(",", "."), errors="coerce")

    return eq, uq

eq_df, uq_df = load_sections()



# --- Sidebar ---
st.sidebar.header("Section")
angle_type = st.sidebar.radio("Angle type", ["Equal Leg", "Unequal Leg"])

if angle_type == "Equal Leg":
    designations = eq_df["designation"].tolist()
else:
    designations = uq_df["designation"].tolist()

selected = st.sidebar.selectbox("Designation", designations)

# --- Pull section properties ---
if angle_type == "Equal Leg":
    row   = eq_df[eq_df["designation"] == selected].iloc[0]
    b     = float(selected.split("x")[0])
    w_leg = b
else:
    row     = uq_df[uq_df["designation"] == selected].iloc[0]
    b_long  = float(selected.split("x")[0])
    b_short = float(selected.split("x")[1])

t = float(row["t"])
A = float(row["A"]) * 1e3   # 10³ mm² → mm²

# --- Materials ---
st.sidebar.header("Materials")
steel_grades = {
    "S355JR — fy = 355 MPa, fu = 480 MPa": (355, 480),
    "S275JR — fy = 275 MPa, fu = 430 MPa": (275, 430),
    "S235JR — fy = 235 MPa, fu = 360 MPa": (235, 360),
}
grade_label = st.sidebar.selectbox("Steel Grade", list(steel_grades.keys()))
f_y, f_u    = steel_grades[grade_label]

electrode_options = {
    "E600XX — fu,w = 480 MPa": 480,
    "E700XX — fu,w = 560 MPa": 560,
    "E800XX — fu,w = 640 MPa": 640,
}
electrode_label = st.sidebar.selectbox("Electrode Classification", list(electrode_options.keys()), index=1)
f_uw = electrode_options[electrode_label]

# --- Connection ---
st.sidebar.header("Connection")
if angle_type == "Unequal Leg":
    connected_leg = st.sidebar.radio(
        "Connected leg",
        ["Long leg connected", "Short leg connected"]
    )
else:
    connected_leg = "Equal leg connected"

weld_size = st.sidebar.number_input("Weld size e (mm)", min_value=3, max_value=20, value=6, step=1)

# --- Determine connected leg width ---
if angle_type == "Equal Leg":
    w_leg = b
elif connected_leg == "Long leg connected":
    w_leg = b_long
else:
    w_leg = b_short

# --- Outstanding leg geometry ---
if angle_type == "Equal Leg":
    w_out = b - t
elif connected_leg == "Long leg connected":
    w_out = b_short - t
else:
    w_out = b_long - t

x_bar = w_out / 2

st.sidebar.header("Weld Configuration")
weld_config = st.sidebar.radio(
    "Weld type",
    ["Longitudinal welds only", "Longitudinal + transverse weld"]
)

use_standard = st.sidebar.radio(
    "Weld length method",
    ["Standard (L = w and L = 1.5w)", "User defined"]
)

st.sidebar.markdown(f"*Connected leg width w = **{w_leg:.0f} mm***")

if use_standard == "User defined":
    L1 = st.sidebar.number_input("L — connected leg weld (mm)",  min_value=10.0, value=float(w_leg), step=5.0)
    L2 = st.sidebar.number_input("L — outstand leg weld (mm)",   min_value=0.0,  value=float(w_leg), step=5.0)
    if weld_config == "Longitudinal + transverse weld":
        Lt = st.sidebar.number_input("Length of transverse weld Lt (mm)", min_value=0.0, value=float(w_leg), step=5.0)
    else:
        Lt = 0.0
else:
    L1_std = w_leg
    L2_std = 1.5 * w_leg
    Lt     = 0.0

# --- Design check ---
st.sidebar.header("Design Check (optional)")
T_f = st.sidebar.number_input("Factored tensile load T* (kN)", min_value=0.0, value=0.0, step=10.0)

# --- Resistance factors ---
phi   = 0.90
fu_base         = 560
Vr_long_per_mm  = (f_uw / fu_base) * 0.914 * (weld_size / 6)
Vr_trans_per_mm = (f_uw / fu_base) * 1.290 * (weld_size / 6)

# --- Core calculation function ---
def calculate(L_connected, L_outstand, L_trans, label):
    results        = {}
    L_avg          = (L_connected + L_outstand) / 2 if L_outstand > 0 else L_connected
    results["L_connected"] = L_connected
    results["L_outstand"]  = L_outstand
    results["L_avg"]       = L_avg
    results["L_trans"]     = L_trans

    # Ane1 — transverse weld (Table 3.2, row 1)
    if L_trans > 0:
        Ane1 = w_leg * t
        results["Ane1_note"] = f"Transverse weld present → Ane1 = wt = {w_leg:.0f} × {t:.0f}"
    else:
        Ane1 = 0.0
        results["Ane1_note"] = "No transverse weld → Ane1 = 0"
    results["Ane1"] = Ane1

    # Ane2 — connected leg, two parallel longitudinal welds (Table 3.2, row 2)
    if L_avg >= 2 * w_leg:
        Ane2 = w_leg * t
        results["Ane2_case"] = (f"L ≥ 2w  →  {L_avg:.1f} ≥ {2*w_leg:.1f} mm  "
                                f"→  Ane2 = wt = {w_leg:.0f} × {t:.0f}")
    elif L_avg >= w_leg:
        Ane2 = 0.50 * w_leg * t + 0.25 * L_avg * t
        results["Ane2_case"] = (f"2w > L ≥ w  →  {2*w_leg:.1f} > {L_avg:.1f} ≥ {w_leg:.1f} mm  "
                                f"→  Ane2 = 0.50wt + 0.25Lt")
    else:
        Ane2 = 0.75 * L_avg * t
        results["Ane2_case"] = (f"L < w  →  {L_avg:.1f} < {w_leg:.1f} mm  "
                                f"→  Ane2 = 0.75Lt")
    results["Ane2"] = Ane2

    # Ane3 — outstanding leg, single longitudinal weld (Table 3.2, row 3)
    if L_avg >= w_out:
        Ane3 = (1 - x_bar / L_avg) * w_out * t
        results["Ane3_case"] = (f"L ≥ w_out  →  {L_avg:.1f} ≥ {w_out:.1f} mm  "
                                f"→  Ane3 = (1 - x̄/L)wt  "
                                f"= (1 - {x_bar:.1f}/{L_avg:.1f}) × {w_out:.0f} × {t:.0f}")
    else:
        Ane3 = 0.50 * w_out * t
        results["Ane3_case"] = (f"L < w_out  →  {L_avg:.1f} < {w_out:.1f} mm  "
                                f"→  Ane3 = 0.50wt = 0.50 × {w_out:.0f} × {t:.0f}")
    results["Ane3"]  = Ane3
    results["w_out"] = w_out
    results["x_bar"] = x_bar

    # Total net effective area
    Ane_total = Ane1 + Ane2 + Ane3
    results["Ane_total"] = Ane_total

    # Member tensile resistance — Cl. 13.2(a)(iii)
    Tr_member = 0.85 * phi * Ane_total * f_u * 1e-3
    results["Tr_member"] = Tr_member

    # Weld resistance
    Vr_long  = Vr_long_per_mm  * (L_connected + L_outstand)
    Vr_trans = Vr_trans_per_mm * L_trans
    Vr_total = Vr_long + Vr_trans
    results["Vr_long"]  = Vr_long
    results["Vr_trans"] = Vr_trans
    results["Vr_total"] = Vr_total

    # Governing resistance
    Tr = min(Tr_member, Vr_total)
    results["Tr"]      = Tr
    results["governs"] = "Member (Ane)" if Tr_member <= Vr_total else "Welds"
    results["label"]   = label

    return results

# --- Run calculations ---
if use_standard == "Standard (L = w and L = 1.5w)":
    all_results = [
        calculate(L1_std, L1_std, 0.0,   f"Longitudinal only — L = w = {L1_std:.0f} mm"),
        calculate(L2_std, L2_std, 0.0,   f"Longitudinal only — L = 1.5w = {L2_std:.0f} mm"),
    ]
    if weld_config == "Longitudinal + transverse weld":
        all_results += [
            calculate(L1_std, L1_std, w_leg, f"Long. + transverse — L = w = {L1_std:.0f} mm"),
            calculate(L2_std, L2_std, w_leg, f"Long. + transverse — L = 1.5w = {L2_std:.0f} mm"),
        ]
else:
    Lt_val = Lt if weld_config == "Longitudinal + transverse weld" else 0.0
    all_results = [calculate(L1, L2, Lt_val, "User defined")]

# ── Section properties ────────────────────────────────────────────────────────
st.subheader("Section properties")
props = {
    "Designation":     selected,
    "Angle type":      angle_type,
    "Thickness t":     f"{t:.0f} mm",
    "Gross area A":    f"{A:.0f} mm²",
    "Steel grade":     grade_label.split("—")[0].strip(),
    "f_y":             f"{f_y} MPa",
    "f_u":             f"{f_u} MPa",
    "Electrode":       electrode_label.split("—")[0].strip(),
    "Weld size e":     f"{weld_size} mm",
    "Connected leg":   connected_leg,
    "w (conn. leg)":   f"{w_leg:.0f} mm",
    "w_out (o/s leg)": f"{w_out:.0f} mm",
    "x̄ (centroid)":   f"{x_bar:.1f} mm",
}
cols = st.columns(4)
for i, (k, v) in enumerate(props.items()):
    cols[i % 4].markdown(f"**{k}:** {v}")

st.divider()

# ── Design results ────────────────────────────────────────────────────────────
st.subheader("Design results")

for r in all_results:
    gov_icon = "🟢" if r["governs"] == "Member (Ane)" else "🔴"

    # Build the expander header line including utilisation and pass/fail
    if T_f > 0:
        util   = T_f / r["Tr"]
        status = "✅ PASS" if r["Tr"] >= T_f else "❌ FAIL"
        header = (
            f"**{r['label']}**  —  "
            f"Tr = {r['Tr']:.1f} kN  |  "
            f"Governs: {gov_icon} {r['governs']}  |  "
            f"T* = {T_f:.1f} kN  |  "
            f"Utilisation = {util:.2f}  |  {status}"
        )
    else:
        header = (
            f"**{r['label']}**  —  "
            f"Tr = {r['Tr']:.1f} kN  |  "
            f"Governs: {gov_icon} {r['governs']}"
        )

    with st.expander(header, expanded=True):
        c1, c2, c3 = st.columns(3)
        c1.metric("Tr (governing)",  f"{r['Tr']:.1f} kN")
        c2.metric("Tr,member",       f"{r['Tr_member']:.1f} kN")
        c3.metric("Vr,weld total",   f"{r['Vr_total']:.1f} kN")

        rows = [
            ("Average weld length L",                f"{r['L_avg']:.1f} mm"),
            ("─── Ane1 — transverse weld ───",       ""),
            ("Ane1 note",                            r["Ane1_note"]),
            ("Ane1",                                 f"{r['Ane1']:.1f} mm²"),
            ("─── Ane2 — connected leg ───",         ""),
            ("Ane2 case (Cl. 12.3.3.3, Table 3.2)", r["Ane2_case"]),
            ("Ane2",                                 f"{r['Ane2']:.1f} mm²"),
            ("─── Ane3 — outstanding leg ───",       ""),
            ("w_out",                                f"{r['w_out']:.1f} mm"),
            ("x̄ (centroid of o/s leg)",             f"{r['x_bar']:.1f} mm"),
            ("Ane3 case (Cl. 12.3.3.3, Table 3.2)", r["Ane3_case"]),
            ("Ane3",                                 f"{r['Ane3']:.1f} mm²"),
            ("─── Totals ───",                       ""),
            ("Ane,total = Ane1 + Ane2 + Ane3",      f"{r['Ane_total']:.1f} mm²"),
            ("Tr,member = 0.85 × φ × Ane × fu",     f"{r['Tr_member']:.1f} kN"),
            ("─── Weld resistance ───",              ""),
            ("Vr,long (longitudinal welds)",         f"{r['Vr_long']:.1f} kN"),
            ("Vr,trans (transverse weld)",           f"{r['Vr_trans']:.1f} kN"),
            ("Vr,total",                             f"{r['Vr_total']:.1f} kN"),
            ("─── Result ───",                       ""),
            ("Governing resistance Tr",              f"{r['Tr']:.1f} kN"),
            ("Governs",                              r["governs"]),
        ]

        df_out = pd.DataFrame(rows, columns=["Parameter", "Value"])
        st.dataframe(df_out, use_container_width=True, hide_index=True)