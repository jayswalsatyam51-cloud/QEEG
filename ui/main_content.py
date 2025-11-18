"""Main content area UI."""

import streamlit as st
import plotly.graph_objects as go
from datetime import datetime

from config import REPORTLAB_AVAILABLE
from utils.session_state import (
    get_current_comparison_data,
    get_interpretation_text,
    get_interpretation_sources,
    set_interpretation_text,
    set_interpretation_sources
)
from utils.helpers import isfinite
from visualization.charts import create_heatmap, create_time_series, create_3d_surface
from visualization.export import (
    export_chart_as_image,
    export_chart_as_html,
    get_export_availability
)
from reports.table_formatter import create_dataframe_for_download, display_report_table
from reports.pdf_generator import generate_pdf_report
from ai.api_client import fetch_interpretation


def render_main_content():
    """Render the main content area with results."""
    comp_data = get_current_comparison_data()
    
    if comp_data:
        st.header("Results")
        
        chart_data = comp_data.get('chart_data', {})
        
        # Display chart
        fig = render_chart(chart_data, comp_data)
        
        # Export buttons for charts
        if fig:
            render_chart_export(fig, comp_data)
        
        # Display table
        if comp_data.get('table_data'):
            render_data_table(comp_data)
        
        # Clinical Interpretation Section
        render_interpretation()
    else:
        st.info("👈 Complete all steps in the sidebar to see results here.")


def render_chart(chart_data, comp_data):
    """Render chart based on chart data type.
    
    Args:
        chart_data: Chart data dictionary
        comp_data: Comparison data dictionary
    
    Returns:
        Plotly figure or None
    """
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
            st.plotly_chart(fig, width='stretch')
            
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
            st.plotly_chart(fig, width='stretch')
        elif chart_data['type'] == '3d_surface':
            # 3D Surface plot
            enable_sampling = comp_data.get('enable_sampling', True)
            fig = create_3d_surface(comp_data['data']['file1'], comp_data['data']['file2'], comp_data['delta_type'], enable_sampling=enable_sampling)
            if fig:
                st.plotly_chart(fig, width='stretch')
            # Error message is already shown by create_3d_surface if fig is None
        elif chart_data['type'] == 'time_series':
            # Time series trend
            fig = create_time_series(comp_data['data']['files'], comp_data['data']['segment'], comp_data['data']['band'])
            if fig:
                st.plotly_chart(fig, width='stretch')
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
            st.plotly_chart(fig, width='stretch')
    
    return fig


def render_chart_export(fig, comp_data):
    """Render chart export buttons.
    
    Args:
        fig: Plotly figure
        comp_data: Comparison data dictionary
    """
    st.subheader("Export Chart")
    
    # Check export availability
    export_available = get_export_availability()
    
    # Use 4 columns if HTML export is available, otherwise 3
    num_cols = 4 if export_available['html'] else 3
    cols = st.columns(num_cols)
    
    col_idx = 0
    
    # PNG Export
    with cols[col_idx]:
        if export_available['png']:
            png_img = export_chart_as_image(fig, 'png')
            if png_img:
                st.download_button(
                    label="📥 Download as PNG",
                    data=png_img,
                    file_name=f"qeeg_chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png",
                    mime="image/png",
                    key="download_png"
                )
            else:
                st.caption("PNG export unavailable")
        else:
            st.caption("PNG export requires Chrome/Kaleido (not available in Streamlit Cloud)")
    col_idx += 1
    
    # PDF Export
    with cols[col_idx]:
        if export_available['pdf']:
            pdf_img = export_chart_as_image(fig, 'pdf')
            if pdf_img:
                st.download_button(
                    label="📥 Download as PDF",
                    data=pdf_img,
                    file_name=f"qeeg_chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                    mime="application/pdf",
                    key="download_pdf"
                )
            else:
                st.caption("PDF export unavailable")
        else:
            st.caption("PDF export requires Chrome/Kaleido (not available in Streamlit Cloud)")
    col_idx += 1
    
    # HTML Export (always available, works in Streamlit Cloud)
    if export_available['html']:
        with cols[col_idx]:
            html_bytes = export_chart_as_html(fig)
            if html_bytes:
                st.download_button(
                    label="📥 Download as HTML",
                    data=html_bytes,
                    file_name=f"qeeg_chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
                    mime="text/html",
                    key="download_html",
                    help="Interactive HTML chart (works in Streamlit Cloud)"
                )
            else:
                st.caption("HTML export unavailable")
        col_idx += 1
    
    # Full PDF Report button
    with cols[col_idx]:
        if REPORTLAB_AVAILABLE:
            if st.button("📄 Generate Full PDF Report", key="generate_pdf_report"):
                with st.spinner("Generating PDF report..."):
                    chart_figs = [fig] if fig else []
                    pdf_bytes, error = generate_pdf_report(
                        comp_data,
                        chart_figs,
                        get_interpretation_text(),
                        get_interpretation_sources()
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


def render_data_table(comp_data):
    """Render data table section.
    
    Args:
        comp_data: Comparison data dictionary
    """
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


def render_interpretation():
    """Render clinical interpretation section."""
    st.divider()
    st.header("Clinical Interpretation")
    
    if st.button("Get Potential Interpretations", type="secondary", key="get_interpretation"):
        with st.spinner("Analyzing change and searching clinical literature..."):
            text, sources = fetch_interpretation()
            set_interpretation_text(text)
            set_interpretation_sources(sources)
            st.rerun()
    
    interpretation_text = get_interpretation_text()
    if interpretation_text:
        st.markdown("### Interpretation")
        st.markdown(interpretation_text)
        
        interpretation_sources = get_interpretation_sources()
        if interpretation_sources:
            st.markdown("### Grounded Sources")
            for source in interpretation_sources:
                title = source.get('title', source.get('uri', 'Link'))
                uri = source.get('uri', '#')
                st.markdown(f"- [{title}]({uri})")

