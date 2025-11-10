"""Comparison logic for QEEG data."""

import streamlit as st
from typing import Dict, List, Tuple

from config import (
    MAX_SEGMENTS_ALL_SEGMENTS,
    MAX_BANDS_ALL_BANDS,
    CHART_MAX_POINTS,
    FLAGGING_STD_DEV_THRESHOLD,
    MIN_STD_DEV_FOR_FLAGGING
)
from utils.session_state import (
    get_file_data_store,
    set_current_comparison_data
)


def calculate_deltas(val1: float, val2: float, delta_type: str) -> Tuple[float, float, float]:
    """Calculate signed delta, percent change, and display delta."""
    signed_delta = val2 - val1
    percent_change = (signed_delta / val1 * 100) if val1 != 0 else (0 if signed_delta == 0 else float('inf'))
    display_delta = abs(signed_delta) if delta_type == 'absolute' else signed_delta
    return signed_delta, percent_change, display_delta


def get_stats(values: List[float]) -> Dict[str, float]:
    """Calculate statistics for a list of values."""
    if not values:
        return {'mean': 0, 'std_dev': 0, 'min': 0, 'max': 0}
    
    mean = sum(values) / len(values)
    variance = sum((x - mean) ** 2 for x in values) / len(values)
    std_dev = variance ** 0.5
    return {
        'mean': mean,
        'std_dev': std_dev,
        'min': min(values),
        'max': max(values)
    }


def run_single_point_comparison(file1: str, file2: str, segment: str, band: str, delta_type: str):
    """Run single point comparison."""
    if not file1 or not file2 or file1 == '' or file2 == '':
        st.error("Please select both baseline and comparison files.")
        return False
    
    file_data_store = get_file_data_store()
    if file1 not in file_data_store or file2 not in file_data_store:
        st.error(f"One or both selected files are not available. Available files: {list(file_data_store.keys())}")
        return False
    
    data1 = file_data_store[file1]
    data2 = file_data_store[file2]
    
    # Use .get() to handle potential key mismatches (string vs float)
    segment_data1 = data1['data'].get(segment)
    segment_data2 = data2['data'].get(segment)
    
    # If not found, try to find by converting segment to float and back
    if segment_data1 is None or segment_data2 is None:
        # Try to find segment by converting to float and matching
        for key in data1['data'].keys():
            try:
                if abs(float(str(key)) - float(segment)) < 0.0001:
                    segment = str(key)
                    segment_data1 = data1['data'][segment]
                    segment_data2 = data2['data'].get(segment)
                    break
            except (ValueError, TypeError):
                continue
    
    if segment_data1 is None or segment_data2 is None:
        st.error(f"Segment '{segment}' not found in one or both files.")
        return False
    
    val1 = segment_data1.get(band)
    val2 = segment_data2.get(band)
    
    if val1 is None or val2 is None:
        st.error("One or more selected data points are missing or invalid.")
        return False
    
    signed_delta, percent_change, display_delta = calculate_deltas(val1, val2, delta_type)
    
    # Store for interpretation
    set_current_comparison_data({
        'type': 'single',
        'data': {
            'file1': file1,
            'file2': file2,
            'segment': segment,
            'band': band,
            'val1': val1,
            'val2': val2,
            'delta': signed_delta
        },
        'chart_data': {
            'type': 'single',
            'fig': None,  # Will be created in display
            'metrics': {
                'val1': val1,
                'val2': val2,
                'display_delta': display_delta,
                'signed_delta': signed_delta,
                'percent_change': percent_change,
                'delta_type': delta_type
            },
            'file1': file1,
            'file2': file2,
            'segment': segment,
            'band': band
        },
        'table_data': [{
            'segment': segment,
            'band': band,
            'val1': val1,
            'val2': val2,
            'signed_delta': signed_delta,
            'display_delta': display_delta,
            'percent_change': percent_change
        }],
        'analysis_type': 'single_point',
        'delta_type': delta_type
    })
    
    return True


