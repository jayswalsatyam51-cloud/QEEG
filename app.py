import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from io import StringIO, BytesIO
import json
import os
from typing import Dict, List, Tuple, Optional
import google.generativeai as genai
import base64
from datetime import datetime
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
st.set_page_config(
    page_title="QEEG Change Tracker & Interpreter",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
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
""", unsafe_allow_html=True)

# Initialize session state
if 'file_data_store' not in st.session_state:
    st.session_state.file_data_store = {}
if 'current_comparison_data' not in st.session_state:
    st.session_state.current_comparison_data = None
if 'api_key' not in st.session_state:
    st.session_state.api_key = ''

# API Configuration - Check both environment variable and session state
def get_api_key():
    """Get API key from session state or environment variable."""
    if st.session_state.api_key:
        return st.session_state.api_key
    return os.getenv('GEMINI_API_KEY', '')

# Configure API if key is available
API_KEY = get_api_key()
if API_KEY:
    genai.configure(api_key=API_KEY)

def update_api_key():
    """Update API key in session state and configure genai."""
    new_key = st.session_state.api_key_input
    st.session_state.api_key = new_key
    if new_key:
        genai.configure(api_key=new_key)
    else:
        # Fall back to environment variable
        env_key = os.getenv('GEMINI_API_KEY', '')
        if env_key:
            genai.configure(api_key=env_key)

@st.cache_data(show_spinner="Processing CSV file...")
def process_csv_data(filename: str, file_content: str) -> Optional[Dict]:
    """Process CSV data and extract segments, bands, and data map.
    Handles two formats:
    1. With headers: Row 1 has band names, Column 1 has segment names
    2. Without headers: Raw data matrix - auto-generates segment and band names
    
    Cached to avoid reprocessing large files on every rerun.
    """
    try:
        # Read CSV - read first few rows to detect format
        df_temp = pd.read_csv(StringIO(file_content), nrows=3)
        first_col = df_temp.columns[0] if len(df_temp.columns) > 0 else None
        
        # Read full CSV with first column as string to preserve segment names
        if first_col:
            df = pd.read_csv(StringIO(file_content), dtype={first_col: str})
        else:
            df = pd.read_csv(StringIO(file_content))
        
        # Detect format: Check if first row (excluding first col) contains numeric values
        # If yes, it's likely a raw data matrix without headers
        first_row_values = df.iloc[0, 1:].tolist() if len(df) > 0 else []
        first_col_values = df.iloc[:, 0].tolist() if len(df) > 0 else []
        
        # Check if first row values are numeric (raw data format)
        is_numeric_first_row = False
        if first_row_values:
            try:
                # Try to convert first few values to float
                test_vals = [str(v).strip() for v in first_row_values[:3] if pd.notna(v)]
                if test_vals:
                    [float(v) for v in test_vals]
                    is_numeric_first_row = True
            except (ValueError, TypeError):
                is_numeric_first_row = False
        
        # Check if first column values are numeric (raw data format)
        is_numeric_first_col = False
        if first_col_values:
            try:
                # Try to convert first few values to float
                test_vals = [str(v).strip() for v in first_col_values[:3] if pd.notna(v)]
                if test_vals:
                    [float(v) for v in test_vals]
                    is_numeric_first_col = True
            except (ValueError, TypeError):
                is_numeric_first_col = False
        
        # Determine if this is a raw data matrix (no headers)
        is_raw_data = is_numeric_first_row and is_numeric_first_col
        
        if is_raw_data:
            # Raw data format: Auto-generate segment and band names
            num_segments = len(df)
            num_bands = len(df.columns) - 1  # Exclude first column
            
            # Generate band names (Band_1, Band_2, etc.)
            bands = [f"Band_{i+1}" for i in range(num_bands)]
            
            # Generate segment names (Segment_1, Segment_2, etc.)
            segments = [f"Segment_{i+1}" for i in range(num_segments)]
            
            data_map = {}
            
            for idx, row in df.iterrows():
                segment_name = segments[idx]
                data_map[segment_name] = {}
                
                # Read data values (skip first column which is also numeric)
                for j in range(num_bands):
                    value = row.iloc[j + 1]  # Skip first column
                    try:
                        val = float(value) if pd.notna(value) else None
                    except (ValueError, TypeError):
                        val = None
                    data_map[segment_name][bands[j]] = val
        else:
            # Standard format: Row 1 has band names, Column 1 has segment names
            # First row contains band names (starting from column 2)
            bands = [str(b).strip() for b in df.columns[1:].tolist()]
            
            # First column contains segment names (starting from row 2)
            segments = []
            data_map = {}
            
            for idx, row in df.iterrows():
                # Get segment name and ensure it's a string
                segment_raw = row.iloc[0]
                # Handle both string and numeric segment names
                if pd.isna(segment_raw):
                    continue
                
                # Convert to string, handling float conversion issues
                if isinstance(segment_raw, float):
                    # If it's a float, convert to string without scientific notation
                    segment_name = f"{segment_raw:.10f}".rstrip('0').rstrip('.')
                    if segment_name.endswith('.'):
                        segment_name = segment_name[:-1]
                else:
                    segment_name = str(segment_raw).strip()
                
                if not segment_name or segment_name == 'nan':
                    continue
                
                segments.append(segment_name)
                data_map[segment_name] = {}
                
                for j, band in enumerate(bands):
                    value = row.iloc[j + 1]
                    try:
                        val = float(value) if pd.notna(value) else None
                    except (ValueError, TypeError):
                        val = None
                    data_map[segment_name][band] = val
        
        return {
            'segments': segments,
            'bands': bands,
            'data': data_map
        }
    except Exception as e:
        st.error(f"Error processing {filename}: {str(e)}")
        return None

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
    
    if file1 not in st.session_state.file_data_store or file2 not in st.session_state.file_data_store:
        st.error(f"One or both selected files are not available. Available files: {list(st.session_state.file_data_store.keys())}")
        return False
    
    data1 = st.session_state.file_data_store[file1]
    data2 = st.session_state.file_data_store[file2]
    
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
    st.session_state.current_comparison_data = {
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
    }
    
    return True

def run_all_segments_comparison(file1: str, file2: str, band: str, delta_type: str, max_segments: int = 5000, enable_sampling: bool = True):
    """Run all segments comparison for a given band.
    
    Args:
        max_segments: Maximum number of segments to process/display. 
                      For large files, samples data to prevent performance issues.
        enable_sampling: If False, process all segments (may be slow for large files).
    """
    if not file1 or not file2 or file1 == '' or file2 == '':
        st.error("Please select both baseline and comparison files.")
        return False
    
    if file1 not in st.session_state.file_data_store or file2 not in st.session_state.file_data_store:
        st.error(f"One or both selected files are not available. Available files: {list(st.session_state.file_data_store.keys())}")
        return False
    
    data1 = st.session_state.file_data_store[file1]
    data2 = st.session_state.file_data_store[file2]
    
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
    threshold = stats['std_dev'] * 1.5
    
    # Flag items
    for item in report_data:
        item['is_flagged'] = stats['std_dev'] > 0.01 and abs(item['display_delta'] - stats['mean']) > threshold
    
    # Limit chart data points for performance (max 2000 points for smooth rendering, unless sampling is disabled)
    chart_max_points = 2000
    if enable_sampling and len(report_data) > chart_max_points:
        # Sort by absolute delta and take top points
        sorted_data = sorted(report_data, key=lambda x: abs(x['display_delta']), reverse=True)
        chart_data_points = sorted_data[:chart_max_points]
        # Sort back by original order for display
        chart_data_points = sorted(chart_data_points, key=lambda x: sampled_segments.index(x['segment']) if x['segment'] in sampled_segments else 0)
    else:
        chart_data_points = report_data
    
    # Store for interpretation and display
    st.session_state.current_comparison_data = {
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
    }
    
    return True

def run_all_bands_comparison(file1: str, file2: str, segment: str, delta_type: str, max_bands: int = 200, enable_sampling: bool = True):
    """Run all bands comparison for a given segment.
    
    Args:
        max_bands: Maximum number of bands to process/display. 
                   For large files, samples data to prevent performance issues.
        enable_sampling: If False, process all bands (may be slow for large files).
    """
    if not file1 or not file2 or file1 == '' or file2 == '':
        st.error("Please select both baseline and comparison files.")
        return False
    
    if file1 not in st.session_state.file_data_store or file2 not in st.session_state.file_data_store:
        st.error(f"One or both selected files are not available. Available files: {list(st.session_state.file_data_store.keys())}")
        return False
    
    data1 = st.session_state.file_data_store[file1]
    data2 = st.session_state.file_data_store[file2]
    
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
    threshold = stats['std_dev'] * 1.5
    
    # Flag items
    for item in report_data:
        item['is_flagged'] = stats['std_dev'] > 0.01 and abs(item['display_delta'] - stats['mean']) > threshold
    
    # Limit chart data points for performance (max 2000 points for smooth rendering, unless sampling is disabled)
    chart_max_points = 2000
    if enable_sampling and len(report_data) > chart_max_points:
        # Sort by absolute delta and take top points
        sorted_data = sorted(report_data, key=lambda x: abs(x['display_delta']), reverse=True)
        chart_data_points = sorted_data[:chart_max_points]
        # Sort back by original order for display
        chart_data_points = sorted(chart_data_points, key=lambda x: sampled_bands.index(x['band']) if x['band'] in sampled_bands else 0)
    else:
        chart_data_points = report_data
    
    # Store for interpretation and display
    st.session_state.current_comparison_data = {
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
    }
    
    return True

def create_dataframe_for_download(report_data: List[Dict], analysis_type: str, delta_type: str, file1: str, file2: str) -> pd.DataFrame:
    """Create DataFrame for download."""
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
    """Display report table."""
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

def isfinite(value):
    """Check if value is finite."""
    try:
        return abs(value) != float('inf') and not pd.isna(value)
    except:
        return False

def get_available_models(api_key: str):
    """Get list of available Gemini models."""
    try:
        genai.configure(api_key=api_key)
        models = genai.list_models()
        available = []
        for model in models:
            if 'generateContent' in model.supported_generation_methods:
                available.append(model.name)
        return available
    except Exception as e:
        return []

def fetch_interpretation():
    """Fetch interpretation from Gemini API."""
    if not st.session_state.current_comparison_data:
        return None, []
    
    # Get API key from session state or environment
    api_key = get_api_key()
    if not api_key:
        return "API key not configured. Please enter your Gemini API key in the sidebar or set GEMINI_API_KEY environment variable.", []
    
    try:
        # Configure API with current key
        genai.configure(api_key=api_key)
        
        # Get available models
        available_models = get_available_models(api_key)
        
        # Try different model names in order of preference
        model_names = [
            'gemini-pro',
            'models/gemini-pro',
            'gemini-1.5-pro-latest',
            'models/gemini-1.5-pro-latest',
            'gemini-1.5-flash-latest',
            'models/gemini-1.5-flash-latest',
        ]
        
        # Add available models from API to the list
        if available_models:
            # Filter to only gemini models and add them first
            gemini_models = [m for m in available_models if 'gemini' in m.lower()]
            model_names = gemini_models + model_names
        
        model = None
        last_error = None
        working_model = None
        
        # Try each model name until one works
        for model_name in model_names:
            try:
                model = genai.GenerativeModel(
                    model_name=model_name,
                    system_instruction=get_system_prompt()
                )
                # Test if model works by trying to generate
                user_query = build_user_query()
                response = model.generate_content(user_query)
                text = response.text
                working_model = model_name
                sources = []
                
                # Try to extract grounding sources if available
                try:
                    if hasattr(response, 'candidates') and response.candidates:
                        candidate = response.candidates[0]
                        if hasattr(candidate, 'grounding_metadata') and candidate.grounding_metadata:
                            if hasattr(candidate.grounding_metadata, 'grounding_chunks'):
                                for chunk in candidate.grounding_metadata.grounding_chunks:
                                    if hasattr(chunk, 'web') and chunk.web:
                                        sources.append({
                                            'title': getattr(chunk.web, 'title', ''),
                                            'uri': getattr(chunk.web, 'uri', '')
                                        })
                except Exception:
                    # If grounding extraction fails, continue without sources
                    pass
                
                return text, sources
                
            except Exception as e:
                last_error = e
                continue
        
        # If all models failed, return error with available models info
        error_msg = f"Error: Could not find a working Gemini model.\n\n"
        if available_models:
            error_msg += f"Available models: {', '.join(available_models[:5])}\n\n"
        if last_error:
            error_msg += f"Last error: {str(last_error)}"
        return error_msg, []
        
    except Exception as e:
        return f"Error fetching interpretation: {str(e)}", []

def get_system_prompt() -> str:
    """Get system prompt based on comparison type."""
    if st.session_state.current_comparison_data['type'] == 'single':
        return """You are an expert QEEG/Neuroscience research assistant. Your role is to analyze a specific change in QEEG data (likely z-scores) and provide potential clinical interpretations based on grounded, public web knowledge.

RULES:
1. **DO NOT DIAGNOSE.** Never state that a change *causes* or *is* a condition.
2. Use cautious language: "is often associated with," "may be correlated with," "could suggest," "is an area of interest for..."
3. Keep the interpretation concise (2-3 paragraphs).
4. Focus on the *specific change* provided (e.g., a decrease in Theta at Fp1-Fp2).
5. Always cite the web sources provided by the grounding tool."""
    else:
        return """You are an expert QEEG/Neuroscience research assistant. A user has run a comprehensive analysis comparing two QEEG sessions. Your role is to provide a holistic summary of the *most significant changes* based on the data provided, using grounded, public web knowledge.

The user has provided a summary of:
1. **"Flagged" items:** Changes that were statistically significant ( > 1.5 SD) compared to the *mean change* across the whole set. These are high-priority areas.
2. **"Top" items:** The largest absolute changes (deltas) in the set.

RULES:
1. **DO NOT DIAGNOSE.**
2. **Synthesize, don't just list.** Look for patterns (e.g., "a widespread increase in frontal Theta," "a significant reduction of Beta activity in posterior regions").
3. Start with a high-level summary of the main patterns.
4. Then, call out 2-3 of the most interesting "flagged" or "top" changes and what they *may be associated with*.
5. Use cautious language: "A notable pattern is...", "This collection of changes could suggest...", "The flagged changes in [Region] are often discussed in literature regarding..."
6. Always cite the web sources provided by the grounding tool."""

def build_user_query() -> str:
    """Build user query based on comparison type."""
    comp_data = st.session_state.current_comparison_data
    
    if comp_data['type'] == 'single':
        d = comp_data['data']
        change_desc = "increase" if d['delta'] > 0 else "decrease"
        change_dir = "positive" if d['delta'] > 0 else "negative"
        pct_change = abs((d['delta'] / d['val1']) * 100) if d['val1'] != 0 else 0
        
        return f"""Analyze a QEEG change for a client.
- **Segment (Region/Pair):** {d['segment']}
- **Band:** {d['band']}
- **Baseline Value:** {d['val1']:.3f}
- **Comparison Value:** {d['val2']:.3f}
- **Change:** {d['delta']:.3f} ({pct_change:.1f}% {change_desc})

Based on this {change_desc} in the {d['band']} band at segment {d['segment']}, what are the potential clinical interpretations or areas of interest for this kind of {change_dir} shift?"""
    else:
        d = comp_data['data']
        flagged_items = [
            {'item': r['segment'] if 'segment' in r else r['band'], 'delta': r['signed_delta']}
            for r in d['report_data'] if r.get('is_flagged', False)
        ]
        sorted_by_delta = sorted(d['report_data'], key=lambda x: abs(x['display_delta']), reverse=True)
        top5 = [
            {'item': r['segment'] if 'segment' in r else r['band'], 'delta': r['signed_delta']}
            for r in sorted_by_delta[:5]
        ]
        
        return f"""Provide a comprehensive, holistic summary for the following QEEG comparison:
- **Files:** Baseline {d['file1']} vs. Comparison {d['file2']}
- **Analysis Type:** {d['analysis_mode']}
- **Analysis Context:** {d['context']}

Here is a summary of the most significant changes:
- **Flagged Items (> 1.5 SD from mean change):** {json.dumps(flagged_items)}
- **Top 5 Largest Absolute Changes:** {json.dumps(top5)}

Please identify key patterns and summarize what these changes, as a whole, might suggest."""

# ========== NEW VISUALIZATION FUNCTIONS ==========

def create_heatmap(file1: str, file2: str, delta_type: str, max_segments: int = 500, max_bands: int = 50, enable_sampling: bool = True) -> go.Figure:
    """Create heatmap visualization for all segments × bands.
    
    Args:
        max_segments: Maximum number of segments to display (samples if larger)
        max_bands: Maximum number of bands to display (samples if larger)
        enable_sampling: If False, process all segments/bands (may be slow for large files).
    """
    data1 = st.session_state.file_data_store[file1]
    data2 = st.session_state.file_data_store[file2]
    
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

def create_time_series(files: List[str], segment: str, band: str) -> go.Figure:
    """Create time series trend for 3+ sessions."""
    if len(files) < 2:
        return None
    
    values = []
    labels = []
    
    for file in files:
        if file in st.session_state.file_data_store:
            data = st.session_state.file_data_store[file]
            val = data['data'].get(segment, {}).get(band)
            if val is not None:
                values.append(val)
                labels.append(file.replace('.csv', ''))
    
    if len(values) < 2:
        return None
    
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

def create_3d_surface(file1: str, file2: str, delta_type: str, max_segments: int = 200, max_bands: int = 30, enable_sampling: bool = True) -> go.Figure:
    """Create 3D surface plot for multi-dimensional visualization.
    
    Args:
        max_segments: Maximum number of segments to display (samples if larger)
        max_bands: Maximum number of bands to display (samples if larger)
        enable_sampling: If False, process all segments/bands (may be slow for large files).
    """
    data1 = st.session_state.file_data_store[file1]
    data2 = st.session_state.file_data_store[file2]
    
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

def export_chart_as_image(fig, format='png'):
    """Export Plotly chart as image."""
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

def generate_pdf_report(comp_data, chart_figs, interpretation_text, interpretation_sources):
    """Generate full PDF report with charts, tables, and interpretations."""
    if not REPORTLAB_AVAILABLE:
        return None, "ReportLab not available. Please install reportlab package."
    
    try:
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        story = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1f2937'),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        story.append(Paragraph("QEEG Change Tracker Report", title_style))
        story.append(Spacer(1, 0.2*inch))
        
        # Report metadata
        metadata_style = ParagraphStyle(
            'Metadata',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#6b7280')
        )
        report_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        story.append(Paragraph(f"Generated: {report_date}", metadata_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Charts
        for i, fig in enumerate(chart_figs):
            if fig:
                try:
                    img_bytes = export_chart_as_image(fig, 'png')
                    if img_bytes:
                        img = Image(BytesIO(img_bytes), width=7*inch, height=5*inch)
                        story.append(img)
                        story.append(Spacer(1, 0.3*inch))
                except Exception as e:
                    story.append(Paragraph(f"Chart {i+1} could not be included: {str(e)}", styles['Normal']))
        
        # Data table
        if comp_data.get('table_data'):
            story.append(Paragraph("Data Table", styles['Heading2']))
            story.append(Spacer(1, 0.2*inch))
            
            df = create_dataframe_for_download(
                comp_data['table_data'],
                comp_data['analysis_type'],
                comp_data['delta_type'],
                comp_data['data']['file1'],
                comp_data['data']['file2']
            )
            
            # Convert DataFrame to table
            table_data = [df.columns.tolist()] + df.values.tolist()
            table = Table(table_data)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            story.append(table)
            story.append(PageBreak())
        
        # Interpretation
        if interpretation_text:
            story.append(Paragraph("Clinical Interpretation", styles['Heading2']))
            story.append(Spacer(1, 0.2*inch))
            story.append(Paragraph(interpretation_text.replace('\n', '<br/>'), styles['Normal']))
            story.append(Spacer(1, 0.2*inch))
            
            if interpretation_sources:
                story.append(Paragraph("Sources", styles['Heading3']))
                for source in interpretation_sources:
                    title = source.get('title', source.get('uri', 'Link'))
                    story.append(Paragraph(f"• {title}", styles['Normal']))
        
        # Build PDF
        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue(), None
        
    except Exception as e:
        return None, f"Error generating PDF: {str(e)}"

# Main UI
st.markdown('<div class="main-header"><h1>🧠 QEEG Change Tracker & Interpreter</h1><p>Upload your QEEG CSV files, graph changes between sessions, and get AI-powered interpretations.</p></div>', unsafe_allow_html=True)

# Sidebar for controls
with st.sidebar:
    st.header("Control Panel")
    
    # API Key Configuration
    st.subheader("🔑 API Configuration")
    api_key_input = st.text_input(
        "Gemini API Key",
        type="password",
        value=st.session_state.api_key,
        help="Enter your Google Gemini API key for AI interpretations. Leave empty if you've set GEMINI_API_KEY environment variable.",
        key="api_key_input",
        on_change=update_api_key
    )
    
    # Sync API key if changed (fallback for on_change)
    if st.session_state.api_key_input != st.session_state.api_key:
        update_api_key()
    
    # Show status
    current_key = get_api_key()
    if current_key:
        st.success("✓ API key configured")
    else:
        st.warning("⚠ No API key set. AI interpretations will not work.")
    
    st.divider()
    
    # Step 1: File Upload
    st.subheader("Step 1: Upload QEEG Files")
    uploaded_files = st.file_uploader(
        "Upload CSV files",
        type=['csv'],
        accept_multiple_files=True,
        help="Upload one or more CSV files. Your data is processed locally."
    )
    
    if uploaded_files:
        for uploaded_file in uploaded_files:
            if uploaded_file.name not in st.session_state.file_data_store:
                content = uploaded_file.read().decode('utf-8')
                processed = process_csv_data(uploaded_file.name, content)
                if processed:
                    st.session_state.file_data_store[uploaded_file.name] = processed
                    st.success(f"✓ {uploaded_file.name}")
    
    if st.session_state.file_data_store:
        st.info(f"📁 {len(st.session_state.file_data_store)} file(s) loaded")
    
    # Step 2: File Selection
    st.subheader("Step 2: Select Files")
    file_names = list(st.session_state.file_data_store.keys())
    
    if file_names:
        baseline_file = st.selectbox(
            "Baseline File (Session 1)",
            options=[''] + file_names,
            key='baseline'
        )
        comparison_file = st.selectbox(
            "Comparison File (Session 2)",
            options=[''] + file_names,
            key='comparison'
        )
    else:
        baseline_file = None
        comparison_file = None
        st.info("Upload files first")
    
    # Step 3: Analysis Type
    st.subheader("Step 3: Select Analysis Type")
    analysis_type = st.selectbox(
        "Analysis Mode",
        options=['single_point', 'all_segments', 'all_bands', 'heatmap', 'time_series', '3d_surface'],
        format_func=lambda x: {
            'single_point': 'Single Point Comparison',
            'all_segments': 'All Segments (for one Band)',
            'all_bands': 'All Bands (for one Segment)',
            'heatmap': 'Heatmap (All Segments × Bands)',
            'time_series': 'Time Series (3+ Sessions)',
            '3d_surface': '3D Surface Plot'
        }[x],
        key='analysis_type'
    )
    
    delta_type = st.selectbox(
        "Delta Calculation Type",
        options=['signed', 'absolute'],
        format_func=lambda x: {
            'signed': 'Signed Change (Session 2 - Session 1)',
            'absolute': 'Absolute Distance |S2 - S1|'
        }[x],
        key='delta_type'
    )
    
    if delta_type == 'absolute':
        st.caption("Note: % change and color-coding will still show the signed (directional) change for clinical clarity.")
    
    # For time series, allow multiple file selection
    if analysis_type == 'time_series' and file_names and len(file_names) >= 2:
        st.subheader("Time Series: Select Sessions")
        st.caption("Select additional files for time series analysis:")
        selected_files = st.multiselect(
            "Additional Sessions (optional)",
            options=[f for f in file_names if f != baseline_file],
            default=[f for f in file_names if f != baseline_file][:3] if len(file_names) > 2 else [],
            key='time_series_files'
        )
    
    # Step 4: Data Selection
    st.subheader("Step 4: Select Data")
    
    if baseline_file and baseline_file in st.session_state.file_data_store:
        file_data = st.session_state.file_data_store[baseline_file]
        
        # Use searchable selectbox for large segment lists (>1000)
        LARGE_LIST_THRESHOLD = 1000
        
        if analysis_type in ['single_point', 'all_bands']:
            num_segments = len(file_data['segments'])
            if num_segments > LARGE_LIST_THRESHOLD:
                # Use searchable selectbox for large lists
                st.caption(f"💡 Large file detected ({num_segments:,} segments). Use search to find segments.")
                segment = st.selectbox(
                    "Segment (Row) - Type to search",
                    options=[''] + file_data['segments'],
                    key='segment',
                    help=f"Type to search through {num_segments:,} segments"
                )
            else:
                segment = st.selectbox(
                    "Segment (Row)",
                    options=[''] + file_data['segments'],
                    key='segment'
                )
        else:
            segment = None
        
        if analysis_type in ['single_point', 'all_segments']:
            num_bands = len(file_data['bands'])
            if num_bands > LARGE_LIST_THRESHOLD:
                st.caption(f"💡 Large file detected ({num_bands:,} bands). Use search to find bands.")
                band = st.selectbox(
                    "Band (Column) - Type to search",
                    options=[''] + file_data['bands'],
                    key='band',
                    help=f"Type to search through {num_bands:,} bands"
                )
            else:
                band = st.selectbox(
                    "Band (Column)",
                    options=[''] + file_data['bands'],
                    key='band'
                )
        else:
            band = None
    else:
        segment = None
        band = None
        st.info("Select files first")
    
    # Step 5: Performance Options
    st.subheader("Step 5: Performance Options")
    
    # Option to disable sampling for large files
    enable_sampling = st.checkbox(
        "Enable data sampling for large files (recommended)",
        value=True,
        help="When enabled, large files will be sampled for faster processing. Disable to process all data (may be slow for very large files).",
        key='enable_sampling'
    )
    
    if not enable_sampling:
        st.warning("⚠️ Sampling disabled. Processing all data may be slow for large files.")
    
    # Step 6: Run Comparison
    st.subheader("Step 6: Run Comparison")
    can_run = (
        baseline_file and comparison_file and baseline_file != '' and comparison_file != '' and
        ((analysis_type == 'single_point' and segment and band and segment != '' and band != '') or
         (analysis_type == 'all_segments' and band and band != '') or
         (analysis_type == 'all_bands' and segment and segment != '') or
         (analysis_type == 'heatmap') or
         (analysis_type == '3d_surface') or
         (analysis_type == 'time_series' and segment and band and segment != '' and band != '' and len(file_names) >= 2))
    )
    
    # Debug info (can be removed later)
    if st.checkbox("Show debug info", key="debug_checkbox"):
        st.write(f"baseline_file: {baseline_file}")
        st.write(f"comparison_file: {comparison_file}")
        st.write(f"analysis_type: {analysis_type}")
        st.write(f"segment: {segment}")
        st.write(f"band: {band}")
        st.write(f"can_run: {can_run}")
        st.write(f"file_data_store keys: {list(st.session_state.file_data_store.keys())}")
    
    if st.button("Graph Comparison", disabled=not can_run, type="primary"):
        # Clear previous interpretation when running new comparison
        st.session_state.interpretation_text = None
        st.session_state.interpretation_sources = []
        
        # Validate files are selected
        if not baseline_file or not comparison_file or baseline_file == '' or comparison_file == '':
            st.error("Please select both baseline and comparison files.")
            st.stop()
        
        with st.spinner("Running comparison..."):
            try:
                success = False
                # Get sampling preference from session state
                enable_sampling = st.session_state.get('enable_sampling', True)
                
                if analysis_type == 'single_point':
                    success = run_single_point_comparison(baseline_file, comparison_file, segment, band, delta_type)
                elif analysis_type == 'all_segments':
                    success = run_all_segments_comparison(baseline_file, comparison_file, band, delta_type, enable_sampling=enable_sampling)
                elif analysis_type == 'all_bands':
                    success = run_all_bands_comparison(baseline_file, comparison_file, segment, delta_type, enable_sampling=enable_sampling)
                elif analysis_type == 'heatmap':
                    # Store heatmap data with sampling preference
                    st.session_state.current_comparison_data = {
                        'type': 'heatmap',
                        'data': {'file1': baseline_file, 'file2': comparison_file},
                        'chart_data': {'type': 'heatmap'},
                        'analysis_type': 'heatmap',
                        'delta_type': delta_type,
                        'enable_sampling': enable_sampling
                    }
                    success = True
                elif analysis_type == '3d_surface':
                    # Store 3D surface data with sampling preference
                    st.session_state.current_comparison_data = {
                        'type': '3d_surface',
                        'data': {'file1': baseline_file, 'file2': comparison_file},
                        'chart_data': {'type': '3d_surface'},
                        'analysis_type': '3d_surface',
                        'delta_type': delta_type,
                        'enable_sampling': enable_sampling
                    }
                    success = True
                elif analysis_type == 'time_series':
                    # Store time series data
                    time_series_files = st.session_state.get('time_series_files', [])
                    all_files = [baseline_file] + (time_series_files if time_series_files else [comparison_file])
                    st.session_state.current_comparison_data = {
                        'type': 'time_series',
                        'data': {'files': all_files, 'segment': segment, 'band': band},
                        'chart_data': {'type': 'time_series'},
                        'analysis_type': 'time_series'
                    }
                    success = True
                
                if success:
                    st.rerun()
                else:
                    st.error("Comparison failed. Please check your selections and try again.")
            except Exception as e:
                st.error(f"Error running comparison: {str(e)}")
                st.exception(e)

# Initialize interpretation results in session state
if 'interpretation_text' not in st.session_state:
    st.session_state.interpretation_text = None
if 'interpretation_sources' not in st.session_state:
    st.session_state.interpretation_sources = []

# Main content area - Results
if st.session_state.current_comparison_data:
    st.header("Results")
    
    comp_data = st.session_state.current_comparison_data
    chart_data = comp_data.get('chart_data', {})
    
    # Display chart
    fig = None
    if chart_data:
        if chart_data['type'] == 'single':
            # Single point chart
            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=[chart_data['file1'].replace('.csv', ''), chart_data['file2'].replace('.csv', '')],
                y=[chart_data['metrics']['val1'], chart_data['metrics']['val2']],
                marker_color=['rgba(54, 162, 235, 0.6)', 'rgba(75, 192, 192, 0.6)'],
                marker_line_color=['rgba(54, 162, 235, 1)', 'rgba(75, 192, 192, 1)'],
                marker_line_width=1
            ))
            fig.update_layout(
                title=f"Comparison for: {chart_data['segment']} ({chart_data['band']})",
                yaxis_title="Value",
                showlegend=False,
                height=400
            )
            st.plotly_chart(fig, use_container_width=True)
            
            # Display metrics
            col1, col2, col3, col4 = st.columns(4)
            m = chart_data['metrics']
            with col1:
                st.metric("Baseline", f"{m['val1']:.3f}")
            with col2:
                st.metric("Comparison", f"{m['val2']:.3f}")
            with col3:
                delta_label = "Delta (Absolute)" if m['delta_type'] == 'absolute' else "Delta (Signed)"
                st.metric(delta_label, f"{m['display_delta']:.3f}", f"{m['signed_delta']:.3f}")
            with col4:
                pct_str = f"{m['percent_change']:.2f}%" if isfinite(m['percent_change']) else "N/A"
                st.metric("% Change", pct_str)
        elif chart_data['type'] == 'heatmap':
            # Heatmap visualization
            enable_sampling = comp_data.get('enable_sampling', True)
            fig = create_heatmap(comp_data['data']['file1'], comp_data['data']['file2'], comp_data['delta_type'], enable_sampling=enable_sampling)
            st.plotly_chart(fig, use_container_width=True)
        elif chart_data['type'] == '3d_surface':
            # 3D Surface plot
            enable_sampling = comp_data.get('enable_sampling', True)
            fig = create_3d_surface(comp_data['data']['file1'], comp_data['data']['file2'], comp_data['delta_type'], enable_sampling=enable_sampling)
            st.plotly_chart(fig, use_container_width=True)
        elif chart_data['type'] == 'time_series':
            # Time series trend
            fig = create_time_series(comp_data['data']['files'], comp_data['data']['segment'], comp_data['data']['band'])
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.error("Could not create time series. Ensure all selected files have data for the chosen segment and band.")
        else:
            # Multi-bar chart
            fig = go.Figure()
            border_colors = [c.replace('0.7', '1').replace('0.6', '1') for c in chart_data['colors']]
            fig.add_trace(go.Bar(
                x=chart_data['labels'],
                y=chart_data['values'],
                marker_color=chart_data['colors'],
                marker_line_color=border_colors,
                marker_line_width=1,
                text=[f"{v:.3f}" for v in chart_data['values']],
                textposition='outside'
            ))
            
            if chart_data['type'] == 'all_segments':
                title = f"Delta (Change) for All Segments - Band: {chart_data['band']}"
                xaxis_title = "Segment"
            else:
                title = f"Delta (Change) for All Bands - Segment: {chart_data['segment']}"
                xaxis_title = "Band"
            
            fig.update_layout(
                title=title,
                yaxis_title="Delta (File 2 - File 1)",
                xaxis_title=xaxis_title,
                showlegend=False,
                height=500,
                xaxis=dict(tickangle=-45)
            )
            st.plotly_chart(fig, use_container_width=True)
    
    # Export buttons for charts
    if fig:
        st.subheader("Export Chart")
        col1, col2, col3 = st.columns(3)
        with col1:
            try:
                png_img = export_chart_as_image(fig, 'png')
                if png_img:
                    st.download_button(
                        label="📥 Download as PNG",
                        data=png_img,
                        file_name=f"qeeg_chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png",
                        mime="image/png",
                        key="download_png"
                    )
            except Exception as e:
                st.caption(f"PNG export requires kaleido: {str(e)}")
        with col2:
            try:
                pdf_img = export_chart_as_image(fig, 'pdf')
                if pdf_img:
                    st.download_button(
                        label="📥 Download as PDF",
                        data=pdf_img,
                        file_name=f"qeeg_chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                        mime="application/pdf",
                        key="download_pdf"
                    )
            except Exception as e:
                st.caption(f"PDF export requires kaleido: {str(e)}")
        with col3:
            # Full PDF Report button
            if REPORTLAB_AVAILABLE:
                if st.button("📄 Generate Full PDF Report", key="generate_pdf_report"):
                    with st.spinner("Generating PDF report..."):
                        chart_figs = [fig] if fig else []
                        pdf_bytes, error = generate_pdf_report(
                            comp_data,
                            chart_figs,
                            st.session_state.interpretation_text,
                            st.session_state.interpretation_sources
                        )
                        if pdf_bytes:
                            st.download_button(
                                label="📥 Download PDF Report",
                                data=pdf_bytes,
                                file_name=f"qeeg_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                                mime="application/pdf",
                                key="download_full_pdf"
                            )
                        elif error:
                            st.error(error)
            else:
                st.caption("Full PDF report requires reportlab package")
    
    # Display table
    if comp_data.get('table_data'):
        st.subheader("Data Table")
        
        # Create download button for CSV
        df = create_dataframe_for_download(
            comp_data['table_data'],
            comp_data['analysis_type'],
            comp_data['delta_type'],
            comp_data['data']['file1'],
            comp_data['data']['file2']
        )
        csv = df.to_csv(index=False)
        st.download_button(
            label="📥 Download Data as CSV",
            data=csv,
            file_name=f"qeeg_comparison_{comp_data['data']['file1'].replace('.csv', '')}_vs_{comp_data['data']['file2'].replace('.csv', '')}.csv",
            mime="text/csv",
            key="download_csv"
        )
        
        display_report_table(
            comp_data['table_data'],
            comp_data['analysis_type'],
            comp_data['delta_type'],
            comp_data['data']['file1'],
            comp_data['data']['file2']
        )
    
    # Clinical Interpretation Section
    st.divider()
    st.header("Clinical Interpretation")
    
    if st.button("Get Potential Interpretations", type="secondary", key="get_interpretation"):
        with st.spinner("Analyzing change and searching clinical literature..."):
            text, sources = fetch_interpretation()
            st.session_state.interpretation_text = text
            st.session_state.interpretation_sources = sources
            st.rerun()
    
    if st.session_state.interpretation_text:
        st.markdown("### Interpretation")
        st.markdown(st.session_state.interpretation_text)
        
        if st.session_state.interpretation_sources:
            st.markdown("### Grounded Sources")
            for source in st.session_state.interpretation_sources:
                title = source.get('title', source.get('uri', 'Link'))
                uri = source.get('uri', '#')
                st.markdown(f"- [{title}]({uri})")
else:
    st.info("👈 Complete all steps in the sidebar to see results here.")

