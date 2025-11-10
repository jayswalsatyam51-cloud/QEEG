"""Prompt generation for AI interpretations."""

import json

from utils.session_state import get_current_comparison_data


def get_system_prompt() -> str:
    """Get system prompt based on comparison type.
    
    Returns:
        System prompt string for the AI model
    """
    comp_data = get_current_comparison_data()
    if not comp_data:
        return ""
    
    if comp_data['type'] == 'single':
        return """You are an expert QEEG/Neuroscience research assistant. Your role is to analyze a specific change in QEEG data (likely z-scores) and provide potential clinical interpretations based on grounded, public web knowledge.

RULES:
1. **DO NOT DIAGNOSE.** Never state that a change *causes* or *is* a condition.
2. Use cautious language: "is often associated with," "may be correlated with," "could suggest," "is an area of interest for..."
3. Keep the interpretation concise (2-3 paragraphs).
4. Focus on the *specific change* provided (e.g., a decrease in Theta at Fp1-Fp2).
5. Always cite the web sources provided by the grounding tool."""
    elif comp_data['type'] in ['heatmap', '3d_surface']:
        return """You are an expert QEEG/Neuroscience research assistant. A user has created a comprehensive visualization (heatmap or 3D surface) comparing two QEEG sessions across all segments and bands. Your role is to provide general guidance on interpreting such comprehensive visualizations, using grounded, public web knowledge.

RULES:
1. **DO NOT DIAGNOSE.**
2. Provide educational guidance on how to interpret comprehensive QEEG visualizations.
3. Explain what patterns clinicians typically look for in multi-dimensional QEEG comparisons.
4. Discuss general considerations for analyzing changes across multiple segments and bands.
5. Use cautious, educational language: "Clinicians often look for...", "Common patterns include...", "Areas of interest typically include..."
6. Always cite the web sources provided by the grounding tool."""
    elif comp_data['type'] == 'time_series':
        return """You are an expert QEEG/Neuroscience research assistant. A user has created a time series visualization tracking QEEG changes across multiple sessions. Your role is to provide guidance on interpreting longitudinal QEEG trends, using grounded, public web knowledge.

RULES:
1. **DO NOT DIAGNOSE.**
2. Provide guidance on interpreting trends in QEEG data across multiple sessions.
3. Explain what patterns indicate improvement, stability, or areas of concern.
4. Discuss clinical considerations for longitudinal QEEG analysis.
5. Use cautious, educational language: "Trends may indicate...", "Clinicians typically observe...", "Longitudinal patterns often show..."
6. Always cite the web sources provided by the grounding tool."""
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
    """Build user query based on comparison type.
    
    Returns:
        User query string for the AI model
    """
    comp_data = get_current_comparison_data()
    if not comp_data:
        return ""
    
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
    elif comp_data['type'] in ['heatmap', '3d_surface']:
        # Handle heatmap and 3D surface visualizations
        d = comp_data['data']
        viz_type = "heatmap" if comp_data['type'] == 'heatmap' else "3D surface plot"
        delta_type = comp_data.get('delta_type', 'signed')
        delta_desc = "absolute distance" if delta_type == 'absolute' else "signed change"
        
        return f"""A user has created a comprehensive {viz_type} visualization comparing two QEEG sessions across all segments and bands. The visualization shows the {delta_desc} between baseline ({d['file1']}) and comparison ({d['file2']}) sessions.

This visualization provides a complete overview of changes across the entire QEEG dataset. Please provide general guidance on:
1. What patterns clinicians typically look for in comprehensive QEEG comparisons
2. Common areas of interest when analyzing changes across multiple segments and bands
3. How to interpret widespread vs. localized changes in QEEG data
4. General considerations for multi-dimensional QEEG analysis

Please provide a helpful overview that would guide interpretation of this comprehensive visualization."""
    elif comp_data['type'] == 'time_series':
        # Handle time series visualizations
        d = comp_data['data']
        files = d.get('files', [])
        segment = d.get('segment', 'N/A')
        band = d.get('band', 'N/A')
        
        return f"""A user has created a time series visualization tracking QEEG changes across multiple sessions:
- **Segment:** {segment}
- **Band:** {band}
- **Sessions:** {', '.join([f.replace('.csv', '') for f in files])}

Please provide guidance on:
1. How to interpret trends in QEEG data across multiple sessions
2. What patterns indicate improvement, stability, or concern
3. Clinical considerations for longitudinal QEEG analysis
4. How to identify meaningful changes vs. normal variation"""
    else:
        # Handle comprehensive comparisons (all_segments, all_bands)
        d = comp_data['data']
        
        # Check if report_data exists
        if 'report_data' not in d or not d.get('report_data'):
            return f"""A user has run a comprehensive QEEG comparison:
- **Files:** Baseline {d.get('file1', 'N/A')} vs. Comparison {d.get('file2', 'N/A')}
- **Analysis Type:** {d.get('analysis_mode', 'Comprehensive Analysis')}
- **Analysis Context:** {d.get('context', 'N/A')}

Please provide general guidance on interpreting comprehensive QEEG comparisons and what patterns clinicians typically look for."""
        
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

