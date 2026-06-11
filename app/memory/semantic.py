import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from app.config import settings


class SemanticMemory:
    def __init__(self):
        self._client = chromadb.PersistentClient(path=settings.chroma_path)
        self._ef = SentenceTransformerEmbeddingFunction(model_name=settings.embedding_model)
        self._collection = self._client.get_or_create_collection(
            name="semantic_memory", embedding_function=self._ef
        )

    def search(self, query: str, user_id: str, top_k: int | None = None) -> list[str]:
        top_k = top_k or settings.semantic_top_k
        try:
            results = self._collection.query(
                query_texts=[query],
                n_results=top_k,
                where={"user_id": user_id},
            )
            chunks = []
            if results["documents"] and results["distances"]:
                for doc, dist in zip(results["documents"][0], results["distances"][0]):
                    similarity = 1 - dist
                    if similarity >= settings.semantic_similarity_threshold:
                        chunks.append(doc)
            return chunks
        except Exception as e:
            print(f"[SemanticMemory] search error: {e}")
            return []

    def add_text(self, text: str, user_id: str, source: str = "conversation") -> None:
        try:
            import uuid

            self._collection.add(
                ids=[str(uuid.uuid4())],
                documents=[text],
                metadatas=[{"user_id": user_id, "source": source}],
            )
        except Exception as e:
            print(f"[SemanticMemory] add_text error: {e}")
