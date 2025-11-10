"""Sidebar UI components."""

import streamlit as st

from config import LARGE_LIST_THRESHOLD
from utils.session_state import (
    get_file_data_store,
    set_file_data_store,
    get_api_key as get_session_api_key,
    set_interpretation_text,
    set_interpretation_sources,
    set_current_comparison_data
)
from ai.api_client import get_api_key, update_api_key
from data.processor import process_csv_data
from data.comparison import (
    run_single_point_comparison,
    run_all_segments_comparison,
    run_all_bands_comparison
)


def render_sidebar():
    """Render the sidebar with all controls."""
    with st.sidebar:
        st.header("Control Panel")
        
        # API Key Configuration
        render_api_config()
        
        st.divider()
        
        # Step 1: File Upload
        render_file_upload()
        
        # Step 2: File Selection
        baseline_file, comparison_file = render_file_selection()
        
        # Step 3: Analysis Type
        analysis_type, delta_type = render_analysis_type()
        
        # For time series, allow multiple file selection
        time_series_files = None
        if analysis_type == 'time_series':
            time_series_files = render_time_series_selection(baseline_file)
        
        # Step 4: Data Selection
        segment, band = render_data_selection(baseline_file, analysis_type)
        
        # Step 5: Performance Options
        enable_sampling = render_performance_options()
        
        # Step 6: Run Comparison
        render_run_comparison(
            baseline_file, comparison_file, analysis_type, delta_type,
            segment, band, enable_sampling, time_series_files
        )


def render_api_config():
    """Render API key configuration section."""
    st.subheader("🔑 API Configuration")
    
    def on_api_key_change():
        """Callback for API key input change."""
        new_key = st.session_state.api_key_input
        update_api_key(new_key)
    
    api_key_input = st.text_input(
        "Gemini API Key",
        type="password",
        value=get_session_api_key(),
        help="Enter your Google Gemini API key for AI interpretations. Leave empty if you've set GEMINI_API_KEY environment variable.",
        key="api_key_input",
        on_change=on_api_key_change
    )
    
    # Sync API key if changed (fallback for on_change)
    if st.session_state.api_key_input != get_session_api_key():
        update_api_key(st.session_state.api_key_input)
    
    # Show status
    current_key = get_api_key()
    if current_key:
        st.success("✓ API key configured")
    else:
        st.warning("⚠ No API key set. AI interpretations will not work.")


def render_file_upload():
    """Render file upload section."""
    st.subheader("Step 1: Upload QEEG Files")
    uploaded_files = st.file_uploader(
        "Upload CSV files",
        type=['csv'],
        accept_multiple_files=True,
        help="Upload one or more CSV files. Your data is processed locally."
    )
    
    if uploaded_files:
        file_data_store = get_file_data_store()
        for uploaded_file in uploaded_files:
            if uploaded_file.name not in file_data_store:
                content = uploaded_file.read().decode('utf-8')
                processed = process_csv_data(uploaded_file.name, content)
                if processed:
                    file_data_store[uploaded_file.name] = processed
                    set_file_data_store(file_data_store)
                    st.success(f"✓ {uploaded_file.name}")
    
    file_data_store = get_file_data_store()
    if file_data_store:
        st.info(f"📁 {len(file_data_store)} file(s) loaded")


def render_file_selection():
    """Render file selection section.
    
    Returns:
        Tuple of (baseline_file, comparison_file)
    """
    st.subheader("Step 2: Select Files")
    file_data_store = get_file_data_store()
    file_names = list(file_data_store.keys())
    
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
        return baseline_file, comparison_file
    else:
        st.info("Upload files first")
        return None, None


def render_analysis_type():
    """Render analysis type selection.
    
    Returns:
        Tuple of (analysis_type, delta_type)
    """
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
    
    return analysis_type, delta_type


def render_time_series_selection(baseline_file):
    """Render time series file selection.
    
    Args:
        baseline_file: Selected baseline file
    
    Returns:
        List of selected time series files
    """
    file_data_store = get_file_data_store()
    file_names = list(file_data_store.keys())
    
    if file_names and len(file_names) >= 2:
        st.subheader("Time Series: Select Sessions")
        st.caption("Select additional files for time series analysis:")
        selected_files = st.multiselect(
            "Additional Sessions (optional)",
            options=[f for f in file_names if f != baseline_file],
            default=[f for f in file_names if f != baseline_file][:3] if len(file_names) > 2 else [],
            key='time_series_files'
        )
        return selected_files
    return None


