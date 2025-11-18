"""AI API client for Gemini integration."""

import os
import streamlit as st
import google.generativeai as genai

from utils.session_state import get_current_comparison_data
from ai.prompts import get_system_prompt, build_user_query


def get_api_key():
    """Get API key from Streamlit secrets, environment variable, or session state (in that order)."""
    # First, try Streamlit secrets
    try:
        if hasattr(st, 'secrets') and 'GEMINI_API_KEY' in st.secrets:
            return st.secrets['GEMINI_API_KEY']
    except Exception:
        pass
    
    # Fall back to environment variable
    env_key = os.getenv('GEMINI_API_KEY', '')
    if env_key:
        return env_key
    
    # Last resort: session state (for backward compatibility)
    try:
        from utils.session_state import get_api_key as get_session_api_key
        session_key = get_session_api_key()
        if session_key:
            return session_key
    except Exception:
        pass
    
    return ''


def initialize_genai():
    """Initialize genai with API key from secrets or environment."""
    api_key = get_api_key()
    if api_key:
        genai.configure(api_key=api_key)
        return True
    return False


def get_available_models(api_key: str):
    """Get list of available Gemini models.
    
    Args:
        api_key: Gemini API key
    
    Returns:
        List of available model names
    """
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
    """Fetch interpretation from Gemini API.
    
    Returns:
        Tuple of (interpretation_text, sources_list)
    """
    comp_data = get_current_comparison_data()
    if not comp_data:
        return None, []
    
    # Get API key from secrets, environment, or session state
    api_key = get_api_key()
    if not api_key:
        return "API key not configured. Please add GEMINI_API_KEY to Streamlit secrets (.streamlit/secrets.toml) or set GEMINI_API_KEY environment variable.", []
    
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

