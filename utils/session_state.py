"""Session state management for QEEG Change Tracker application."""

import streamlit as st

# Session state keys
FILE_DATA_STORE = 'file_data_store'
CURRENT_COMPARISON_DATA = 'current_comparison_data'
API_KEY = 'api_key'
API_KEY_INPUT = 'api_key_input'
INTERPRETATION_TEXT = 'interpretation_text'
INTERPRETATION_SOURCES = 'interpretation_sources'
ENABLE_SAMPLING = 'enable_sampling'
TIME_SERIES_FILES = 'time_series_files'


def init_session_state():
    """Initialize all session state variables."""
    if FILE_DATA_STORE not in st.session_state:
        st.session_state[FILE_DATA_STORE] = {}
    if CURRENT_COMPARISON_DATA not in st.session_state:
        st.session_state[CURRENT_COMPARISON_DATA] = None
    if API_KEY not in st.session_state:
        st.session_state[API_KEY] = ''
    if INTERPRETATION_TEXT not in st.session_state:
        st.session_state[INTERPRETATION_TEXT] = None
    if INTERPRETATION_SOURCES not in st.session_state:
        st.session_state[INTERPRETATION_SOURCES] = []


def get_file_data_store():
    """Get the file data store from session state."""
    return st.session_state.get(FILE_DATA_STORE, {})


def set_file_data_store(value):
    """Set the file data store in session state."""
    st.session_state[FILE_DATA_STORE] = value


def get_current_comparison_data():
    """Get current comparison data from session state."""
    return st.session_state.get(CURRENT_COMPARISON_DATA)


def set_current_comparison_data(value):
    """Set current comparison data in session state."""
    st.session_state[CURRENT_COMPARISON_DATA] = value


def get_api_key():
    """Get API key from session state."""
    return st.session_state.get(API_KEY, '')


def set_api_key(value):
    """Set API key in session state."""
    st.session_state[API_KEY] = value


def get_interpretation_text():
    """Get interpretation text from session state."""
    return st.session_state.get(INTERPRETATION_TEXT)


def set_interpretation_text(value):
    """Set interpretation text in session state."""
    st.session_state[INTERPRETATION_TEXT] = value


def get_interpretation_sources():
    """Get interpretation sources from session state."""
    return st.session_state.get(INTERPRETATION_SOURCES, [])


def set_interpretation_sources(value):
    """Set interpretation sources in session state."""
    st.session_state[INTERPRETATION_SOURCES] = value

