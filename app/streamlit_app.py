"""Streamlit property energy analysis application.

Visualizes rule-based property scoring, component breakdowns, feasible retrofits,
package savings, carbon reductions, and value uplifts.
Conforms to docs/contract.json, docs/schema.md, and docs/RULES.md.
"""

import colorsys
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
from engine.score import (
    WEIGHT_ENERGY_EFFICIENCY,
    WEIGHT_ENERGY_INTENSITY,
    WEIGHT_GLAZING,
    WEIGHT_HEATING,
    WEIGHT_INSULATION,
    WEIGHT_RENEWABLE,
    WEIGHT_SMART_CONTROLS,
)
from engine.whatif import compare_packages
from llm.explain import explain


def inject_custom_css() -> None:
    """Inject custom CSS styling for a warm cream and light green translucent minimalist layout.

    All CSS rules are kept inside this single function so that styling
    can be modified or removed in one step.
    """
    st.markdown(
        """<style>
/* 1. Global theme variables: force light color scheme on canvas, inputs, and tables */
:root,
html,
body,
.stApp,
[data-testid="stAppViewContainer"],
[data-theme="dark"],
[data-theme="light"] {
    color-scheme: light !important;
    --primary-color: #2d6a4f !important;
    --background-color: #faf7f2 !important;
    --secondary-background-color: rgba(253, 251, 247, 0.88) !important;
    --text-color: #1e2922 !important;
    font-size: 18.5px !important;
}

/* Overall page background: warm cream with +30% scaled base typography */
.stApp {
    background-color: #faf7f2 !important;
    color: #1e2922 !important;
    font-size: 1.25rem !important;
}

/* Top bar / decoration line in light green instead of black/red */
[data-testid="stDecoration"] {
    background: linear-gradient(90deg, #40916c, #74c69d) !important;
    height: 6px !important;
}
header, [data-testid="stHeader"] {
    background: transparent !important;
}

/* Sidebar in warm cream with soft sage border and +30% font scaling */
[data-testid="stSidebar"] {
    background-color: #f3eee5 !important;
    border-right: 1px solid rgba(70, 110, 85, 0.16) !important;
}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] label p {
    color: #1e2922 !important;
    font-weight: 700 !important;
    font-size: 1.35rem !important;
}

/* 2. Selectbox: "above bar which is black in light green colour" */
[data-testid="stSelectbox"],
.stSelectbox {
    font-size: 1.25rem !important;
}

/* Selectbox trigger bar styled in light green with dark green text */
[data-testid="stSidebar"] [data-testid="stSelectbox"] > div:nth-child(2),
[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="combobox"],
[data-testid="stSidebar"] .stSelectbox > div > div,
[data-testid="stSelectbox"] > div:nth-child(2),
[data-testid="stSelectbox"] [role="combobox"],
.stSelectbox > div > div,
[data-testid="stSelectbox"] div[data-baseweb="select"],
[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
.stSelectbox div[data-baseweb="select"] > div {
    background: #d8f3dc !important;
    background-color: #d8f3dc !important;
    border: 1.5px solid #40916c !important;
    border-radius: 14px !important;
    color: #1b4332 !important;
    box-shadow: 0 2px 6px rgba(45, 106, 79, 0.08) !important;
    transition: all 0.2s ease !important;
}

/* Ensure no child element paints black over the light green selectbox bar */
[data-testid="stSelectbox"] > div:nth-child(2) div,
[data-testid="stSelectbox"] > div:nth-child(2) input,
.stSelectbox > div > div div,
.stSelectbox > div > div input,
[data-testid="stSelectbox"] [role="combobox"] * {
    background: transparent !important;
    background-color: transparent !important;
}

/* Selectbox text and input */
[data-testid="stSelectbox"] input,
[data-testid="stSelectbox"] span,
[data-testid="stSelectbox"] div,
[data-testid="stSelectbox"] p,
.stSelectbox input,
.stSelectbox span,
.stSelectbox div,
.stSelectbox p {
    color: #1b4332 !important;
    -webkit-text-fill-color: #1b4332 !important;
    font-weight: 600 !important;
    font-size: 1.25rem !important;
}

/* Selectbox chevron arrow */
[data-testid="stSelectbox"] svg,
[data-testid="stSelectbox"] button svg,
.stSelectbox svg {
    fill: #1b4332 !important;
    color: #1b4332 !important;
}

/* Selectbox hover and focus */
[data-testid="stSelectbox"] > div:nth-child(2):hover,
[data-testid="stSelectbox"] > div:nth-child(2):focus-within,
.stSelectbox > div > div:hover,
.stSelectbox > div > div:focus-within {
    border-color: #2d6a4f !important;
    box-shadow: 0 0 0 3px rgba(64, 145, 108, 0.25) !important;
}

/* 3. Multiselect: "box background translusent cream colour" */
[data-testid="stMultiSelect"],
.stMultiSelect {
    font-size: 1.25rem !important;
}

/* Multiselect box container in translucent cream */
[data-testid="stSidebar"] [data-testid="stMultiSelect"] > div:nth-child(2),
[data-testid="stSidebar"] .stMultiSelect > div > div,
[data-testid="stMultiSelect"] > div:nth-child(2),
.stMultiSelect > div > div,
[data-testid="stMultiSelect"] div[data-baseweb="select"],
[data-testid="stMultiSelect"] div[data-baseweb="select"] > div,
.stMultiSelect div[data-baseweb="select"] > div {
    background: rgba(253, 251, 247, 0.9) !important;
    background-color: rgba(253, 251, 247, 0.9) !important;
    border: 1.5px solid rgba(64, 145, 108, 0.35) !important;
    border-radius: 16px !important;
    backdrop-filter: blur(10px) !important;
    -webkit-backdrop-filter: blur(10px) !important;
    box-shadow: 0 2px 8px rgba(45, 106, 79, 0.06) !important;
    transition: all 0.2s ease !important;
}

/* Multiselect inner tags container and input */
[data-testid="stMultiSelect"] [data-testid="stMultiSelectTagsContainer"],
.stMultiSelect [data-testid="stMultiSelectTagsContainer"] {
    background: transparent !important;
    background-color: transparent !important;
    border: none !important;
}

[data-testid="stMultiSelect"] input,
.stMultiSelect input {
    background: transparent !important;
    background-color: transparent !important;
    color: #1e2922 !important;
    -webkit-text-fill-color: #1e2922 !important;
    font-size: 1.15rem !important;
}

/* Multiselect tags: translucent light green pills with dark readable text */
[data-testid="stMultiSelect"] [data-tag],
[data-testid="stMultiSelect"] [data-baseweb="tag"],
[data-tag],
[data-baseweb="tag"],
.stMultiSelect [data-tag],
.stMultiSelect [data-baseweb="tag"] {
    background: rgba(216, 243, 220, 0.95) !important;
    background-color: rgba(216, 243, 220, 0.95) !important;
    border: 1px solid rgba(45, 106, 79, 0.45) !important;
    border-radius: 999px !important;
    backdrop-filter: blur(6px) !important;
    -webkit-backdrop-filter: blur(6px) !important;
    color: #1b4332 !important;
    -webkit-text-fill-color: #1b4332 !important;
    padding: 4px 12px !important;
    margin: 3px !important;
}

/* Tag text and elements */
[data-tag] *,
[data-baseweb="tag"] * {
    background: transparent !important;
    background-color: transparent !important;
    color: #1b4332 !important;
    -webkit-text-fill-color: #1b4332 !important;
    font-weight: 600 !important;
    font-size: 1.15rem !important;
}

/* Tag remove icon 'x' */
[data-tag] svg,
[data-baseweb="tag"] svg {
    fill: #1b4332 !important;
    color: #1b4332 !important;
}

/* Multiselect clear-all & dropdown chevron */
[data-testid="stMultiSelect"] button svg,
[data-testid="stMultiSelect"] svg,
.stMultiSelect svg {
    fill: #2d6a4f !important;
    color: #2d6a4f !important;
}

/* Multiselect hover/focus */
[data-testid="stMultiSelect"] > div:nth-child(2):hover,
[data-testid="stMultiSelect"] > div:nth-child(2):focus-within,
.stMultiSelect > div > div:hover,
.stMultiSelect > div > div:focus-within {
    border-color: #40916c !important;
    box-shadow: 0 0 0 3px rgba(64, 145, 108, 0.25) !important;
}

/* Dropdown menu popovers: translucent cream card with high contrast black / dark text */
[data-testid="stSelectboxVirtualDropdown"],
[data-testid="stMultiSelectDropdown"],
div[data-baseweb="popover"],
div[data-baseweb="popover"] > div,
ul[data-baseweb="menu"],
div[role="listbox"] {
    background: #fdfbf7 !important;
    background-color: #fdfbf7 !important;
    border: 1px solid rgba(60, 105, 80, 0.25) !important;
    border-radius: 16px !important;
    backdrop-filter: blur(14px) !important;
    -webkit-backdrop-filter: blur(14px) !important;
    box-shadow: 0 8px 24px rgba(45, 106, 79, 0.12) !important;
}

/* Force all text inside dropdown options to be solid dark / black text */
[data-testid="stSelectboxVirtualDropdown"] *,
[data-testid="stMultiSelectDropdown"] *,
div[data-baseweb="popover"] *,
ul[data-baseweb="menu"] *,
div[role="listbox"] *,
div[role="option"] *,
li[role="option"] * {
    color: #111827 !important;
    -webkit-text-fill-color: #111827 !important;
}

/* Individual dropdown item styling */
[data-testid="stSelectboxVirtualDropdown"] [data-item-hl],
[data-testid="stSelectboxVirtualDropdown"] [role="option"],
[data-testid="stSelectboxVirtualDropdown"] li,
[data-testid="stMultiSelectDropdown"] [data-item-hl],
[data-testid="stMultiSelectDropdown"] [role="option"],
[data-testid="stMultiSelectDropdown"] li,
div[data-baseweb="menu-item"],
li[data-baseweb="menu-item"] {
    color: #111827 !important;
    -webkit-text-fill-color: #111827 !important;
    font-size: 1.22rem !important;
    font-weight: 500 !important;
    padding: 8px 14px !important;
}

/* Hover and active states in soft light green */
[data-testid="stSelectboxVirtualDropdown"] [data-hovered] [data-item-hl],
[data-testid="stSelectboxVirtualDropdown"] [data-focused] [data-item-hl],
[data-testid="stSelectboxVirtualDropdown"] [aria-selected="true"] [data-item-hl],
[data-testid="stMultiSelectDropdown"] [data-hovered] [data-item-hl],
[data-testid="stMultiSelectDropdown"] [data-focused] [data-item-hl],
[data-testid="stMultiSelectDropdown"] [aria-selected="true"] [data-item-hl],
[data-testid="stSelectboxVirtualDropdown"] li:hover,
[data-testid="stMultiSelectDropdown"] li:hover,
li[data-baseweb="menu-item"]:hover,
div[data-baseweb="menu-item"]:hover {
    background-color: #d8f3dc !important;
    color: #1b4332 !important;
    -webkit-text-fill-color: #1b4332 !important;
    font-weight: 700 !important;
}

[data-testid="stSelectboxVirtualDropdown"] [data-hovered] *,
[data-testid="stSelectboxVirtualDropdown"] [data-focused] *,
[data-testid="stSelectboxVirtualDropdown"] [aria-selected="true"] * {
    color: #1b4332 !important;
    -webkit-text-fill-color: #1b4332 !important;
}

/* 4. Sidebar expander with translucent cream styling (+30% font) */
[data-testid="stExpander"] {
    border-radius: 18px !important;
    border: 1px solid rgba(70, 110, 85, 0.22) !important;
    background: rgba(253, 251, 247, 0.85) !important;
    backdrop-filter: blur(10px) !important;
    -webkit-backdrop-filter: blur(10px) !important;
    overflow: hidden;
}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p,
[data-testid="stExpander"] summary span {
    color: #1e2922 !important;
    font-weight: 600 !important;
    font-size: 1.25rem !important;
}
[data-testid="stExpander"] summary:hover {
    color: #2d6a4f !important;
}
[data-testid="stExpander"] summary svg {
    fill: #2d6a4f !important;
}
[data-testid="stExpander"] [data-testid="stMarkdownContainer"] p,
[data-testid="stExpander"] [data-testid="stMarkdownContainer"] li {
    color: #1e2922 !important;
    font-size: 1.15rem !important;
}

/* 4. Main block layout (scaled fonts +30%) */
.main .block-container {
    max-width: 1060px;
    padding-top: 2rem;
    padding-bottom: 2.5rem;
    padding-left: 2rem;
    padding-right: 2rem;
    margin: 0 auto;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}

h1 {
    font-size: 2.6rem !important;
    font-weight: 700 !important;
    color: #1e2922 !important;
}
h2, h3 {
    font-size: 1.85rem !important;
    font-weight: 700 !important;
    color: #1e2922 !important;
}
p, span, div {
    font-size: 1.22rem;
}
.stCaption, [data-testid="stCaptionContainer"] {
    font-size: 1.12rem !important;
    color: #5c7062 !important;
}

/* Hide Streamlit menu and footer safely */
#MainMenu {
    visibility: hidden;
}
footer {
    visibility: hidden;
}

/* 5. Section containers: translucent white / near to cream rounded cards */
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 22px !important;
    border: 1px solid rgba(60, 105, 80, 0.16) !important;
    padding: 24px 28px !important;
    margin-bottom: 24px !important;
    box-shadow: 0 4px 20px rgba(35, 65, 45, 0.04) !important;
    background: rgba(255, 255, 255, 0.72) !important;
    backdrop-filter: blur(12px) !important;
    -webkit-backdrop-filter: blur(12px) !important;
}

/* 6. Top metric cards: translucent cream with +30% font scale */
.top-metric-card, [data-testid="stMetric"] {
    border-radius: 18px !important;
    padding: 22px 24px !important;
    background: rgba(253, 251, 247, 0.85) !important;
    border: 1px solid rgba(60, 105, 80, 0.2) !important;
    box-shadow: 0 2px 10px rgba(35, 65, 45, 0.03) !important;
    backdrop-filter: blur(10px) !important;
    -webkit-backdrop-filter: blur(10px) !important;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 140px;
    box-sizing: border-box;
}

.metric-card-label {
    font-size: 1.22rem !important;
    font-weight: 600;
    color: #4f6356;
    margin-bottom: 8px;
}

.metric-card-value {
    font-size: 2.0rem !important;
    font-weight: 700;
    color: #1e2922;
    letter-spacing: -0.01em;
    line-height: 1.25;
}

.metric-card-sub {
    font-size: 1.15rem !important;
    color: #5c7062;
    margin-top: 10px;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
}

/* 7. Classification badge pills (border-radius 999px) */
.class-badge {
    display: inline-block;
    padding: 5px 16px;
    border-radius: 999px;
    font-size: 1.1rem !important;
    font-weight: 600;
    line-height: 1.3;
}
.badge-highly-efficient {
    background: #d8f3dc;
    color: #1b4332;
    border: 1px solid #74c69d;
}
.badge-good {
    background: #e8f5e9;
    color: #2d6a4f;
    border: 1px solid #95d5b2;
}
.badge-moderate {
    background: #fef3c7;
    color: #92400e;
    border: 1px solid #fde68a;
}
.badge-poor {
    background: #ffedd5;
    color: #9a3412;
    border: 1px solid #fed7aa;
}
.badge-very-poor {
    background: #fee2e2;
    color: #991b1b;
    border: 1px solid #fecaca;
}
.badge-unavailable {
    background: #f3f4f6;
    color: #4b5563;
    border: 1px solid #e5e7eb;
}

/* 8. Energy savings and increases */
.energy-uses-more {
    color: #c2410c !important;
    font-weight: 700;
}
.energy-saves {
    color: #2d6a4f !important;
    font-weight: 700;
}

/* 9. Warnings boxes: soft amber card with icon or soft sage empty card (+30% font) */
.warnings-card-amber {
    border-radius: 18px;
    padding: 22px 24px;
    background: rgba(254, 243, 199, 0.85);
    border: 1px solid #fde68a;
    color: #92400e;
    margin-top: 8px;
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    font-size: 1.2rem !important;
}
.warnings-card-grey {
    border-radius: 18px;
    padding: 22px 24px;
    background: rgba(240, 247, 242, 0.85);
    border: 1px solid #d1e7d8;
    color: #2d6a4f;
    margin-top: 8px;
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    font-size: 1.2rem !important;
}
.warnings-list {
    margin: 8px 0 0 1.25rem;
    padding: 0;
}
.warnings-list li {
    margin-bottom: 6px;
    line-height: 1.45;
    color: #78350f;
    font-size: 1.15rem !important;
}

/* 10. Buttons: rounded (border-radius 14px), light green / forest green accent (+30% font) */
.stButton > button, button[kind="primary"] {
    border-radius: 14px !important;
    font-weight: 600 !important;
    font-size: 1.22rem !important;
    padding: 0.75rem 1.8rem !important;
    transition: all 0.2s ease-in-out !important;
}
button[kind="primary"] {
    background-color: #2d6a4f !important;
    color: #ffffff !important;
    border: none !important;
}
button[kind="primary"]:hover {
    background-color: #1b4332 !important;
    color: #ffffff !important;
}

/* 11. Translucent Tables matching cream card background (+30% font) */
table.translucent-table {
    width: 100% !important;
    border-collapse: separate !important;
    border-spacing: 0 !important;
    border: 1px solid rgba(60, 105, 80, 0.2) !important;
    border-radius: 16px !important;
    overflow: hidden !important;
    background: rgba(253, 251, 247, 0.85) !important;
    backdrop-filter: blur(10px) !important;
    -webkit-backdrop-filter: blur(10px) !important;
    margin-top: 12px !important;
    margin-bottom: 14px !important;
}
table.translucent-table th {
    background: rgba(240, 247, 242, 0.9) !important;
    color: #1e2922 !important;
    font-weight: 600 !important;
    font-size: 1.2rem !important;
    padding: 16px 20px !important;
    text-align: left !important;
    border: none !important;
    border-bottom: 1px solid rgba(60, 105, 80, 0.2) !important;
}
table.translucent-table td {
    padding: 16px 20px !important;
    color: #1e2922 !important;
    font-size: 1.18rem !important;
    background: transparent !important;
    border: none !important;
    border-bottom: 1px solid rgba(60, 105, 80, 0.12) !important;
}
table.translucent-table tr:last-child td {
    border-bottom: none !important;
}
table.translucent-table tr:hover td {
    background: rgba(228, 242, 233, 0.45) !important;
}
table.table-numeric th:nth-child(n+2),
table.table-numeric td:nth-child(n+2) {
    text-align: right !important;
}

.suitability-pill {
    display: inline-block;
    padding: 4px 14px;
    border-radius: 999px;
    font-size: 1.12rem !important;
    font-weight: 600;
    background: rgba(228, 242, 233, 0.9);
    color: #1b4332;
    border: 1px solid rgba(45, 106, 79, 0.35);
}

/* 12. Green Energy Engine Rectangular Box with Circle Meter (+30% font) */
[data-testid="stHorizontalBlock"]:has(.circle-meter-container) {
    align-items: stretch !important;
}
[data-testid="stHorizontalBlock"]:has(.circle-meter-container) [data-testid="column"] {
    display: flex !important;
    flex-direction: column !important;
}
[data-testid="stHorizontalBlock"]:has(.circle-meter-container) [data-testid="column"] > div {
    height: 100% !important;
}

.circle-meter-container {
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: space-between !important;
    height: 100% !important;
    min-height: 520px !important;
    padding: 28px 20px !important;
    background: rgba(253, 251, 247, 0.85);
    border: 1px solid rgba(60, 105, 80, 0.2);
    border-radius: 20px;
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    text-align: center;
    box-sizing: border-box;
}

.circle-meter-top {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
}

.circle-meter-title {
    font-size: 1.45rem !important;
    font-weight: 700;
    color: #1e2922;
    margin: 0;
}

.circle-meter-desc {
    font-size: 1.08rem !important;
    color: #5c7062;
    max-width: 240px;
    margin-top: 4px;
}

.circle-meter-bottom {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    margin-top: 8px;
}

.circle-meter-class-label {
    font-size: 1.15rem !important;
    color: #1e2922;
    font-weight: 600;
}

.comp-meters-grid {
    display: flex;
    flex-direction: column;
    gap: 12px;
    justify-content: center;
}
.comp-meter-card {
    padding: 12px 18px;
    background: rgba(253, 251, 247, 0.85);
    border: 1px solid rgba(60, 105, 80, 0.18);
    border-radius: 14px;
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
}
.comp-meter-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 1.18rem !important;
    margin-bottom: 6px;
}
.comp-meter-name {
    font-weight: 600;
    color: #1e2922;
    font-size: 1.2rem !important;
}
.comp-meter-pts {
    font-size: 1.15rem !important;
    color: #4f6356;
}
/* Progress bar inside components: light green track and fill (no black) */
.comp-meter-bar-track {
    width: 100%;
    height: 10px;
    background: rgba(64, 145, 108, 0.18) !important;
    border-radius: 999px;
    overflow: hidden;
}
.comp-meter-bar-fill {
    height: 100%;
    background: #40916c !important;
    border-radius: 999px;
    transition: width 0.3s ease;
}

hr {
    border-color: rgba(64, 145, 108, 0.2) !important;
    margin: 1.5rem 0 !important;
}

/* 13. Footer */
.app-footer {
    text-align: center;
    font-size: 1.15rem !important;
    color: #5c7062;
    padding: 26px 0 14px 0;
    margin-top: 24px;
    border-top: 1px solid rgba(60, 105, 80, 0.15);
}
</style>""",
        unsafe_allow_html=True,
    )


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


