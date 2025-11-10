"""Chart export functions."""

import streamlit as st
import plotly.graph_objects as go
import os


def is_kaleido_available():
    """Check if Kaleido/Chrome is available for image export.
    
    Uses session state to cache the result to avoid repeated checks.
    
    Returns:
        Boolean indicating if image export is available
    """
    # Check session state cache first
    if 'kaleido_available' in st.session_state:
        return st.session_state.kaleido_available
    
    # Perform check and cache result
    try:
        # Try to export a simple test figure
        test_fig = go.Figure()
        test_fig.add_trace(go.Scatter(x=[1, 2], y=[1, 2]))
        test_fig.to_image(format="png", width=100, height=100)
        st.session_state.kaleido_available = True
        return True
    except Exception:
        st.session_state.kaleido_available = False
        return False


def export_chart_as_image(fig: go.Figure, format: str = 'png'):
    """Export Plotly chart as image.
    
    Args:
        fig: Plotly figure to export
        format: Export format ('png' or 'pdf')
    
    Returns:
        Image bytes or None if export fails
    """
    try:
        if format == 'png':
            img_bytes = fig.to_image(format="png", width=1200, height=800, scale=2)
            return img_bytes
        elif format == 'pdf':
            img_bytes = fig.to_image(format="pdf", width=1200, height=800)
            return img_bytes
    except Exception as e:
        # Don't show error here - let the caller handle it
        return None


def export_chart_as_html(fig: go.Figure):
    """Export Plotly chart as HTML (works without Chrome/Kaleido).
    
    Args:
        fig: Plotly figure to export
    
    Returns:
        HTML string or None if export fails
    """
    try:
        html_str = fig.to_html(include_plotlyjs='cdn')
        return html_str.encode('utf-8')
    except Exception as e:
        return None


def get_export_availability():
    """Get availability status of different export formats.
    
    Returns:
        Dictionary with availability status for each format
    """
    return {
        'png': is_kaleido_available(),
        'pdf': is_kaleido_available(),
        'html': True  # HTML always works
    }

