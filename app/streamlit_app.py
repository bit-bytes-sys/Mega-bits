"""Streamlit property energy analysis application.

Visualizes rule-based property scoring, component breakdowns, feasible retrofits,
package savings, carbon reductions, and value uplifts.
Conforms to docs/contract.json, docs/schema.md, and docs/RULES.md.
"""

import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add repository root to sys.path so engine module is discoverable when run via streamlit
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pandas as pd
import streamlit as st

from engine.pipeline import analyse_property
from engine.whatif import compare_packages
from llm.check_numbers import check_numbers
from llm.explain import explain

@st.cache_data
def load_properties_data() -> pd.DataFrame:
    """Load properties dataset."""
    default_path = Path("data/processed/properties.csv")
    if default_path.is_file():
        return pd.read_csv(default_path)
    alt_path = Path(__file__).resolve().parent.parent / "data/processed/properties.csv"
    if alt_path.is_file():
        return pd.read_csv(alt_path)
    raise FileNotFoundError("Could not find data/processed/properties.csv")


def format_saving(val: Optional[float], fuel: str = "") -> str:
    """Format energy saving string making increases in use explicitly clear."""
    if val is None:
        return "N/A"
    if val < 0:
        return f"{val:+.1f} kWh/yr (increase in use)"
    return f"{val:.1f} kWh/yr (saving)"