def render_data_selection(baseline_file, analysis_type):
    """Render data selection section.
    
    Args:
        baseline_file: Selected baseline file
        analysis_type: Selected analysis type
    
    Returns:
        Tuple of (segment, band)
    """
    st.subheader("Step 4: Select Data")
    
    file_data_store = get_file_data_store()
    if baseline_file and baseline_file in file_data_store:
        file_data = file_data_store[baseline_file]
        
        if analysis_type in ['single_point', 'all_bands']:
            num_segments = len(file_data['segments'])
            if num_segments > LARGE_LIST_THRESHOLD:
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
        
        return segment, band
    else:
        st.info("Select files first")
        return None, None


def render_performance_options():
    """Render performance options section.
    
    Returns:
        Boolean indicating if sampling is enabled
    """
    st.subheader("Step 5: Performance Options")
    
    enable_sampling = st.checkbox(
        "Enable data sampling for large files (recommended)",
        value=True,
        help="When enabled, large files will be sampled for faster processing. Disable to process all data (may be slow for very large files).",
        key='enable_sampling'
    )
    
    if not enable_sampling:
        st.warning("⚠️ Sampling disabled. Processing all data may be slow for large files.")
    
    return enable_sampling


def render_run_comparison(baseline_file, comparison_file, analysis_type, delta_type,
                          segment, band, enable_sampling, time_series_files):
    """Render run comparison section.
    
    Args:
        baseline_file: Selected baseline file
        comparison_file: Selected comparison file
        analysis_type: Selected analysis type
        delta_type: Selected delta type
        segment: Selected segment
        band: Selected band
        enable_sampling: Whether sampling is enabled
        time_series_files: List of time series files (if applicable)
    """
    st.subheader("Step 6: Run Comparison")
    
    file_data_store = get_file_data_store()
    file_names = list(file_data_store.keys())
    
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
        st.write(f"file_data_store keys: {list(file_data_store.keys())}")
    
    if st.button("Graph Comparison", disabled=not can_run, type="primary"):
        # Clear previous interpretation when running new comparison
        set_interpretation_text(None)
        set_interpretation_sources([])
        
        # Validate files are selected
        if not baseline_file or not comparison_file or baseline_file == '' or comparison_file == '':
            st.error("Please select both baseline and comparison files.")
            st.stop()
        
        with st.spinner("Running comparison..."):
            try:
                success = False
                
                if analysis_type == 'single_point':
                    success = run_single_point_comparison(baseline_file, comparison_file, segment, band, delta_type)
                elif analysis_type == 'all_segments':
                    success = run_all_segments_comparison(baseline_file, comparison_file, band, delta_type, enable_sampling=enable_sampling)
                elif analysis_type == 'all_bands':
                    success = run_all_bands_comparison(baseline_file, comparison_file, segment, delta_type, enable_sampling=enable_sampling)
                elif analysis_type == 'heatmap':
                    # Store heatmap data with sampling preference
                    set_current_comparison_data({
                        'type': 'heatmap',
                        'data': {'file1': baseline_file, 'file2': comparison_file},
                        'chart_data': {'type': 'heatmap'},
                        'analysis_type': 'heatmap',
                        'delta_type': delta_type,
                        'enable_sampling': enable_sampling
                    })
                    success = True
                elif analysis_type == '3d_surface':
                    # Store 3D surface data with sampling preference
                    set_current_comparison_data({
                        'type': '3d_surface',
                        'data': {'file1': baseline_file, 'file2': comparison_file},
                        'chart_data': {'type': '3d_surface'},
                        'analysis_type': '3d_surface',
                        'delta_type': delta_type,
                        'enable_sampling': enable_sampling
                    })
                    success = True
                elif analysis_type == 'time_series':
                    # Store time series data
                    all_files = [baseline_file] + (time_series_files if time_series_files else [comparison_file])
                    set_current_comparison_data({
                        'type': 'time_series',
                        'data': {'files': all_files, 'segment': segment, 'band': band},
                        'chart_data': {'type': 'time_series'},
                        'analysis_type': 'time_series'
                    })
                    success = True
                
                if success:
                    st.rerun()
                else:
                    st.error("Comparison failed. Please check your selections and try again.")
            except Exception as e:
                st.error(f"Error running comparison: {str(e)}")
                st.exception(e)

