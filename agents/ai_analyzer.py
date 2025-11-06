import os
from google.oauth2 import service_account
from langchain_core.messages import HumanMessage
from langchain_google_vertexai import ChatVertexAI
from project_manager import ProjectManager
from settings import SettingsManager
from tenacity import Retrying, stop_after_attempt, wait_exponential, retry_if_exception_type
from google.api_core.exceptions import ResourceExhausted

def get_vertex_ai_client():
    """
    Initializes and returns the Vertex AI client.
    """
    setting = SettingsManager.get_setting()
    
    key_path = setting.vertex_ai.key_path
    credentials = service_account.Credentials.from_service_account_file(key_path)

    return ChatVertexAI(
        project=setting.vertex_ai.project_id,
        location=setting.vertex_ai.region,
        credentials=credentials,
        model_name="gemini-2.5-pro",
        temperature=0.1,
        max_tokens=4096
    )

class AIAnalyzer:
    def __init__(self):
        self.settings = SettingsManager.get_setting()
        repo_path = self.settings.project.target_repo or "."
        self.project_manager = ProjectManager(repo_path=repo_path)
        self.llm = get_vertex_ai_client()


    def analyze_code(self, file_path):
        """
        Analyzes the code in a given file using the CodeParserAgent.
        """
        try:
            full_path = os.path.join(self.project_manager.repo_path, file_path)
            parsed_code = self.project_manager.parser_agent.parse_file(full_path)
            return self.project_manager.parser_agent.extract_summary(parsed_code)
        except Exception as e:
            print(f"Error analyzing file {file_path}: {e}")
            return None
    
    def get_code_analysis_from_llm(self, file_path):
        analysis_summary = self.analyze_code(file_path)
        
        # Also get the raw code
        full_path = os.path.join(self.project_manager.repo_path, file_path)
        with open(full_path, 'r', encoding='utf-8') as f:
            raw_code = f.read()
        
        prompt = f"""
        Analyze the following Python code file:
        
        === RAW CODE ===
        {raw_code}
        === END CODE ===
        
        Parsed structure (for reference):
        {analysis_summary}
        
        Provide a brief summary of what this file does, focusing on its main purpose and key components.
        """
        
        retryer = Retrying(
            stop=stop_after_attempt(5),
            wait=wait_exponential(multiplier=1, min=2, max=60),
            retry=retry_if_exception_type(ResourceExhausted)
        )
        
        response = retryer(self.llm.invoke, [HumanMessage(content=prompt)])
        return response.content

    def get_project_summary(self):
        """
        Provides a summary of the entire project.
        """
        # This is a placeholder for now. We can implement this in more detail later.
        return {
            "project_structure": self.project_manager.get_project_structure(),
            "file_count": len(self.project_manager.get_project_structure().split('\n'))
        }

if __name__ == '__main__':
    analyzer = AIAnalyzer()
    
    # Example: Analyze a single file
    # Create a dummy file for testing
    if not os.path.exists("test_project"):
        os.makedirs("test_project")
    with open("test_project/test.py", "w") as f:
        f.write("def hello():\n    print('Hello, world!')")

    file_to_analyze = "test_project/test.py"
    # Get the analysis directly from the LLM
    llm_analysis = analyzer.get_code_analysis_from_llm(file_to_analyze)

    print("LLM Analysis:")
    print(llm_analysis)
    
    # Example: Get project summary
    project_summary = analyzer.get_project_summary()
    print("\nProject Summary:")
    print(project_summary)
