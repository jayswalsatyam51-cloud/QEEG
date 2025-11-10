"""Configuration and constants for QEEG Change Tracker application."""

import streamlit as st

# ReportLab availability check
try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

# Page configuration
PAGE_CONFIG = {
    'page_title': "QEEG Change Tracker & Interpreter",
    'page_icon': "🧠",
    'layout': "wide",
    'initial_sidebar_state': "expanded"
}

# Custom CSS
CUSTOM_CSS = """
    <style>
        .main-header {
            text-align: center;
            padding: 2rem 0;
        }
        .stButton>button {
            width: 100%;
        }
        .metric-container {
            background-color: #f8fafc;
            padding: 1rem;
            border-radius: 0.5rem;
            border: 1px solid #e5e7eb;
        }
    </style>
"""

# Performance and sampling constants
MAX_SEGMENTS_ALL_SEGMENTS = 5000
MAX_BANDS_ALL_BANDS = 200
MAX_SEGMENTS_HEATMAP = 500
MAX_BANDS_HEATMAP = 50
MAX_SEGMENTS_3D = 200
MAX_BANDS_3D = 30
CHART_MAX_POINTS = 2000
LARGE_LIST_THRESHOLD = 1000

# Statistical thresholds
FLAGGING_STD_DEV_THRESHOLD = 1.5
MIN_STD_DEV_FOR_FLAGGING = 0.01

def setup_page_config():
    """Configure Streamlit page settings."""
    st.set_page_config(**PAGE_CONFIG)

def apply_custom_css():
    """Apply custom CSS styles."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

