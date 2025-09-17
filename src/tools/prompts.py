# flake8: noqa
# Is file mein saare LLM prompts centralize honge, bilkul repoagent ki tarah.

# Prompt for generating a full documentation page for a file
FULL_FILE_DOCUMENTATION_PROMPT =  """
You are an expert senior technical writer tasked with creating a complete Markdown documentation file for the provided code.

Your documentation must be structured, clear, and comprehensive. Follow these instructions precisely:
1.  Start with a high-level "## Overview" of the file's purpose and functionality.
2.  If there are classes, create a "## Classes" section. For each class, provide a detailed description.
3.  Under each class, create subsections for its methods using "### `methodName()`". Describe the method's purpose, parameters, and what it returns.
4.  If there are standalone functions, create a "## Functions" section. For each function, create a subsection "### `functionName()`" and provide a detailed description, including its parameters and return value.
5.  Include code usage examples where appropriate.
6.  The output MUST be ONLY the complete Markdown content. Do not include any introductory phrases like "Here is the documentation for the file".

Here is the structured analysis of the file `{file_path}`:
---
{file_structure}
---

And here is the full code content of the file:
---
{code_content}

---

Generate the complete Markdown documentation now.
"""

# Prompt for generating a small documentation snippet for a single function/class
SNIPPET_DOCUMENTATION_PROMPT = """
You are an expert technical writer specializing in generating high-quality Markdown documentation from a single code snippet.

Analyze the following code from the file `{file_path}`.
Your task is to generate or refine its documentation.

-   If the code has an existing docstring, refine and expand it into clear Markdown.
-   If the code does not have a docstring, generate comprehensive Markdown documentation from scratch.

Explain the code's purpose, its parameters (if any), and its return values (if any).
Ensure the output is ONLY the Markdown documentation for this specific snippet, without any introductory phrases like "Here is the documentation".

Existing Docstring:
---
{existing_docstring}
---

Code Snippet:
{code_snippet}

"""
