import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from io import StringIO
import json
import os
from typing import Dict, List, Tuple, Optional
import google.generativeai as genai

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

def process_csv_data(filename: str, file_content: str) -> Optional[Dict]:
    """Process CSV data and extract segments, bands, and data map."""
    try:
        # Read CSV
        df = pd.read_csv(StringIO(file_content))
        
        # First row contains band names (starting from column 2)
        bands = df.columns[1:].tolist()
        
        # First column contains segment names (starting from row 2)
        segments = []
        data_map = {}
        
        for idx, row in df.iterrows():
            segment_name = str(row.iloc[0]).strip()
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
    data1 = st.session_state.file_data_store[file1]
    data2 = st.session_state.file_data_store[file2]
    
    val1 = data1['data'][segment][band]
    val2 = data2['data'][segment][band]
    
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

def run_all_segments_comparison(file1: str, file2: str, band: str, delta_type: str):
    """Run all segments comparison for a given band."""
    data1 = st.session_state.file_data_store[file1]
    data2 = st.session_state.file_data_store[file2]
    
    segments = data1['segments']
    report_data = []
    
    # First pass: collect all valid data
    for segment in segments:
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
    
    # Store for interpretation and display
    st.session_state.current_comparison_data = {
        'type': 'comprehensive',
        'data': {
            'analysis_mode': 'All Segments',
            'context': f'Band: {band}',
            'file1': file1,
            'file2': file2,
            'report_data': report_data
        },
        'chart_data': {
            'type': 'all_segments',
            'labels': [d['segment'] for d in report_data],
            'values': [d['display_delta'] for d in report_data],
            'colors': ['rgba(253, 224, 71, 0.7)' if d['is_flagged'] else ('rgba(16, 185, 129, 0.6)' if d['signed_delta'] >= 0 else 'rgba(239, 68, 68, 0.6)') for d in report_data],
            'band': band,
            'file1': file1,
            'file2': file2
        },
        'table_data': report_data,
        'analysis_type': 'all_segments',
        'delta_type': delta_type
    }
    
    return True

def run_all_bands_comparison(file1: str, file2: str, segment: str, delta_type: str):
    """Run all bands comparison for a given segment."""
    data1 = st.session_state.file_data_store[file1]
    data2 = st.session_state.file_data_store[file2]
    
    bands = data1['bands']
    report_data = []
    
    # First pass: collect all valid data
    for band in bands:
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
    
    # Store for interpretation and display
    st.session_state.current_comparison_data = {
        'type': 'comprehensive',
        'data': {
            'analysis_mode': 'All Bands',
            'context': f'Segment: {segment}',
            'file1': file1,
            'file2': file2,
            'report_data': report_data
        },
        'chart_data': {
            'type': 'all_bands',
            'labels': [d['band'] for d in report_data],
            'values': [d['display_delta'] for d in report_data],
            'colors': ['rgba(253, 224, 71, 0.7)' if d['is_flagged'] else ('rgba(16, 185, 129, 0.6)' if d['signed_delta'] >= 0 else 'rgba(239, 68, 68, 0.6)') for d in report_data],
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
        options=['single_point', 'all_segments', 'all_bands'],
        format_func=lambda x: {
            'single_point': 'Single Point Comparison',
            'all_segments': 'All Segments (for one Band)',
            'all_bands': 'All Bands (for one Segment)'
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
    
    # Step 4: Data Selection
    st.subheader("Step 4: Select Data")
    
    if baseline_file and baseline_file in st.session_state.file_data_store:
        file_data = st.session_state.file_data_store[baseline_file]
        
        if analysis_type in ['single_point', 'all_bands']:
            segment = st.selectbox(
                "Segment (Row)",
                options=[''] + file_data['segments'],
                key='segment'
            )
        else:
            segment = None
        
        if analysis_type in ['single_point', 'all_segments']:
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
    
    # Step 5: Run Comparison
    st.subheader("Step 5: Run Comparison")
    can_run = (
        baseline_file and comparison_file and
        ((analysis_type == 'single_point' and segment and band) or
         (analysis_type == 'all_segments' and band) or
         (analysis_type == 'all_bands' and segment))
    )
    
    if st.button("Graph Comparison", disabled=not can_run, type="primary"):
        # Clear previous interpretation when running new comparison
        st.session_state.interpretation_text = None
        st.session_state.interpretation_sources = []
        
        with st.spinner("Running comparison..."):
            if analysis_type == 'single_point':
                run_single_point_comparison(baseline_file, comparison_file, segment, band, delta_type)
            elif analysis_type == 'all_segments':
                run_all_segments_comparison(baseline_file, comparison_file, band, delta_type)
            elif analysis_type == 'all_bands':
                run_all_bands_comparison(baseline_file, comparison_file, segment, delta_type)
        st.rerun()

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

