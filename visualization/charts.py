"""Chart creation functions for QEEG visualizations."""

import streamlit as st
import plotly.graph_objects as go
from typing import List, Optional

from config import (
    MAX_SEGMENTS_HEATMAP,
    MAX_BANDS_HEATMAP,
    MAX_SEGMENTS_3D,
    MAX_BANDS_3D
)
from utils.session_state import get_file_data_store
from data.comparison import calculate_deltas


def create_heatmap(file1: str, file2: str, delta_type: str, max_segments: int = None, max_bands: int = None, enable_sampling: bool = True) -> go.Figure:
    """Create heatmap visualization for all segments × bands.
    
    Args:
        max_segments: Maximum number of segments to display (samples if larger)
        max_bands: Maximum number of bands to display (samples if larger)
        enable_sampling: If False, process all segments/bands (may be slow for large files).
    """
    if max_segments is None:
        max_segments = MAX_SEGMENTS_HEATMAP
    if max_bands is None:
        max_bands = MAX_BANDS_HEATMAP
    
    file_data_store = get_file_data_store()
    data1 = file_data_store[file1]
    data2 = file_data_store[file2]
    
    segments = data1['segments']
    bands = data1['bands']
    
    # Sample segments and bands for large files (unless sampling is disabled)
    total_segments = len(segments)
    total_bands = len(bands)
    
    if enable_sampling and total_segments > max_segments:
        step = total_segments // max_segments
        segments = segments[::step][:max_segments]
        st.warning(f"⚠️ Large file detected ({total_segments:,} segments). Showing sample of {len(segments):,} segments for performance.")
    elif not enable_sampling and total_segments > 1000:
        st.info(f"ℹ️ Processing all {total_segments:,} segments (sampling disabled). This may take a while...")
    
    if enable_sampling and total_bands > max_bands:
        step = total_bands // max_bands
        bands = bands[::step][:max_bands]
        st.warning(f"⚠️ Large file detected ({total_bands:,} bands). Showing sample of {len(bands):,} bands for performance.")
    elif not enable_sampling and total_bands > 100:
        st.info(f"ℹ️ Processing all {total_bands:,} bands (sampling disabled). This may take a while...")
    
    # Create matrix of delta values with progress indicator
    heatmap_data = []
    progress_bar = None
    if len(segments) > 100:
        progress_bar = st.progress(0)
    
    for idx, segment in enumerate(segments):
        if progress_bar and idx % 50 == 0:
            progress_bar.progress((idx + 1) / len(segments))
        
        row = []
        for band in bands:
            val1 = data1['data'].get(segment, {}).get(band)
            val2 = data2['data'].get(segment, {}).get(band)
            if val1 is not None and val2 is not None:
                _, _, display_delta = calculate_deltas(val1, val2, delta_type)
                row.append(display_delta)
            else:
                row.append(None)
        heatmap_data.append(row)
    
    if progress_bar:
        progress_bar.progress(1.0)
    
    fig = go.Figure(data=go.Heatmap(
        z=heatmap_data,
        x=bands,
        y=segments,
        colorscale='RdBu',
        colorbar=dict(title="Delta"),
        hoverongaps=False
    ))
    
    fig.update_layout(
        title=f"Heatmap: All Segments × Bands ({file1.replace('.csv', '')} vs {file2.replace('.csv', '')})",
        xaxis_title="Band",
        yaxis_title="Segment",
        height=min(800, max(400, len(segments) * 20)),
        width=min(1200, max(600, len(bands) * 60))
    )
    
    return fig


def create_time_series(files: List[str], segment: str, band: str) -> Optional[go.Figure]:
    """Create time series trend for multiple sessions.
    
    Args:
        files: List of file names in order (baseline first, then subsequent sessions)
        segment: Segment name to plot
        band: Band name to plot
    
    Returns:
        Plotly figure or None if insufficient data
    """
    if not files or len(files) < 2:
        return None
    
    values = []
    labels = []
    missing_files = []
    
    file_data_store = get_file_data_store()
    for file in files:
        if file in file_data_store:
            data = file_data_store[file]
            val = data['data'].get(segment, {}).get(band)
            if val is not None:
                values.append(val)
                labels.append(file.replace('.csv', ''))
            else:
                # Track files that don't have data for this segment/band
                missing_files.append(file.replace('.csv', ''))
        else:
            # File not in data store
            missing_files.append(file.replace('.csv', ''))
    
    if len(values) < 2:
        return None
    
    # Warn about missing data if any files were skipped
    if missing_files:
        st.warning(f"⚠️ Some files don't have data for {segment} ({band}): {', '.join(missing_files)}")
    
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=list(range(len(labels))),
        y=values,
        mode='lines+markers',
        name=f"{segment} ({band})",
        line=dict(color='rgb(59, 130, 246)', width=3),
        marker=dict(size=10)
    ))
    
    fig.update_layout(
        title=f"Time Series Trend: {segment} ({band})",
        xaxis=dict(
            title="Session",
            tickmode='array',
            tickvals=list(range(len(labels))),
            ticktext=labels
        ),
        yaxis_title="Value",
        height=400,
        hovermode='x unified'
    )
    
    return fig


