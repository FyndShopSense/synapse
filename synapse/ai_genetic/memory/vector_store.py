from typing import List, Optional, Dict, Any
from langchain_core.embeddings import Embeddings
from langchain_core.documents import Document
from elasticsearch import AsyncElasticsearch
import uuid


class AsyncElasticVectorStore:
    def __init__(
        self,
        elasticsearch_url,
        index_name: str,
        embedding_model: Embeddings,
        embedding_dim: int,
        auth: Optional[bool] = True
    ):
        if auth:
            basic_auth = ("elastic", "p9SZTL4nImo8sqBvx3pU")
        else:
            basic_auth = None
        self.client = AsyncElasticsearch(hosts=[elasticsearch_url], verify_certs=False, basic_auth=basic_auth)

        self.index_name = index_name
        self.embedding_model = embedding_model
        self.embedding_dim = embedding_dim

    async def create_index(self):
        if not await self.client.indices.exists(index=self.index_name):
            await self.client.indices.create(
                index=self.index_name,
                body={
                    "settings": {
                        "number_of_shards": 1,
                        "number_of_replicas": 1
                    },
                    "mappings": {
                        "properties": {
                            "text": {"type": "text"},
                            "metadata": {"type": "object"},
                            "user_id": {"type": "keyword"},
                            "org_id": {"type": "keyword"},
                            "embedding": {
                                "type": "dense_vector",
                                "dims": self.embedding_dim,
                                "index": True,
                                "similarity": "cosine",
                            },
                        }
                    },
                },
            )

    async def add_texts(
        self,
        texts: List[str],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        user_id: Optional[str] = None,
        org_id: Optional[str] = None,
    ) -> List[str]:
        await self.create_index()
        embeddings = await self.embedding_model.aembed_documents(texts)
        ids = []

        for i, text in enumerate(texts):
            doc_id = str(uuid.uuid4())
            metadata = metadatas[i] if metadatas else {}
            doc_body = {
                "text": text,
                "metadata": metadata,
                "user_id": user_id,
                "org_id": org_id,
                "embedding": embeddings[i],
            }
            await self.client.index(index=self.index_name, id=doc_id, document=doc_body)
            ids.append(doc_id)

        return ids

    async def knn_similarity_search(
        self,
        query: str,
        k: int = 4,
        user_id: Optional[str] = None,
        org_id: Optional[str] = None,
    ) -> List[Document]:
        try:
            query_vector = await self.embedding_model.aembed_query(query)
            if len(query_vector) != self.embedding_dim:
                raise ValueError(
                    f"Embedding dimension mismatch: expected {self.embedding_dim}, got {len(query_vector)}"
                )

            # Build filter
            filters = []
            if user_id:
                filters.append({"term": {"user_id": user_id}})
            if org_id:
                filters.append({"term": {"org_id": org_id}})

            knn_query = {
                "size": k,
                "knn": {
                    "field": "embedding",
                    "query_vector": query_vector,
                    "k": k,
                    "num_candidates": k * 20
                },
                "_source": ["text", "metadata", "user_id", "org_id"]
            }

            response = await self.client.search(index=self.index_name, body=knn_query)
            hits = response["hits"]["hits"]

            return [
                Document(
                    page_content=hit["_source"]["text"],
                    metadata={
                        **hit["_source"].get("metadata", {}),
                        "user_id": hit["_source"].get("user_id"),
                        "org_id": hit["_source"].get("org_id"),
                        "_score": hit["_score"],
                    },
                )
                for hit in hits
            ]
        except Exception as e:
            raise RuntimeError(f"KNN similarity search failed: {e}")

    async def delete_index(self):
        if await self.client.indices.exists(index=self.index_name):
            await self.client.indices.delete(index=self.index_name)

    async def close(self):
        await self.client.close()
