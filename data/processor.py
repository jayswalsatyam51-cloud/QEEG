"""CSV data processing for QEEG files."""

import streamlit as st
import pandas as pd
from io import StringIO
from typing import Dict, Optional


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

