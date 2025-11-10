# Sample QEEG CSV Files

This directory contains sample CSV files for testing the QEEG Change Tracker & Interpreter application.

## Files Included

1. **sample_baseline.csv** - Baseline session data (Session 1)
2. **sample_comparison.csv** - Comparison session data (Session 2) 
3. **sample_session3.csv** - Additional session data (Session 3)

## File Format

The CSV files follow this structure:
- **Row 1**: Band names (Delta, Theta, Alpha, Beta, Gamma)
- **Column 1**: Segment names (electrode pairs like Fp1-Fp2, F3-F4, etc.)
- **Data cells**: Numeric values (z-scores or other QEEG metrics)

## Usage

1. Upload these files using the "Upload QEEG Files" feature in the app
2. Select `sample_baseline.csv` as your baseline file
3. Select `sample_comparison.csv` or `sample_session3.csv` as your comparison file
4. Run comparisons to see how the app works

## Data Notes

- These are **dummy/test data** - not real QEEG measurements
- Values are designed to show meaningful differences between sessions
- You can modify these files to test different scenarios
- The data shows typical QEEG electrode pair naming conventions

## Example Workflow

1. Upload `sample_baseline.csv` and `sample_comparison.csv`
2. Select "Single Point Comparison"
3. Choose a segment (e.g., "Fp1-Fp2") and band (e.g., "Delta")
4. Click "Graph Comparison" to see the difference
5. Try "All Segments" or "All Bands" modes for comprehensive analysis