def create_3d_surface(file1: str, file2: str, delta_type: str, max_segments: int = None, max_bands: int = None, enable_sampling: bool = True) -> go.Figure:
    """Create 3D surface plot for multi-dimensional visualization.
    
    Args:
        max_segments: Maximum number of segments to display (samples if larger)
        max_bands: Maximum number of bands to display (samples if larger)
        enable_sampling: If False, process all segments/bands (may be slow for large files).
    """
    if max_segments is None:
        max_segments = MAX_SEGMENTS_3D
    if max_bands is None:
        max_bands = MAX_BANDS_3D
    
    file_data_store = get_file_data_store()
    
    # Validate files exist
    if file1 not in file_data_store:
        st.error(f"Error: File '{file1}' not found in uploaded files.")
        return None
    if file2 not in file_data_store:
        st.error(f"Error: File '{file2}' not found in uploaded files.")
        return None
    
    data1 = file_data_store[file1]
    data2 = file_data_store[file2]
    
    segments = data1['segments']
    bands = data1['bands']
    
    # Sample segments and bands for large files (3D plots need smaller samples, unless sampling is disabled)
    total_segments = len(segments)
    total_bands = len(bands)
    
    if enable_sampling and total_segments > max_segments:
        step = total_segments // max_segments
        segments = segments[::step][:max_segments]
        st.warning(f"⚠️ Large file detected ({total_segments:,} segments). Showing sample of {len(segments):,} segments for 3D visualization.")
    elif not enable_sampling and total_segments > 500:
        st.warning(f"⚠️ Processing all {total_segments:,} segments for 3D visualization (sampling disabled). This may be very slow and may cause browser issues.")
    
    if enable_sampling and total_bands > max_bands:
        step = total_bands // max_bands
        bands = bands[::step][:max_bands]
        st.warning(f"⚠️ Large file detected ({total_bands:,} bands). Showing sample of {len(bands):,} bands for 3D visualization.")
    elif not enable_sampling and total_bands > 50:
        st.warning(f"⚠️ Processing all {total_bands:,} bands for 3D visualization (sampling disabled). This may be very slow and may cause browser issues.")
    
    # Create matrix of delta values with progress indicator
    z_data = []
    progress_bar = None
    if len(segments) > 50:
        progress_bar = st.progress(0)
    
    for idx, segment in enumerate(segments):
        if progress_bar and idx % 10 == 0:
            progress_bar.progress((idx + 1) / len(segments))
        
        row = []
        for band in bands:
            val1 = data1['data'].get(segment, {}).get(band)
            val2 = data2['data'].get(segment, {}).get(band)
            if val1 is not None and val2 is not None:
                _, _, display_delta = calculate_deltas(val1, val2, delta_type)
                row.append(display_delta)
            else:
                row.append(0)
        z_data.append(row)
    
    if progress_bar:
        progress_bar.progress(1.0)
    
    # Validate we have data
    if not z_data or len(z_data) == 0:
        st.error("Error: No data available for 3D surface plot. Ensure both files have matching segments and bands.")
        return None
    
    if len(z_data[0]) == 0:
        st.error("Error: No band data available for 3D surface plot.")
        return None
    
    try:
        fig = go.Figure(data=[go.Surface(
            z=z_data,
            x=list(range(len(bands))),
            y=list(range(len(segments))),
            colorscale='RdBu',
            colorbar=dict(title="Delta"),
            hovertemplate='Segment: %{y}<br>Band: %{x}<br>Delta: %{z:.3f}<extra></extra>'
        )])
        
        fig.update_layout(
            title=f"3D Surface: All Segments × Bands ({file1.replace('.csv', '')} vs {file2.replace('.csv', '')})",
            scene=dict(
                xaxis=dict(title="Band", tickmode='array', tickvals=list(range(len(bands))), ticktext=bands),
                yaxis=dict(title="Segment", tickmode='array', tickvals=list(range(len(segments))), ticktext=segments),
                zaxis=dict(title="Delta"),
                camera=dict(eye=dict(x=1.5, y=1.5, z=1.5))
            ),
            height=700
        )
        
        return fig
    except Exception as e:
        st.error(f"Error creating 3D surface plot: {str(e)}")
        return None