def run_all_segments_comparison(file1: str, file2: str, band: str, delta_type: str, max_segments: int = None, enable_sampling: bool = True):
    """Run all segments comparison for a given band.
    
    Args:
        max_segments: Maximum number of segments to process/display. 
                      For large files, samples data to prevent performance issues.
        enable_sampling: If False, process all segments (may be slow for large files).
    """
    if max_segments is None:
        max_segments = MAX_SEGMENTS_ALL_SEGMENTS
    
    if not file1 or not file2 or file1 == '' or file2 == '':
        st.error("Please select both baseline and comparison files.")
        return False
    
    file_data_store = get_file_data_store()
    if file1 not in file_data_store or file2 not in file_data_store:
        st.error(f"One or both selected files are not available. Available files: {list(file_data_store.keys())}")
        return False
    
    data1 = file_data_store[file1]
    data2 = file_data_store[file2]
    
    segments = data1['segments']
    total_segments = len(segments)
    
    # For large files, sample segments to improve performance (unless sampling is disabled)
    if enable_sampling and total_segments > max_segments:
        # Use systematic sampling for better distribution
        step = total_segments // max_segments
        sampled_segments = segments[::step][:max_segments]
        st.warning(f"⚠️ Large file detected ({total_segments:,} segments). Showing sample of {len(sampled_segments):,} segments for performance.")
    else:
        sampled_segments = segments
        if not enable_sampling and total_segments > 1000:
            st.info(f"ℹ️ Processing all {total_segments:,} segments (sampling disabled). This may take a while...")
    
    report_data = []
    
    # Progress bar for large files
    progress_bar = None
    if total_segments > 1000:
        progress_bar = st.progress(0)
        total_to_process = len(sampled_segments)
    
    # First pass: collect all valid data
    for idx, segment in enumerate(sampled_segments):
        if progress_bar and idx % 100 == 0:
            progress_bar.progress((idx + 1) / total_to_process)
        
        val1 = data1['data'].get(segment, {}).get(band)
        val2 = data2['data'].get(segment, {}).get(band)
        
        if val1 is not None and val2 is not None:
            signed_delta, percent_change, display_delta = calculate_deltas(val1, val2, delta_type)
            report_data.append({
                'segment': segment,
                'band': band,
                'val1': val1,
                'val2': val2,
                'signed_delta': signed_delta,
                'display_delta': display_delta,
                'percent_change': percent_change
            })
    
    if progress_bar:
        progress_bar.progress(1.0)
    
    if not report_data:
        st.error("No valid data found for comparison.")
        return False
    
    # Calculate stats for flagging
    deltas = [d['display_delta'] for d in report_data]
    stats = get_stats(deltas)
    threshold = stats['std_dev'] * FLAGGING_STD_DEV_THRESHOLD
    
    # Flag items
    for item in report_data:
        item['is_flagged'] = stats['std_dev'] > MIN_STD_DEV_FOR_FLAGGING and abs(item['display_delta'] - stats['mean']) > threshold
    
    # Limit chart data points for performance (max 2000 points for smooth rendering, unless sampling is disabled)
    chart_max_points = CHART_MAX_POINTS
    if enable_sampling and len(report_data) > chart_max_points:
        # Sort by absolute delta and take top points
        sorted_data = sorted(report_data, key=lambda x: abs(x['display_delta']), reverse=True)
        chart_data_points = sorted_data[:chart_max_points]
        # Sort back by original order for display
        chart_data_points = sorted(chart_data_points, key=lambda x: sampled_segments.index(x['segment']) if x['segment'] in sampled_segments else 0)
    else:
        chart_data_points = report_data
    
    # Store for interpretation and display
    set_current_comparison_data({
        'type': 'comprehensive',
        'data': {
            'analysis_mode': 'All Segments',
            'context': f'Band: {band}',
            'file1': file1,
            'file2': file2,
            'report_data': report_data,
            'total_segments': total_segments,
            'displayed_segments': len(report_data)
        },
        'chart_data': {
            'type': 'all_segments',
            'labels': [d['segment'] for d in chart_data_points],
            'values': [d['display_delta'] for d in chart_data_points],
            'colors': ['rgba(253, 224, 71, 0.7)' if d['is_flagged'] else ('rgba(16, 185, 129, 0.6)' if d['signed_delta'] >= 0 else 'rgba(239, 68, 68, 0.6)') for d in chart_data_points],
            'band': band,
            'file1': file1,
            'file2': file2
        },
        'table_data': report_data,
        'analysis_type': 'all_segments',
        'delta_type': delta_type
    })
    
    return True


