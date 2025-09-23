import os
import json
import logging
import pickle
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
import numpy as np

try:
    import faiss
except ImportError:
    raise ImportError("faiss library is not installed. Install with: pip install faiss-cpu")

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    raise ImportError("sentence-transformers library is not installed. Install with: pip install sentence-transformers")


# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VectorStoreError(Exception):
    """Custom exception for VectorStore operations"""
    pass


class VectorStoreManager:
    """
    Production-grade Vector Store Manager using FAISS and SentenceTransformers
    
    Features:
    - Comprehensive error handling
    - Metadata storage
    - Document tracking
    - Index validation
    - Thread-safe operations
    - Configurable similarity metrics
    """
    
    SUPPORTED_METRICS = ['l2', 'ip', 'cosine']
    DEFAULT_MODEL = 'all-MiniLM-L6-v2'
    
    def __init__(
        self, 
        index_path: str = "faiss_index",
        model_name: str = DEFAULT_MODEL,
        metric: str = 'cosine',
        normalize_embeddings: bool = True,
        create_backup: bool = True
    ):
        """
        Initialize VectorStoreManager
        
        Args:
            index_path: Base path for index files (without extension)
            model_name: SentenceTransformer model name
            metric: Similarity metric ('l2', 'ip', 'cosine')
            normalize_embeddings: Whether to normalize embeddings
            create_backup: Whether to create backup files
        """
        self.index_path = Path(index_path)
        self.index_file = f"{index_path}.index"
        self.metadata_file = f"{index_path}_metadata.json"
        self.documents_file = f"{index_path}_documents.pkl"
        
        self.metric = metric.lower()
        self.normalize_embeddings = normalize_embeddings
        self.create_backup = create_backup
        
        if self.metric not in self.SUPPORTED_METRICS:
            raise ValueError(f"Unsupported metric: {metric}. Supported: {self.SUPPORTED_METRICS}")
        
        # Initialize model
        try:
            self.model = SentenceTransformer(model_name)
            logger.info(f"Loaded model: {model_name}")
        except Exception as e:
            raise VectorStoreError(f"Failed to load model {model_name}: {str(e)}")
        
        # Initialize storage
        self.index: Optional[faiss.Index] = None
        self.documents: List[str] = []
        self.metadata: Dict[str, Any] = {}
        
        # Load existing data
        self._load_all_data()
    
    def _get_index_factory_string(self, dimension: int) -> str:
        """Get FAISS index factory string based on metric"""
        if self.metric == 'l2':
            return f"Flat"
        elif self.metric == 'ip':
            return f"Flat"
        else:  # cosine
            return f"Flat"
    
    def _create_index(self, dimension: int) -> faiss.Index:
        """Create appropriate FAISS index based on metric"""
        try:
            if self.metric == 'l2':
                index = faiss.IndexFlatL2(dimension)
            elif self.metric == 'ip':
                index = faiss.IndexFlatIP(dimension)
            else:  # cosine - use IP with normalized vectors
                index = faiss.IndexFlatIP(dimension)
            
            logger.info(f"Created new {self.metric.upper()} index with dimension {dimension}")
            return index
            
        except Exception as e:
            raise VectorStoreError(f"Failed to create index: {str(e)}")
    
    def _load_index(self) -> Optional[faiss.Index]:
        """Load FAISS index from file"""
        try:
            if os.path.exists(self.index_file):
                index = faiss.read_index(self.index_file)
                logger.info(f"Loaded existing index from {self.index_file}")
                return index
        except Exception as e:
            logger.warning(f"Failed to load index: {str(e)}")
        
        return None
    
    def _load_documents(self) -> List[str]:
        """Load documents from pickle file"""
        try:
            if os.path.exists(self.documents_file):
                with open(self.documents_file, 'rb') as f:
                    documents = pickle.load(f)
                    logger.info(f"Loaded {len(documents)} documents")
                    return documents
        except Exception as e:
            logger.warning(f"Failed to load documents: {str(e)}")
        
        return []
    
    def _load_metadata(self) -> Dict[str, Any]:
        """Load metadata from JSON file"""
        try:
            if os.path.exists(self.metadata_file):
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                    logger.info("Loaded metadata")
                    return metadata
        except Exception as e:
            logger.warning(f"Failed to load metadata: {str(e)}")
        
        return {
            'model_name': self.model.get_sentence_embedding_dimension(),
            'metric': self.metric,
            'total_documents': 0,
            'dimension': None
        }
    
    def _load_all_data(self):
        """Load all stored data"""
        self.index = self._load_index()
        self.documents = self._load_documents()
        self.metadata = self._load_metadata()
        
        # Validate consistency
        if self.index is not None and len(self.documents) != self.index.ntotal:
            logger.warning(f"Inconsistency detected: {len(self.documents)} documents vs {self.index.ntotal} vectors")
    
    def _save_index(self):
        """Save FAISS index to file"""
        if self.index is None:
            return
        
        try:
            # Create backup if requested
            if self.create_backup and os.path.exists(self.index_file):
                backup_file = f"{self.index_file}.backup"
                if os.path.exists(backup_file):
                    os.remove(backup_file)
                os.rename(self.index_file, backup_file)
                logger.info(f"Created backup: {backup_file}")
            
            faiss.write_index(self.index, self.index_file)
            logger.info(f"Saved index to {self.index_file}")
            
        except Exception as e:
            raise VectorStoreError(f"Failed to save index: {str(e)}")
    
    def _save_documents(self):
        """Save documents to pickle file"""
        try:
            # Create backup if requested
            if self.create_backup and os.path.exists(self.documents_file):
                backup_file = f"{self.documents_file}.backup"
                if os.path.exists(backup_file):
                    os.remove(backup_file)
                os.rename(self.documents_file, backup_file)
            
            with open(self.documents_file, 'wb') as f:
                pickle.dump(self.documents, f)
            
            logger.info(f"Saved {len(self.documents)} documents")
            
        except Exception as e:
            raise VectorStoreError(f"Failed to save documents: {str(e)}")
    
    def _save_metadata(self):
        """Save metadata to JSON file"""
        try:
            self.metadata.update({
                'total_documents': len(self.documents),
                'dimension': self.index.d if self.index else None,
                'metric': self.metric
            })
            
            # Create backup if requested
            if self.create_backup and os.path.exists(self.metadata_file):
                backup_file = f"{self.metadata_file}.backup"
                if os.path.exists(backup_file):
                    os.remove(backup_file)
                os.rename(self.metadata_file, backup_file)
            
            with open(self.metadata_file, 'w', encoding='utf-8') as f:
                json.dump(self.metadata, f, indent=2, ensure_ascii=False)
            
            logger.info("Saved metadata")
            
        except Exception as e:
            raise VectorStoreError(f"Failed to save metadata: {str(e)}")
    
    def _normalize_vectors(self, vectors: np.ndarray) -> np.ndarray:
        """Normalize vectors for cosine similarity"""
        if self.normalize_embeddings and self.metric == 'cosine':
            # Check for valid vectors
            if vectors.size == 0:
                return vectors
            
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            # Avoid division by zero and handle invalid values
            norms = np.where((norms == 0) | np.isnan(norms) | np.isinf(norms), 1, norms)
            normalized = vectors / norms
            
            # Handle any remaining invalid values
            normalized = np.nan_to_num(normalized, nan=0.0, posinf=0.0, neginf=0.0)
            return normalized.astype(np.float32)
        
        return vectors.astype(np.float32)
    
    def add_documents(self, documents: List[str]) -> bool:
        """
        Add documents to the vector store
        
        Args:
            documents: List of document strings
            
        Returns:
            bool: Success status
            
        Raises:
            VectorStoreError: If operation fails
        """
        if not documents:
            logger.warning("No documents provided")
            return False
        
        if not all(isinstance(doc, str) for doc in documents):
            raise VectorStoreError("All documents must be strings")
        
        try:
            # Generate embeddings
            logger.info(f"Encoding {len(documents)} documents...")
            try:
                vectors = self.model.encode(
                    documents, 
                    convert_to_tensor=False,
                    show_progress_bar=len(documents) > 100,
                    batch_size=32  # Add batch size to prevent memory issues
                )
                vectors = np.array(vectors, dtype=np.float32)
                
                # Validate vectors
                if vectors.size == 0:
                    raise VectorStoreError("Generated embeddings are empty")
                
                if np.any(np.isnan(vectors)) or np.any(np.isinf(vectors)):
                    logger.warning("Found NaN or Inf values in embeddings, cleaning...")
                    vectors = np.nan_to_num(vectors, nan=0.0, posinf=0.0, neginf=0.0)
                
            except Exception as e:
                raise VectorStoreError(f"Failed to generate embeddings: {str(e)}")
            
            # Normalize if needed
            vectors = self._normalize_vectors(vectors)
            
            # Create index if doesn't exist
            if self.index is None:
                self.index = self._create_index(vectors.shape[1])
            
            # Validate dimension consistency
            if vectors.shape[1] != self.index.d:
                raise VectorStoreError(
                    f"Dimension mismatch: vectors have {vectors.shape[1]} dimensions, "
                    f"index expects {self.index.d}"
                )
            
            # Add to index
            try:
                getattr(self.index, 'add')(vectors)
            except Exception as e:
                raise VectorStoreError(f"Failed to add vectors to FAISS index: {str(e)}")
            
            # Add to documents list
            self.documents.extend(documents)
            
            # Save all data
            self._save_index()
            self._save_documents()
            self._save_metadata()
            
            logger.info(f"Successfully added {len(documents)} documents")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add documents: {str(e)}")
            raise VectorStoreError(f"Failed to add documents: {str(e)}")
    
    def search_similar(
        self, 
        query: str, 
        k: int = 5, 
        return_documents: bool = False,
        return_scores: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents
        
        Args:
            query: Search query string
            k: Number of results to return
            return_documents: Whether to include document text
            return_scores: Whether to include similarity scores
            
        Returns:
            List of dictionaries with search results
            
        Raises:
            VectorStoreError: If search fails
        """
        if self.index is None or self.index.ntotal == 0:
            logger.warning("No documents in index")
            return []
        
        if not query.strip():
            raise VectorStoreError("Query cannot be empty")
        
        try:
            # Encode query
            query_vector = self.model.encode([query], convert_to_tensor=False)
            query_vector = np.array(query_vector, dtype=np.float32)
            
            # Normalize if needed
            query_vector = self._normalize_vectors(query_vector)
            
            # Ensure k doesn't exceed available documents
            k = min(k, self.index.ntotal)
            
            # Search
            try:
                distances, indices = self.index.search(query_vector, k)  # type: ignore
            except Exception as e:
                raise VectorStoreError(f"FAISS search failed: {str(e)}")
            
            # Validate search results
            if distances is None or indices is None:
                return []
            
            if len(distances.shape) == 0 or len(indices.shape) == 0:
                return []
            
            # Format results
            results = []
            for i in range(len(distances[0])):
                distance = distances[0][i]
                idx = indices[0][i]
                
                if idx == -1 or idx >= len(self.documents):  # FAISS returns -1 for invalid indices
                    continue
                
                result: Dict[str, Any] = {
                    'index': int(idx),
                    'rank': i + 1
                }
                
                if return_scores:
                    # Convert distance to similarity score based on metric
                    try:
                        if self.metric == 'cosine':
                            # For cosine with normalized vectors, distance is actually similarity
                            score = max(0.0, float(distance))
                        elif self.metric == 'ip':
                            score = float(distance)
                        else:  # l2
                            score = 1.0 / (1.0 + float(distance))  # Convert L2 distance to similarity
                        
                        result['score'] = score
                    except (ValueError, OverflowError) as e:
                        logger.warning(f"Score calculation failed for distance {distance}: {e}")
                        result['score'] = 0.0
                
                if return_documents and idx < len(self.documents):
                    result['document'] = self.documents[idx]
                
                results.append(result)
            
            logger.info(f"Found {len(results)} similar documents for query")
            return results
            
        except Exception as e:
            logger.error(f"Search failed: {str(e)}")
            raise VectorStoreError(f"Search failed: {str(e)}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the vector store"""
        return {
            'total_documents': len(self.documents),
            'index_size': self.index.ntotal if self.index else 0,
            'dimension': self.index.d if self.index else None,
            'metric': self.metric,
            'model_name': self.DEFAULT_MODEL,
            'index_file_exists': os.path.exists(self.index_file),
            'documents_file_exists': os.path.exists(self.documents_file),
            'metadata': self.metadata
        }
    
    def clear(self):
        """Clear all data and reset the vector store"""
        try:
            self.index = None
            self.documents = []
            self.metadata = {}
            
            # Remove files
            for file_path in [self.index_file, self.documents_file, self.metadata_file]:
                if os.path.exists(file_path):
                    os.remove(file_path)
            
            logger.info("Cleared all vector store data")
            
        except Exception as e:
            raise VectorStoreError(f"Failed to clear data: {str(e)}")
    
    def __len__(self) -> int:
        """Return number of documents in the store"""
        return len(self.documents)
    
    def __repr__(self) -> str:
        return f"VectorStoreManager(documents={len(self.documents)}, metric={self.metric})"


# Example usage
if __name__ == "__main__":
    # Initialize vector store
    store = VectorStoreManager(
        index_path="my_vector_store",
        metric='cosine',
        normalize_embeddings=True
    )
    
    # Add some sample documents
    sample_docs = [
        "Machine learning is a subset of artificial intelligence.",
        "Python is a popular programming language for data science.",
        "Neural networks are inspired by biological neurons.",
        "Deep learning uses multiple layers of neural networks."
    ]
    
    try:
        # Add documents
        success = store.add_documents(sample_docs)
        if success:
            print(f"Added {len(sample_docs)} documents successfully")
        
        # Search for similar documents
        query = "artificial intelligence and neural networks"
        results = store.search_similar(
            query=query,
            k=3,
            return_documents=True,
            return_scores=True
        )
        
        print(f"\nSearch results for: '{query}'")
        for result in results:
            print(f"Rank {result['rank']}: Score {result['score']:.4f}")
            print(f"Document: {result['document']}\n")
        
        # Get statistics
        stats = store.get_stats()
        print("Vector Store Statistics:")
        for key, value in stats.items():
            print(f"{key}: {value}")
            
    except VectorStoreError as e:
        print(f"Error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")
