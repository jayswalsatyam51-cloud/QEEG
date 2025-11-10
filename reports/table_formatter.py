"""Table formatting and CSV export."""

import streamlit as st
import pandas as pd
from typing import Dict, List

from utils.helpers import isfinite


def create_dataframe_for_download(report_data: List[Dict], analysis_type: str, delta_type: str, file1: str, file2: str) -> pd.DataFrame:
    """Create DataFrame for download.
    
    Args:
        report_data: List of report data dictionaries
        analysis_type: Type of analysis ('single_point', 'all_segments', 'all_bands')
        delta_type: Type of delta calculation ('signed' or 'absolute')
        file1: Baseline file name
        file2: Comparison file name
    
    Returns:
        Formatted DataFrame
    """
    delta_header = "Delta (Absolute)" if delta_type == 'absolute' else "Delta (Signed)"
    
    if analysis_type == 'single_point':
        df = pd.DataFrame([{
            'Segment': d['segment'],
            'Band': d['band'],
            f'Baseline ({file1.replace(".csv", "")})': d['val1'],
            f'Comparison ({file2.replace(".csv", "")})': d['val2'],
            delta_header: d['display_delta'],
            '% Change': d['percent_change'] if isfinite(d['percent_change']) else None
        } for d in report_data])
    elif analysis_type == 'all_segments':
        df = pd.DataFrame([{
            'Segment': d['segment'],
            f'Baseline ({file1.replace(".csv", "")})': d['val1'],
            f'Comparison ({file2.replace(".csv", "")})': d['val2'],
            delta_header: d['display_delta'],
            '% Change': d['percent_change'] if isfinite(d['percent_change']) else None,
            'Status': 'FLAGGED' if d.get('is_flagged', False) else '-'
        } for d in report_data])
    else:  # all_bands
        df = pd.DataFrame([{
            'Band': d['band'],
            f'Baseline ({file1.replace(".csv", "")})': d['val1'],
            f'Comparison ({file2.replace(".csv", "")})': d['val2'],
            delta_header: d['display_delta'],
            '% Change': d['percent_change'] if isfinite(d['percent_change']) else None,
            'Status': 'FLAGGED' if d.get('is_flagged', False) else '-'
        } for d in report_data])
    
    return df


def display_report_table(report_data: List[Dict], analysis_type: str, delta_type: str, file1: str, file2: str):
    """Display report table.
    
    Args:
        report_data: List of report data dictionaries
        analysis_type: Type of analysis ('single_point', 'all_segments', 'all_bands')
        delta_type: Type of delta calculation ('signed' or 'absolute')
        file1: Baseline file name
        file2: Comparison file name
    """
    df = create_dataframe_for_download(report_data, analysis_type, delta_type, file1, file2)
    
    # Format percent change for display
    if '% Change' in df.columns:
        df_display = df.copy()
        df_display['% Change'] = df_display['% Change'].apply(
            lambda x: f"{x:.2f}%" if pd.notna(x) and isfinite(x) else "N/A"
        )
    else:
        df_display = df
    
    st.dataframe(df_display, use_container_width=True, hide_index=True)