def main() -> None:
    st.set_page_config(
        page_title="Home Energy Scoring & Retrofit Explorer",
        page_icon="🏡",
        layout="wide",
    )
    st.title("🏡 Home Energy Scoring & Retrofit Explorer")
    st.caption("Plan, score, and evaluate retrofit measures with transparent physical assumptions.")

    # 1. Load data & property selector
    try:
        df = load_properties_data()
    except Exception as e:
        st.error(f"Failed to load properties dataset: {e}")
        return

    property_ids = df["property_id"].tolist()
    col_sel, _ = st.columns([2, 3])
    with col_sel:
        selected_id = st.selectbox("Select Property ID", property_ids, index=0)

    # Extract row as dictionary
    property_row = df[df["property_id"] == selected_id].iloc[0].to_dict()

    # Call analysis pipeline
    analysis = analyse_property(property_row)

    score = analysis.get("score")
    classification = analysis.get("classification")
    components = analysis.get("components") or []
    flags = analysis.get("flags") or []
    retrofits = analysis.get("retrofits") or []
    package = analysis.get("package") or {}
    value_obj = analysis.get("value")
    potential_pct = analysis.get("improvement_potential_pct")
    warnings_list = analysis.get("warnings") or []

    st.markdown("---")

    # (1) Score and class in large text
    st.subheader("1. Property Energy Rating & Classification")
    score_col1, score_col2 = st.columns([2, 3])

    with score_col1:
        if score is None:
            st.error("### Score: Score unavailable")
            st.markdown(f"### Classification: **{classification}**")
        else:
            st.metric(
                label=f"Energy Efficiency Score ({selected_id})",
                value=f"{score} / 100",
            )
            st.markdown(f"### Classification: **{classification}**")

        if flags:
            st.markdown("**Identified Problem Areas (Flags):**")
            for flag in flags:
                st.markdown(f"- ⚠️ {flag}")

    # (2) Bar chart of seven component contributions
    with score_col2:
        st.markdown("#### Component Contributions to Final Score")
        if components:
            chart_data = []
            for c in components:
                chart_data.append({
                    "Component": c.get("name", "Unknown"),
                    "Contribution (points)": c.get("contribution") if c.get("contribution") is not None else 0.0,
                })
            comp_df = pd.DataFrame(chart_data).set_index("Component")
            st.bar_chart(comp_df, height=280)
        else:
            st.info("Component data unavailable.")

    st.markdown("---")

    # (3) Table of retrofits
    st.subheader("2. Recommended Energy Retrofits")
    if retrofits:
        table_rows = []
        for r in retrofits:
            table_rows.append({
                "Retrofit Measure": r.get("name"),
                "Suitability": r.get("suitability"),
                "Electricity Saving": format_saving(r.get("elec_saving_kwh"), "elec"),
                "Gas Saving": format_saving(r.get("gas_saving_kwh"), "gas"),
                "Reason": r.get("reason"),
            })
        st.dataframe(pd.DataFrame(table_rows), width="stretch", hide_index=True)
    else:
        st.info("No retrofit measures recommended or feasible for this property.")

    st.markdown("---")

    # (4) Package savings & (5) Value Range
    st.subheader("3. Package Impact & Value Uplift")

    # Multiselect listing only retrofits feasible for the selected home, all feasible selected by default
    feasible_names = [r.get("name") for r in retrofits if r.get("name")]
    selected_retrofits = st.multiselect(
        "Choose retrofits to try",
        options=feasible_names,
        default=feasible_names,
        key=f"whatif_retrofits_{selected_id}",
    )

    # Call compare_packages from engine/whatif.py
    whatif_res = compare_packages(property_row, selected_retrofits=selected_retrofits)
    whatif_pkg = whatif_res.get("package") or {}
    pkg_numbers = whatif_pkg.get("package") or {}

    pkg_elec = pkg_numbers.get("elec_saving_kwh")
    pkg_gas = pkg_numbers.get("gas_saving_kwh")
    pkg_carbon = pkg_numbers.get("carbon_saving_kg")
    potential_pct = whatif_pkg.get("improvement_potential_pct")
    pkg_value = whatif_pkg.get("value")

    # If nothing is selected, show warning
    if not selected_retrofits:
        st.warning("⚠️ No retrofit selected. Showing baseline figures with zero retrofit savings.")

    # 1) Package electricity, gas and carbon savings
    col_p1, col_p2, col_p3, col_p4 = st.columns(4)

    with col_p1:
        if pkg_elec is not None:
            if pkg_elec < 0:
                n_val = abs(pkg_elec)
                n_str = f"{n_val:.1f}" if n_val % 1 != 0 else f"{int(n_val)}"
                elec_msg = f"uses {n_str} kWh more electricity"
                st.metric(
                    "Package Electricity Saving",
                    value=elec_msg,
                    delta=f"uses {n_val:.1f} kWh more electricity",
                    delta_color="inverse",
                )
                st.markdown(
                    f"<p style='color: #ff4b4b; font-weight: 600; margin-top: -10px;'>⚠️ {elec_msg}</p>",
                    unsafe_allow_html=True,
                )
            else:
                st.metric(
                    "Package Electricity Saving",
                    f"{pkg_elec:+.1f} kWh/yr",
                    delta="Net electricity saved" if pkg_elec > 0 else "No change",
                    delta_color="normal",
                )
        else:
            st.metric("Package Electricity Saving", "N/A")

    with col_p2:
        if pkg_gas is not None:
            st.metric(
                "Package Gas Saving",
                f"{pkg_gas:+.1f} kWh/yr",
                delta="Gas demand reduced" if pkg_gas > 0 else "No change",
            )
        else:
            st.metric("Package Gas Saving", "N/A")

    with col_p3:
        if pkg_carbon is not None:
            # Positive means less carbon emitted
            st.metric(
                "Carbon Reduction",
                f"{pkg_carbon:+.1f} kg CO2e/yr",
                help="Positive number indicates less carbon emitted per year.",
            )
            st.caption("Positive value = reduction in emissions")
        else:
            st.metric("Carbon Reduction", "N/A")

    with col_p4:
        if potential_pct is not None:
            st.metric("Improvement Potential", f"{potential_pct:.1f}%", help="Total energy reduction across fuels")
        else:
            st.metric("Improvement Potential", "0.0%" if not selected_retrofits else "Unavailable")

    # 2) Small table called Single vs package with one row per retrofit, a row for the sum of the singles, a row for the package, and a row for the difference
    st.markdown("#### Single vs package")
    table_rows = []

    # One row per retrofit
    for r_id, r_info in whatif_res.get("single", {}).items():
        r_name = r_info.get("name") or r_id.replace("_", " ").title()
        table_rows.append({
            "Retrofit": r_name,
            "Electricity (kWh/yr)": r_info.get("elec_saving_kwh", 0.0),
            "Gas (kWh/yr)": r_info.get("gas_saving_kwh", 0.0),
            "Carbon (kg CO2e/yr)": r_info.get("carbon_saving_kg", 0.0),
        })

    # Row for the sum of the singles
    sum_singles = whatif_res.get("sum_of_singles") or {}
    table_rows.append({
        "Retrofit": "Sum of singles",
        "Electricity (kWh/yr)": sum_singles.get("elec_saving_kwh", 0.0),
        "Gas (kWh/yr)": sum_singles.get("gas_saving_kwh", 0.0),
        "Carbon (kg CO2e/yr)": sum_singles.get("carbon_saving_kg", 0.0),
    })

    # Row for the package
    table_rows.append({
        "Retrofit": "Package",
        "Electricity (kWh/yr)": pkg_elec if pkg_elec is not None else 0.0,
        "Gas (kWh/yr)": pkg_gas if pkg_gas is not None else 0.0,
        "Carbon (kg CO2e/yr)": pkg_carbon if pkg_carbon is not None else 0.0,
    })

    # Row for the difference (overlap)
    gap = whatif_res.get("interaction_gap") or {}
    table_rows.append({
        "Retrofit": "Difference (overlap)",
        "Electricity (kWh/yr)": gap.get("elec_saving_kwh", 0.0),
        "Gas (kWh/yr)": gap.get("gas_saving_kwh", 0.0),
        "Carbon (kg CO2e/yr)": gap.get("carbon_saving_kg", 0.0),
    })

    df_whatif = pd.DataFrame(table_rows)
    st.dataframe(df_whatif, width="stretch", hide_index=True)

    # 3) One line under the table
    st.markdown("Savings overlap, so the package is smaller than the sum of the single savings.")
    st.caption("The numbers in this section come from code only.")

    # (5) Value range
    st.markdown("#### Estimated Value After Retrofit")
    if pkg_value is not None:
        low_val = pkg_value.get("low", 0.0)
        high_val = pkg_value.get("high", 0.0)
        if low_val == high_val:
            st.markdown(f"about £{low_val:,.2f} (single average figure, indicative estimate, not a guarantee)")
        else:
            st.markdown(f"£{low_val:,.2f} to £{high_val:,.2f}")
    elif not selected_retrofits:
        curr_val = property_row.get("current_value_estimate")
        if curr_val is not None:
            st.info(f"Baseline estimated property value: £{float(curr_val):,.2f} (no retrofit package applied).")
        else:
            st.info("Baseline property value unavailable.")
    else:
        # Find specific reason from warnings if available
        value_reasons = [
            w for w in warnings_list
            if "value range unavailable" in w.lower()
            or "uplift" in w.lower()
            or "current_value_estimate" in w.lower()
            or "improvement potential is unavailable" in w.lower()
        ]
        if value_reasons:
            reason_text = value_reasons[0]
            if reason_text.lower().startswith("value range unavailable:"):
                detail = reason_text.split(":", 1)[1].strip()
                st.warning(f"**Value range unavailable:** {detail}")
            else:
                st.warning(f"**Value range unavailable:** {reason_text}")
        else:
            st.warning("**Value range unavailable:** No uplift figure in the reference file.")

    st.markdown("---")

    # (6) AI Explanation box
    st.subheader("4. AI Property Insights")
    with st.container(border=True):
        if "explanations" not in st.session_state:
            st.session_state["explanations"] = {}

        # Construct analysis payload reflecting selected retrofits and package
        analysis_payload = dict(analysis)
        analysis_payload["selected_retrofits"] = selected_retrofits
        if selected_retrofits is not None:
            analysis_payload["retrofits"] = [
                r for r in retrofits if r.get("name") in selected_retrofits
            ]
            analysis_payload["package"] = whatif_pkg.get("package", package)
            analysis_payload["value"] = whatif_pkg.get("value", value_obj)
            analysis_payload["improvement_potential_pct"] = whatif_pkg.get(
                "improvement_potential_pct", potential_pct
            )

        sess_cache_key = f"{selected_id}::{','.join(sorted(selected_retrofits))}"

        col_btn, _ = st.columns([2, 3])
        with col_btn:
            btn_clicked = st.button("Generate explanation", key=f"btn_explain_{selected_id}")

        if btn_clicked:
            if sess_cache_key not in st.session_state["explanations"]:
                with st.spinner("Generating explanation..."):
                    st.session_state["explanations"][sess_cache_key] = explain(analysis_payload)

        if sess_cache_key in st.session_state["explanations"]:
            explanation = st.session_state["explanations"][sess_cache_key]
            fixed_text_used = getattr(explanation, "fixed_text_used", False) or getattr(
                explanation, "is_fallback", False
            )
            warn_msg = getattr(explanation, "warning", None)

            if fixed_text_used:
                st.caption("Fixed text used")
                if warn_msg:
                    st.warning(f"⚠️ {warn_msg}")
                st.markdown(str(explanation))
            else:
                st.caption("AI-written explanation of our calculated numbers")
                st.markdown(str(explanation))
        else:
            st.info("Click 'Generate explanation' above to produce a customer summary for this property.")

    st.markdown("---")

    # (7) Visible list of warnings
    st.subheader("5. Model Notices & Data Warnings")
    all_warnings = list(warnings_list)
    for w in whatif_res.get("warnings", []):
        if w not in all_warnings:
            all_warnings.append(w)

    if all_warnings:
        for w in all_warnings:
            st.warning(f"⚠️ {w}")
    else:
        st.success("No warnings reported for this property record.")

    # (8) Note that all savings are estimates, not guarantees (Rule 10)
    st.markdown("---")
    st.info(
        "📌 **Important Disclaimer:** All energy savings, carbon reductions, and property value figures "
        "are indicative model estimates, not guarantees."
    )


if __name__ == "__main__":
    main()
