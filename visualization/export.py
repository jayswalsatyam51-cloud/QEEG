"""Chart export functions."""

import streamlit as st
import plotly.graph_objects as go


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
        st.error(f"Error exporting chart: {str(e)}")
        return None