def format_kwh_words(val: Optional[float]) -> str:
    """Format energy savings in plain words with whole numbers and thousands separators."""
    if val is None:
        return "Unavailable"
    rounded = int(round(val))
    if rounded > 0:
        return f"Saves {rounded:,} kWh a year"
    elif rounded < 0:
        return f"Uses {abs(rounded):,} kWh more a year"
    else:
        return "No change"


def format_carbon_words(val: Optional[float]) -> str:
    """Format carbon savings in plain words with whole numbers and thousands separators."""
    if val is None:
        return "Unavailable"
    rounded = int(round(val))
    if rounded > 0:
        return f"Saves {rounded:,} kg a year"
    elif rounded < 0:
        return f"Uses {abs(rounded):,} kg more a year"
    else:
        return "No change"


def get_score_grading_colors(score: Optional[float]) -> Dict[str, str]:
    """Return grading colors (stroke, track, text) smoothly varying with score from Red to Yellow to Green."""
    if score is None:
        return {"stroke": "#9ca3af", "track": "rgba(156, 163, 175, 0.2)", "text": "#4b5563"}
    s = max(0.0, min(100.0, float(score)))

    # Continuous hue transition from Red (0) to Amber/Yellow (52) to Green (135)
    if s < 50.0:
        hue = (s / 50.0) * 52.0
        sat = 0.85
        light = 0.44
    else:
        hue = 52.0 + ((s - 50.0) / 50.0) * 83.0
        sat = 0.72
        light = 0.38

    r, g, b = colorsys.hls_to_rgb(hue / 360.0, light, sat)
    stroke = f"#{int(round(r * 255)):02x}{int(round(g * 255)):02x}{int(round(b * 255)):02x}"
    track = f"rgba({int(round(r * 255))}, {int(round(g * 255))}, {int(round(b * 255))}, 0.18)"

    rt, gt, bt = colorsys.hls_to_rgb(hue / 360.0, max(0.18, light - 0.15), 0.85)
    text = f"#{int(round(rt * 255)):02x}{int(round(gt * 255)):02x}{int(round(bt * 255)):02x}"

    return {"stroke": stroke, "track": track, "text": text}


