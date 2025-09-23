import google.generativeai as genai
from src.utils.logger import logger
from src.settings import settings
from src.tools import prompts
import json # <--- YEH NAYA IMPORT HAI
from typing import Optional, Dict as TypeDict # TypeDict ko rename kiya taaki conflict na ho

# Configure the Gemini client using settings
genai.configure(api_key=settings.GEMINI_API_KEY)

generation_config=genai.types.GenerationConfigDict(
    temperature=settings.LLM_TEMPERATURE,
    max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
)

model = genai.GenerativeModel(
    model_name=settings.LLM_MODEL_NAME,
    generation_config=generation_config
)

def generate_full_file_documentation(file_path: str, file_structure: TypeDict, code_content: str) -> str:
    """Formats the full file prompt and gets the LLM response."""
    prompt_text = prompts.FULL_FILE_DOCUMENTATION_PROMPT.format(
        file_path=file_path,
        file_structure=json.dumps(file_structure, indent=2), # Ensure file_structure is JSON string
        code_content=code_content
    )
    return get_llm_response(prompt_text)

def generate_snippet_documentation(file_path: str, code_snippet: str, existing_docstring: Optional[str] = None) -> str:
    """Formats the snippet prompt and gets the LLM response."""
    # Note: This function is likely deprecated or not used after the changes in snippet_generator.py
    # But keeping it for completeness if other parts of the code still call it.
    prompt_text = prompts.SNIPPET_DOCUMENTATION_PROMPT.format(
        file_path=file_path,
        code_snippet=code_snippet,
        existing_docstring=existing_docstring or "Not available",
        full_file_code="Not available for this call context", # Default value
        file_structure="{}" # Default empty JSON
    )
    return get_llm_response(prompt_text)

def generate_full_file_documentation_prompt(file_path: str, file_structure: TypeDict) -> str:
    """Returns the full-file documentation prompt text (used by callers that send the prompt separately)."""
    code_content = file_structure.get("full_code", "") # Assuming full_code might be in file_structure for convenience
    return prompts.FULL_FILE_DOCUMENTATION_PROMPT.format(
        file_path=file_path,
        file_structure=json.dumps(file_structure, indent=2), # JSON format mein pass karein
        code_content=code_content
    )

def generate_documentation_prompt(file_path: str, code_snippet: str, existing_docstring: Optional[str] = None, full_file_code: str = "", file_structure: Optional[TypeDict] = None) -> str:
    """Returns the snippet documentation prompt text (used by callers that send the prompt separately)."""
    if file_structure is None:
        file_structure = {}
        
    return prompts.SNIPPET_DOCUMENTATION_PROMPT.format(
        file_path=file_path,
        code_snippet=code_snippet,
        existing_docstring=existing_docstring or "Not available",
        full_file_code=full_file_code,
        file_structure=json.dumps(file_structure, indent=2) # JSON format mein pass karein
    )

def get_llm_response(prompt: str) -> str:
    """Sends a prompt to the Gemini model and returns the response."""
    try:
        logger.info("Sending prompt to Gemini model...")
        response = model.generate_content(prompt)
        logger.info("Successfully received response from Gemini.")
        return response.text
    except Exception as e:
        logger.error(f"Error communicating with Gemini API: {e}", exc_info=True)
        return f"Error: Could not generate documentation. Details: {e}"
