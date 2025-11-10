"""PDF report generation."""

from io import BytesIO
from datetime import datetime

from config import REPORTLAB_AVAILABLE
from reports.table_formatter import create_dataframe_for_download
from visualization.export import export_chart_as_image

if REPORTLAB_AVAILABLE:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT


def generate_pdf_report(comp_data, chart_figs, interpretation_text, interpretation_sources):
    """Generate full PDF report with charts, tables, and interpretations.
    
    Args:
        comp_data: Comparison data dictionary
        chart_figs: List of Plotly figure objects
        interpretation_text: AI interpretation text
        interpretation_sources: List of source dictionaries
    
    Returns:
        Tuple of (pdf_bytes, error_message)
    """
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