def get_classification_badge(classification: Optional[str]) -> str:
    """Return pill badge HTML for property energy efficiency band."""
    if not classification:
        return ""
    slug = classification.strip().lower().replace(" ", "-")
    return f'<span class="class-badge badge-{slug}">{classification}</span>'


def main() -> None:
    st.set_page_config(
        page_title="Home Energy Score and Retrofit Explorer",
        page_icon="🏡",
        layout="wide",
    )

    # Inject scoped custom CSS
    inject_custom_css()

    # 1. Load data
    try:
        df = load_properties_data()
    except Exception as e:
        st.error(f"Failed to load properties dataset: {e}")
        return

    property_ids = df["property_id"].tolist()

    # 1. Sidebar: property picker, multiselect, and how-to expander
    selected_id = st.sidebar.selectbox("Choose a home", property_ids, index=0)

    # Initial pipeline analysis for baseline property
    property_row = df[df["property_id"] == selected_id].iloc[0].to_dict()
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

    # Sidebar multiselect for retrofits to try
    feasible_names = [r.get("name") for r in retrofits if r.get("name")]
    selected_retrofits = st.sidebar.multiselect(
        "Choose retrofits to try",
        options=feasible_names,
        default=feasible_names,
        key=f"whatif_retrofits_{selected_id}",
    )

    # Sidebar "How to read this page" expander with three plain lines
    with st.sidebar.expander("How to read this page", expanded=False):
        st.markdown(
            "- The score runs 0 to 100 and higher is better.\n"
            '- "Saves" means less energy used.\n'
            '- "Uses more" means the home would use more of that fuel.'
        )

    # What-if scenario package evaluation
    whatif_res = compare_packages(property_row, selected_retrofits=selected_retrofits)
    whatif_pkg = whatif_res.get("package") or {}
    pkg_numbers = whatif_pkg.get("package") or {}

    pkg_elec = pkg_numbers.get("elec_saving_kwh")
    pkg_gas = pkg_numbers.get("gas_saving_kwh")
    pkg_carbon = pkg_numbers.get("carbon_saving_kg")
    pkg_value = whatif_pkg.get("value")

    # 2. Page title and subtitle
    st.title("Home Energy Score and Retrofit Explorer")
    st.markdown(
        "See your home's current energy rating, explore recommended upgrades, "
        "and calculate the estimated impact on energy use, carbon emissions, and home value."
    )

    # 3. Section "Your home's score": row of three cards (Electricity, Gas, Carbon)
    with st.container(border=True):
        st.subheader("Your home's score")
        st.caption("Estimated combined impact of chosen upgrades on household energy and emissions.")

        col1, col2, col3 = st.columns(3)

        # Card 1: Electricity change
        with col1:
            if pkg_elec is None:
                elec_html = "Unavailable"
            elif pkg_elec > 0:
                elec_html = f"<span class='energy-saves'>Saves {int(round(pkg_elec)):,} kWh a year</span>"
            elif pkg_elec < 0:
                elec_html = f"<span class='energy-uses-more'>Uses {abs(int(round(pkg_elec))):,} kWh more a year</span>"
            else:
                elec_html = "No change"

            st.markdown(
                f'<div class="top-metric-card">'
                f'<div class="metric-card-label">Electricity change</div>'
                f'<div class="metric-card-value">{elec_html}</div>'
                f'<div class="metric-card-sub">Electricity from the grid</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # Card 2: Gas change
        with col2:
            if pkg_gas is None:
                gas_html = "Unavailable"
            elif pkg_gas > 0:
                gas_html = f"<span class='energy-saves'>Saves {int(round(pkg_gas)):,} kWh a year</span>"
            elif pkg_gas < 0:
                gas_html = f"<span class='energy-uses-more'>Uses {abs(int(round(pkg_gas))):,} kWh more a year</span>"
            else:
                gas_html = "No change"

            st.markdown(
                f'<div class="top-metric-card">'
                f'<div class="metric-card-label">Gas change</div>'
                f'<div class="metric-card-value">{gas_html}</div>'
                f'<div class="metric-card-sub">Heating and hot water gas</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # Card 3: Carbon change
        with col3:
            if pkg_carbon is None:
                carbon_html = "Unavailable"
            elif pkg_carbon > 0:
                carbon_html = f"<span class='energy-saves'>Saves {int(round(pkg_carbon)):,} kg a year</span>"
            elif pkg_carbon < 0:
                carbon_html = f"<span class='energy-uses-more'>Uses {abs(int(round(pkg_carbon))):,} kg more a year</span>"
            else:
                carbon_html = "No change"

            st.markdown(
                f'<div class="top-metric-card">'
                f'<div class="metric-card-label">Carbon change</div>'
                f'<div class="metric-card-value">{carbon_html}</div>'
                f'<div class="metric-card-sub">Annual carbon emissions</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    # 4. Section "Why this score" (Green Energy Engine Circle Meter)
    with st.container(border=True):
        st.subheader("Why this score")
        st.caption("Green energy engine breakdown and component contributions to the overall score.")

        if components:
            circ_c = 439.82  # 2 * pi * 70
            circ_offset = circ_c * (1.0 - max(0, min(100, score or 0)) / 100.0) if score is not None else circ_c
            badge_html = get_classification_badge(classification)
            colors = get_score_grading_colors(score)
            score_text = str(score) if score is not None else "N/A"

            col_meter, col_comps = st.columns([1.1, 2.0])

            with col_meter:
                st.markdown(
                    f'<div class="circle-meter-container">'
                    f'<div class="circle-meter-top">'
                    f'<div class="circle-meter-title">Green Energy Engine</div>'
                    f'<div class="circle-meter-desc">Overall home energy rating</div>'
                    f'</div>'
                    f'<svg width="200" height="200" viewBox="0 0 190 190">'
                    f'<circle cx="95" cy="95" r="70" stroke="{colors["track"]}" stroke-width="13" fill="none" />'
                    f'<circle cx="95" cy="95" r="70" stroke="{colors["stroke"]}" stroke-width="13" fill="none" '
                    f'stroke-dasharray="439.82" stroke-dashoffset="{circ_offset:.2f}" '
                    f'stroke-linecap="round" transform="rotate(-90 95 95)" />'
                    f'<text x="95" y="89" text-anchor="middle" font-size="44" font-weight="700" fill="{colors["text"]}">{score_text}</text>'
                    f'<text x="95" y="115" text-anchor="middle" font-size="16" font-weight="500" fill="#5c7062">out of 100</text>'
                    f'</svg>'
                    f'<div class="circle-meter-bottom">'
                    f'{badge_html}'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

            with col_comps:
                comp_cards_html = []
                for c in components:
                    c_name = c.get("name", "Unknown")
                    c_val = c.get("contribution")
                    c_weight = c.get("weight", 0.0)
                    val_str = f"{c_val:.1f} pts" if c_val is not None else "0 pts"
                    max_pts = f"{int(c_weight * 100)} max"

                    sub_pct = 0.0
                    if c.get("subscore") is not None:
                        sub_pct = max(0.0, min(100.0, float(c.get("subscore"))))
                    elif c_val is not None and c_weight > 0:
                        sub_pct = max(0.0, min(100.0, (c_val / (c_weight * 100.0)) * 100.0))

                    comp_cards_html.append(
                        f'<div class="comp-meter-card">'
                        f'<div class="comp-meter-header">'
                        f'<span class="comp-meter-name">{c_name}</span>'
                        f'<span class="comp-meter-pts"><strong>{val_str}</strong> / {max_pts}</span>'
                        f'</div>'
                        f'<div class="comp-meter-bar-track">'
                        f'<div class="comp-meter-bar-fill" style="width: {sub_pct:.1f}%;"></div>'
                        f'</div>'
                        f'</div>'
                    )

                st.markdown(
                    f'<div class="comp-meters-grid">{"".join(comp_cards_html)}</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.info("Component data unavailable.")

        # Caption with weights read directly from engine/score.py
        weights_caption = (
            f"Weights: Energy Efficiency ({int(WEIGHT_ENERGY_EFFICIENCY * 100)}%), "
            f"Energy Intensity ({int(WEIGHT_ENERGY_INTENSITY * 100)}%), "
            f"Insulation ({int(WEIGHT_INSULATION * 100)}%), "
            f"Heating ({int(WEIGHT_HEATING * 100)}%), "
            f"Glazing ({int(WEIGHT_GLAZING * 100)}%), "
            f"Renewables ({int(WEIGHT_RENEWABLE * 100)}%), "
            f"Smart Controls ({int(WEIGHT_SMART_CONTROLS * 100)}%)."
        )
        st.caption(weights_caption)

        st.markdown("#### Why this home is flagged")
        if flags:
            for flag in flags:
                st.markdown(f"- {flag}")
        else:
            st.markdown("No flags")

    # 5. Section "Suggested upgrades"
    with st.container(border=True):
        st.subheader("Suggested upgrades")
        st.caption("Recommended improvements suited to your home and their individual energy savings.")

        if retrofits:
            table_rows = []
            for r in retrofits:
                table_rows.append({
                    "Upgrade": r.get("name", "Unknown"),
                    "How suitable": f'<span class="suitability-pill">{r.get("suitability", "Medium")}</span>',
                    "Electricity": format_kwh_words(r.get("elec_saving_kwh")),
                    "Gas": format_kwh_words(r.get("gas_saving_kwh")),
                    "Why": r.get("reason", ""),
                })
            df_retrofits = pd.DataFrame(table_rows)
            st.markdown(
                df_retrofits.to_html(index=False, escape=False, classes="translucent-table"),
                unsafe_allow_html=True,
            )
        else:
            st.info("No upgrades recommended for this home.")

    # 6. Section "Try different upgrades"
    with st.container(border=True):
        st.subheader("Try different upgrades")
        st.caption("Test different combinations using the sidebar and compare single savings with the package.")

        if not selected_retrofits:
            st.warning("⚠️ No retrofit selected. Showing baseline figures with zero retrofit savings.")

        st.markdown("#### Single vs package")
        table_rows = []
        for r_id, r_info in whatif_res.get("single", {}).items():
            r_name = r_info.get("name") or r_id.replace("_", " ").title()
            table_rows.append({
                "Retrofit": r_name,
                "Electricity (kWh/yr)": f"{int(round(r_info.get('elec_saving_kwh', 0.0))):,}",
                "Gas (kWh/yr)": f"{int(round(r_info.get('gas_saving_kwh', 0.0))):,}",
                "Carbon (kg CO2e/yr)": f"{int(round(r_info.get('carbon_saving_kg', 0.0))):,}",
            })

        sum_singles = whatif_res.get("sum_of_singles") or {}
        table_rows.append({
            "Retrofit": "Sum of singles",
            "Electricity (kWh/yr)": f"{int(round(sum_singles.get('elec_saving_kwh', 0.0))):,}",
            "Gas (kWh/yr)": f"{int(round(sum_singles.get('gas_saving_kwh', 0.0))):,}",
            "Carbon (kg CO2e/yr)": f"{int(round(sum_singles.get('carbon_saving_kg', 0.0))):,}",
        })

        table_rows.append({
            "Retrofit": "Package",
            "Electricity (kWh/yr)": f"{int(round(pkg_elec)):,}" if pkg_elec is not None else "0",
            "Gas (kWh/yr)": f"{int(round(pkg_gas)):,}" if pkg_gas is not None else "0",
            "Carbon (kg CO2e/yr)": f"{int(round(pkg_carbon)):,}" if pkg_carbon is not None else "0",
        })

        gap = whatif_res.get("interaction_gap") or {}
        table_rows.append({
            "Retrofit": "Difference (overlap)",
            "Electricity (kWh/yr)": f"{int(round(gap.get('elec_saving_kwh', 0.0))):,}",
            "Gas (kWh/yr)": f"{int(round(gap.get('gas_saving_kwh', 0.0))):,}",
            "Carbon (kg CO2e/yr)": f"{int(round(gap.get('carbon_saving_kg', 0.0))):,}",
        })

        df_whatif = pd.DataFrame(table_rows)
        st.markdown(
            df_whatif.to_html(index=False, escape=False, classes="translucent-table table-numeric"),
            unsafe_allow_html=True,
        )

        st.markdown("Savings overlap, so the package is smaller than the sum of the single savings.")

    # 7. Section "Savings and value"
    with st.container(border=True):
        st.subheader("Savings and value")
        st.caption("Estimated package impacts on annual energy consumption, emissions, and property value.")

        col_e, col_g, col_c = st.columns(3)
        with col_e:
            st.markdown(f"**Electricity from the grid:** {format_kwh_words(pkg_elec)}")
        with col_g:
            st.markdown(f"**Gas:** {format_kwh_words(pkg_gas)}")
        with col_c:
            st.markdown(f"**Carbon:** {format_carbon_words(pkg_carbon)}")

        st.caption("Carbon: a positive number means less carbon emitted")

        st.markdown("---")

        col_v1, col_v2 = st.columns(2)
        with col_v1:
            curr_val = property_row.get("current_value_estimate")
            if curr_val is not None:
                st.markdown(f"**Current property value:** £{int(round(float(curr_val))):,}")
            else:
                st.markdown("**Current property value:** Unavailable")

        with col_v2:
            if pkg_value is not None:
                low_val = int(round(pkg_value.get("low", 0.0)))
                high_val = int(round(pkg_value.get("high", 0.0)))
                if low_val == high_val:
                    st.markdown(
                        f"**Estimated value range:** about £{low_val:,} (indicative estimate, not a guarantee)"
                    )
                else:
                    st.markdown(
                        f"**Estimated value range:** £{low_val:,} to £{high_val:,} (indicative estimate, not a guarantee)"
                    )
            elif not selected_retrofits:
                st.markdown(
                    "**Estimated value range:** Baseline value applies (no upgrades selected)"
                )
            else:
                value_reasons = [
                    w for w in warnings_list
                    if "value range unavailable" in w.lower()
                    or "uplift" in w.lower()
                    or "current_value_estimate" in w.lower()
                    or "value model unavailable" in w.lower()
                    or "improvement potential is unavailable" in w.lower()
                ]
                detail = value_reasons[0] if value_reasons else "No uplift figure available in reference file"
                if ":" in detail:
                    detail = detail.split(":", 1)[1].strip()
                st.markdown(f"**Estimated value range:** Value estimate not available ({detail})")

    # 8. Section "Plain-English explanation"
    with st.container(border=True):
        st.subheader("Plain-English explanation")
        st.caption("A summary explaining the calculated numbers in plain, clear language.")

        if "explanations" not in st.session_state:
            st.session_state["explanations"] = {}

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

        btn_clicked = st.button(
            "Generate explanation", key=f"btn_explain_{selected_id}", type="primary"
        )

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
            st.info("Click 'Generate explanation' above to produce a plain-English summary for this property.")

    # 9. Section "Warnings and notes"
    with st.container(border=True):
        st.subheader("Warnings and notes")
        st.caption("Important model notes, data coverage notices, and physical assumptions.")

        all_warnings = list(warnings_list)
        for w in whatif_res.get("warnings", []):
            if w not in all_warnings:
                all_warnings.append(w)

        if all_warnings:
            warn_items = "".join(f"<li>{w}</li>" for w in all_warnings)
            st.markdown(
                f'<div class="warnings-card-amber">'
                f'<strong>⚠️ Active notices and data limits:</strong>'
                f'<ul class="warnings-list">{warn_items}</ul>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="warnings-card-grey">ℹ️ <strong>No warnings</strong></div>',
                unsafe_allow_html=True,
            )

    # 10. Footer
    st.markdown(
        f'<div class="app-footer">All savings, carbon and value figures are estimates, not guarantees. The data is synthetic.</div>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
