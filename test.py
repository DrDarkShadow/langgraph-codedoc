from langchain_google_genai import ChatGoogleGenerativeAI
import os
from pydantic.v1 import SecretStr
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Get the API key from the environment
google_api_key = os.getenv('GOOGLE_API_KEY')

# Initialize the model
llm = ChatGoogleGenerativeAI(model='gemini-2.0-flash-exp')

# Invoke the model
response = llm.invoke([{'role': 'user', 'content': 'Hello, are you working?'}])
print(response.content)
