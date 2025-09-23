import os
import json
from src.tools.code_parser.parser_agent import CodeParserAgent
from src.utils.vector_store_manager import VectorStoreManager
# config file se naye, organized paths import karein
from src.config import FAISS_INDEX_PATH, MAPPING_PATH, CHUNK_MAP_PATH, BLUEPRINT_DIR

def create_initial_index_and_mapping(source_repo_path: str, docs_repo_path: str):
    """
    Pehli baar chalane ke liye index aur mapping file banata hai.
    Yeh function source code ko parse karta hai, ek mapping banata hai,
    aur documentation ke liye ek FAISS vector index taiyaar karta hai.
    """
    if not os.path.isdir(source_repo_path):
        print(f"Error: Source repo path not found at '{source_repo_path}'")
        return
    if not os.path.isdir(docs_repo_path):
        print(f"Error: Docs repo path not found at '{docs_repo_path}'")
        return

    # --- BADLAAV 1: Blueprint folder banayein ---
    # File save karne se pehle, sunishchit karein ki directory maujood hai
    os.makedirs(BLUEPRINT_DIR, exist_ok=True)

    # Hamaare tools ko initialize karein
    parser = CodeParserAgent()
    # --- BADLAAV 2: Config se FAISS path ka istemal karein ---
    vector_store = VectorStoreManager(str(FAISS_INDEX_PATH))

    mapping = {}
    doc_chunks = []
    chunk_to_code_map = []

    print("Blueprint banaya jaa raha hai... Source code ko parse kiya jaa raha hai...")
    
    # Source Code ko Parse karein (Aapka logic waise hi hai)
    for root, _, files in os.walk(source_repo_path):
        for file in files:
            if file.endswith(".py"):
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, source_repo_path)
                
                doc_file_name = os.path.splitext(os.path.basename(file_path))[0] + ".md"
                doc_path = os.path.join(docs_repo_path, doc_file_name)

                code_elements = parser.parse_file(file_path)

                all_code_elements = code_elements.functions + code_elements.classes
                for cls in code_elements.classes:
                    all_code_elements.extend(cls.methods)

                for element in all_code_elements:
                    element_id = f"{rel_path}::{element.name}"
                    mapping[element_id] = {
                        "doc_path": doc_path,
                        "start_line": element.start_line,
                        "end_line": element.end_line,
                    }
                    
                    doc_chunks.append(f"Documentation for function {element.name} in {rel_path}")
                    chunk_to_code_map.append(element_id)

    if not doc_chunks:
        print("Index banane ke liye koi Python files ya code elements nahi mile.")
        return

    # FAISS Index Banayein
    print(f"{len(doc_chunks)} document chunks ke saath FAISS index banaya jaa raha hai...")
    vector_store.add_documents(doc_chunks)
    print(f"FAISS index '{FAISS_INDEX_PATH}' par safaltapoorvak ban gaya.")

    # --- BADLAAV 3: Config se baaki paths ka istemal karein ---
    # Mapping File Save Karein
    with open(MAPPING_PATH, "w") as f:
        json.dump(mapping, f, indent=4)
    print(f"mapping.json '{MAPPING_PATH}' par safaltapoorvak ban gayi.")

    # Chunk to code map save karein
    with open(CHUNK_MAP_PATH, "w") as f:
        json.dump(chunk_to_code_map, f, indent=4)
    print(f"chunk_map.json '{CHUNK_MAP_PATH}' par safaltapoorvak ban gayi.")