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
    col_p1, col_p2, col_p3, col_p4 = st.columns(4)

    pkg_elec = package.get("elec_saving_kwh")
    pkg_gas = package.get("gas_saving_kwh")
    pkg_carbon = package.get("carbon_saving_kg")

    with col_p1:
        if pkg_elec is not None:
            elec_delta = "Uses more grid electricity" if pkg_elec < 0 else "Net electricity saved"
            elec_delta_color = "inverse" if pkg_elec < 0 else "normal"
            st.metric(
                "Package Electricity Saving",
                f"{pkg_elec:+.1f} kWh/yr",
                delta=elec_delta,
                delta_color=elec_delta_color,
            )
        else:
            st.metric("Package Electricity Saving", "N/A")

    with col_p2:
        if pkg_gas is not None:
            st.metric("Package Gas Saving", f"{pkg_gas:+.1f} kWh/yr", delta="Gas demand reduced")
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
            st.metric("Improvement Potential", "Unavailable")

    # (5) Value range
    st.markdown("#### Estimated Value After Retrofit")
    if value_obj is not None:
        low_val = value_obj.get("low", 0.0)
        high_val = value_obj.get("high", 0.0)
        if low_val == high_val:
            st.markdown(f"about £{low_val:,.2f} (single average figure, indicative estimate, not a guarantee)")
        else:
            st.markdown(f"£{low_val:,.2f} to £{high_val:,.2f}")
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

        col_btn, _ = st.columns([2, 3])
        with col_btn:
            btn_clicked = st.button("Generate explanation", key=f"btn_explain_{selected_id}")

        if btn_clicked:
            if selected_id not in st.session_state["explanations"]:
                with st.spinner("Generating explanation..."):
                    st.session_state["explanations"][selected_id] = explain(analysis)

        if selected_id in st.session_state["explanations"]:
            explanation = st.session_state["explanations"][selected_id]
            is_fallback = getattr(explanation, "is_fallback", False) or "[Fallback template" in str(explanation)

            if is_fallback:
                err_detail = getattr(explanation, "error", None)
                msg = f" (Reason: {err_detail})" if err_detail else ""
                st.warning(f"⚠️ This explanation is using the fallback template{msg}.")
                st.markdown(str(explanation))
            else:
                st.caption("AI-written explanation of our calculated numbers")
                st.markdown(str(explanation))

            # Verify numbers against calculated results
            unsupported = check_numbers(str(explanation), analysis)
            if unsupported:
                st.warning(
                    f"⚠️ Small warning: Unverified numbers found in explanation: {unsupported}"
                )
        else:
            st.info("Click 'Generate explanation' above to produce a customer summary for this property.")

    st.markdown("---")

    # (7) Visible list of warnings
    st.subheader("5. Model Notices & Data Warnings")
    if warnings_list:
        for w in warnings_list:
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
