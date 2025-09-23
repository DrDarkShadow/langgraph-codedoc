import os
from pathlib import Path

# Root folder of the project (where the .git folder is located)
PROJECT_ROOT = Path(__file__).parent.parent.resolve()

# --- THIS IS A CHANGE ---
# Now all blueprint files will be saved inside this folder
BLUEPRINT_DIR = PROJECT_ROOT / "project_blueprint"

# The rest of the paths will be set automatically according to the new folder
FAISS_INDEX_PATH = BLUEPRINT_DIR / "faiss.index"
MAPPING_PATH = BLUEPRINT_DIR / "mapping.json"
CHUNK_MAP_PATH = BLUEPRINT_DIR / "chunk_map.json"

# Define the path to the reference DOCX file here
REFERENCE_DOCX_PATH = PROJECT_ROOT / "reference.docx"