def run_all_bands_comparison(file1: str, file2: str, segment: str, delta_type: str, max_bands: int = None, enable_sampling: bool = True):
    """Run all bands comparison for a given segment.
    
    Args:
        max_bands: Maximum number of bands to process/display. 
                   For large files, samples data to prevent performance issues.
        enable_sampling: If False, process all bands (may be slow for large files).
    """
    if max_bands is None:
        max_bands = MAX_BANDS_ALL_BANDS
    
    if not file1 or not file2 or file1 == '' or file2 == '':
        st.error("Please select both baseline and comparison files.")
        return False
    
    file_data_store = get_file_data_store()
    if file1 not in file_data_store or file2 not in file_data_store:
        st.error(f"One or both selected files are not available. Available files: {list(file_data_store.keys())}")
        return False
    
    data1 = file_data_store[file1]
    data2 = file_data_store[file2]
    
    bands = data1['bands']
    total_bands = len(bands)
    
    # For large files, sample bands to improve performance (unless sampling is disabled)
    if enable_sampling and total_bands > max_bands:
        # Use systematic sampling for better distribution
        step = total_bands // max_bands
        sampled_bands = bands[::step][:max_bands]
        st.warning(f"⚠️ Large file detected ({total_bands:,} bands). Showing sample of {len(sampled_bands):,} bands for performance.")
    else:
        sampled_bands = bands
        if not enable_sampling and total_bands > 100:
            st.info(f"ℹ️ Processing all {total_bands:,} bands (sampling disabled). This may take a while...")
    
    report_data = []
    
    # Progress bar for large files
    progress_bar = None
    if total_bands > 100:
        progress_bar = st.progress(0)
        total_to_process = len(sampled_bands)
    
    # First pass: collect all valid data
    for idx, band in enumerate(sampled_bands):
        if progress_bar and idx % 20 == 0:
            progress_bar.progress((idx + 1) / total_to_process)
        
        val1 = data1['data'].get(segment, {}).get(band)
        val2 = data2['data'].get(segment, {}).get(band)
        
        if val1 is not None and val2 is not None:
            signed_delta, percent_change, display_delta = calculate_deltas(val1, val2, delta_type)
            report_data.append({
                'segment': segment,
                'band': band,
                'val1': val1,
                'val2': val2,
                'signed_delta': signed_delta,
                'display_delta': display_delta,
                'percent_change': percent_change
            })
    
    if progress_bar:
        progress_bar.progress(1.0)
    
    if not report_data:
        st.error("No valid data found for comparison.")
        return False
    
    # Calculate stats for flagging
    deltas = [d['display_delta'] for d in report_data]
    stats = get_stats(deltas)
    threshold = stats['std_dev'] * FLAGGING_STD_DEV_THRESHOLD
    
    # Flag items
    for item in report_data:
        item['is_flagged'] = stats['std_dev'] > MIN_STD_DEV_FOR_FLAGGING and abs(item['display_delta'] - stats['mean']) > threshold
    
    # Limit chart data points for performance (max 2000 points for smooth rendering, unless sampling is disabled)
    chart_max_points = CHART_MAX_POINTS
    if enable_sampling and len(report_data) > chart_max_points:
        # Sort by absolute delta and take top points
        sorted_data = sorted(report_data, key=lambda x: abs(x['display_delta']), reverse=True)
        chart_data_points = sorted_data[:chart_max_points]
        # Sort back by original order for display
        chart_data_points = sorted(chart_data_points, key=lambda x: sampled_bands.index(x['band']) if x['band'] in sampled_bands else 0)
    else:
        chart_data_points = report_data
    
    # Store for interpretation and display
    set_current_comparison_data({
        'type': 'comprehensive',
        'data': {
            'analysis_mode': 'All Bands',
            'context': f'Segment: {segment}',
            'file1': file1,
            'file2': file2,
            'report_data': report_data,
            'total_bands': total_bands,
            'displayed_bands': len(report_data)
        },
        'chart_data': {
            'type': 'all_bands',
            'labels': [d['band'] for d in chart_data_points],
            'values': [d['display_delta'] for d in chart_data_points],
            'colors': ['rgba(253, 224, 71, 0.7)' if d['is_flagged'] else ('rgba(16, 185, 129, 0.6)' if d['signed_delta'] >= 0 else 'rgba(239, 68, 68, 0.6)') for d in chart_data_points],
            'segment': segment,
            'file1': file1,
            'file2': file2
        },
        'table_data': report_data,
        'analysis_type': 'all_bands',
        'delta_type': delta_type
    })
    
    return True

