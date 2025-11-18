"""Main entry point for QEEG Change Tracker & Interpreter application."""

import streamlit as st

from config import setup_page_config, apply_custom_css
from utils.session_state import init_session_state
from ai.api_client import initialize_genai
from ui.sidebar import render_sidebar
from ui.main_content import render_main_content

# Page configuration
setup_page_config()
apply_custom_css()

# Initialize session state
init_session_state()

# Initialize genai with API key from secrets or environment
initialize_genai()

# Main header
st.markdown(
    '<div class="main-header"><h1>🧠 QEEG Change Tracker & Interpreter</h1><p>Upload your QEEG CSV files, graph changes between sessions, and get AI-powered interpretations.</p></div>',
    unsafe_allow_html=True
)

# Render sidebar
render_sidebar()

# Render main content
render_main_content()
