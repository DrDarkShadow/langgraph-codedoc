# chat_engine.py
from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    pass
from agents.ai_analyzer import AIAnalyzer
from log import logger
from doc_meta_info import DocItem, DocItemType
from prompt import chat_template
from settings import SettingsManager
from langchain_core.messages import HumanMessage


class ChatEngine:
    """
    ChatEngine uses an AIAnalyzer to get a file summary and then
    generates documentation for specific functions or classes in that file.
    """

    def __init__(self, project_manager):
        # Initialize the AIAnalyzer. This gives us access to both the
        # tree-sitter parser and the Vertex AI client.
        self.analyzer = AIAnalyzer()
        self.llm = self.analyzer.llm  # Use the LLM client from the analyzer
        self.project_manager = project_manager

    def generate_doc(self, doc_item: DocItem):
        """
        Generates documentation with strong validation.
        """
        # Traverse up to find the file path
        file_item = doc_item
        while file_item and file_item.item_type != DocItemType._file:
            file_item = file_item.father

        if not file_item:
            logger.error(f"Could not find file for doc_item: {doc_item.get_full_name()}")
            return "Error: Could not determine the file path."

        file_path = file_item.get_full_name()
        
        # Validate we have code content
        if 'code_content' not in doc_item.content or not doc_item.content['code_content']:
            logger.error(f"No code content for {doc_item.get_full_name()}")
            return "Error: No code content available."
        
        code_content = doc_item.content['code_content']
        logger.info(f"Generating docs for: {doc_item.obj_name}")
        logger.debug(f"Code to document:\n{code_content}")
        
        # Get file-level analysis
        code_analysis_summary = self.analyzer.get_code_analysis_from_llm(file_path)
        project_structure = self.project_manager.get_project_structure()

        # Build the prompt
        messages = self.build_prompt(doc_item, str(code_analysis_summary), project_structure)
        
        # DEBUG: Log the full prompt to see what's being sent
        logger.debug("=" * 80)
        logger.debug(f"PROMPT FOR {doc_item.obj_name}:")
        for i, msg in enumerate(messages):
            content = msg.content[:1000] if len(msg.content) > 1000 else msg.content
            logger.debug(f"Message {i} ({msg.__class__.__name__}):\n{content}\n")
        logger.debug("=" * 80)

        # Attempt 1
        try:
            response = self.llm.invoke(messages)
            generated_doc = response.content
            if isinstance(generated_doc, list):
                generated_doc = " ".join(str(item) for item in generated_doc)
            
            # CRITICAL VALIDATION
            function_name_lower = doc_item.obj_name.lower()
            generated_lower = generated_doc.lower()
            
            # Check if the function name appears in the generated doc
            if function_name_lower not in generated_lower:
                logger.error(f"⚠️ HALLUCINATION DETECTED: Generated doc doesn't mention '{doc_item.obj_name}'")
                logger.error(f"Generated doc preview: {generated_doc[:200]}...")
                
                # ATTEMPT 2: Very explicit retry
                retry_prompt = (
                    f"ERROR: You documented the WRONG function!\n\n"
                    f"You were asked to document: {doc_item.obj_name}\n"
                    f"But your response does not mention: {doc_item.obj_name}\n\n"
                    f"Here is the code again:\n\n"
                    f"```python\n{code_content}\n```\n\n"
                    f"Document ONLY this code. The function name is: {doc_item.obj_name}\n"
                    f"Start your response with: **{doc_item.obj_name}**: The function of {doc_item.obj_name} is..."
                )
                
                messages.append(HumanMessage(content=retry_prompt))
                response = self.llm.invoke(messages)
                generated_doc = response.content
                if isinstance(generated_doc, list):
                    generated_doc = " ".join(str(item) for item in generated_doc)
                
                # Check again
                if function_name_lower not in generated_doc.lower():
                    logger.error(f"❌ RETRY FAILED: Still hallucinating for '{doc_item.obj_name}'")
                    logger.error(f"Retry result: {generated_doc[:200]}...")
                    
                    # ATTEMPT 3: Force start with the function name
                    force_prompt = (
                        f"You must start your response with exactly this text:\n\n"
                        f"**{doc_item.obj_name}**: The function of {doc_item.obj_name} is\n\n"
                        f"Then complete the documentation based on this code:\n\n"
                        f"```python\n{code_content}\n```"
                    )
                    
                    messages.append(HumanMessage(content=force_prompt))
                    response = self.llm.invoke(messages)
                    generated_doc = response.content
                    if isinstance(generated_doc, list):
                        generated_doc = " ".join(str(item) for item in generated_doc)
            
            return generated_doc
            
        except Exception as e:
            logger.error(f"Error in LLM call: {e}", exc_info=True)
            raise

    def build_prompt(self, doc_item: DocItem, code_analysis_summary: str, project_structure: str):
        """Builds and returns the system and user prompts based on the DocItem."""
        setting = SettingsManager.get_setting()

        code_info = doc_item.content
        referenced = len(doc_item.who_reference_me) > 0

        code_type = code_info["type"]
        code_name = code_info["name"]
        code_content = code_info["code_content"]
        have_return = code_info["have_return"]
        file_path = doc_item.get_full_name()

         # ADD DEBUG LOGGING HERE
        logger.debug(f"Building prompt for: {code_name}")
        logger.debug(f"Code content length: {len(code_content) if code_content else 0}")
        logger.debug(f"First 200 chars of code: {code_content[:200] if code_content else 'NO CODE'}")
        logger.debug(f"Code type: {code_type}")
        logger.debug(f"Have return: {have_return}")


        def get_referenced_prompt(doc_item: DocItem) -> str:
            if len(doc_item.reference_who) == 0:
                return ""
            prompt = [
                """As you can see, the code calls the following objects, their code and docs are as following:"""
            ]
            for reference_item in doc_item.reference_who:
                instance_prompt = (
                    f"""obj: {reference_item.get_full_name()}\nDocument: \n{reference_item.md_content[-1] if len(reference_item.md_content) > 0 else 'None'}\nRaw code:```\n{reference_item.content['code_content'] if 'code_content' in reference_item.content.keys() else ''}\n```"""
                    + "=" * 10
                )
                prompt.append(instance_prompt)
            return "\n".join(prompt)

        def get_referencer_prompt(doc_item: DocItem) -> str:
            if len(doc_item.who_reference_me) == 0:
                return ""
            prompt = [
                """Also, the code has been called by the following objects, their code and docs are as following:"""
            ]
            for referencer_item in doc_item.who_reference_me:
                instance_prompt = (
                    f"""obj: {referencer_item.get_full_name()}\nDocument: \n{referencer_item.md_content[-1] if len(referencer_item.md_content) > 0 else 'None'}\nRaw code:```\n{referencer_item.content['code_content'] if 'code_content' in referencer_item.content.keys() else 'None'}\n```"""
                    + "=" * 10
                )
                prompt.append(instance_prompt)
            return "\n".join(prompt)

        def get_relationship_description(referencer_content, reference_letter):
            if referencer_content and reference_letter:
                return "And please include the reference relationship with its callers and callees in the project from a functional perspective"
            elif referencer_content:
                return "And please include the relationship with its callers in the project from a functional perspective."
            elif reference_letter:
                return "And please include the relationship with its callees in the project from a functional perspective."
            else:
                return ""

        code_type_tell = "Class" if code_type == "ClassDef" else "Function"
        parameters_or_attribute = (
            "attributes" if code_type == "ClassDef" else "parameters"
        )
        have_return_tell = (
            "**Output Example**: Mock up a possible appearance of the code's return value."
            if have_return
            else ""
        )
        combine_ref_situation = (
            "and combine it with its calling situation in the project,"
            if referenced
            else ""
        )

        referencer_content = get_referencer_prompt(doc_item)
        reference_letter = get_referenced_prompt(doc_item)
        has_relationship = get_relationship_description(
            referencer_content, reference_letter
        )

        project_structure_prefix = ", and the related hierarchical structure of this project is as follows (The current object is marked with an *):"

        language = setting.project.language

        return chat_template.format_messages(
            combine_ref_situation=combine_ref_situation,
            file_path=file_path,
            project_structure_prefix=project_structure_prefix,
            project_structure=project_structure,
            code_type_tell=code_type_tell,
            code_name=code_name,
            code_content=code_content,
            have_return_tell=have_return_tell,
            has_relationship=has_relationship,
            reference_letter=reference_letter,
            referencer_content=referencer_content,
            parameters_or_attribute=parameters_or_attribute,
            language=language,
            code_analysis_summary=code_analysis_summary
        )
