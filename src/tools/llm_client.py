import google.generativeai as genai
from src.utils.logger import logger
from src.settings import settings
from src.tools import prompts # Naya import
from typing import Optional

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

def generate_full_file_documentation(file_path: str, file_structure: dict, code_content: str) -> str:
    """Formats the full file prompt and gets the LLM response."""
    prompt_text = prompts.FULL_FILE_DOCUMENTATION_PROMPT.format(
        file_path=file_path,
        file_structure=file_structure,
        code_content=code_content
    )
    return get_llm_response(prompt_text)

def generate_snippet_documentation(file_path: str, code_snippet: str, existing_docstring: Optional[str] = None) -> str:
    """Formats the snippet prompt and gets the LLM response."""
    prompt_text = prompts.SNIPPET_DOCUMENTATION_PROMPT.format(
        file_path=file_path,
        code_snippet=code_snippet,
        existing_docstring=existing_docstring or "Not available"
    )
    return get_llm_response(prompt_text)

def generate_full_file_documentation_prompt(file_path: str, file_structure: dict) -> str:
    """Returns the full-file documentation prompt text (used by callers that send the prompt separately)."""
    code_content = file_structure.get("full_code", "")
    return prompts.FULL_FILE_DOCUMENTATION_PROMPT.format(
        file_path=file_path,
        file_structure=file_structure,
        code_content=code_content
    )

def generate_documentation_prompt(file_path: str, code_snippet: str, existing_docstring: str | None = None) -> str:
    """Returns the snippet documentation prompt text (used by callers that send the prompt separately)."""
    return prompts.SNIPPET_DOCUMENTATION_PROMPT.format(
        file_path=file_path,
        code_snippet=code_snippet,
        existing_docstring=existing_docstring or "Not available"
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
