from typing import Any, Dict, List, Optional

from app.config import settings


class AgentMemory:

    def __init__(self, collection_name: str = "agent_memory"):
        self.collection_name = collection_name
        self._client = None
        self._collection = None

    async def _get_client(self):
        if self._client is None:
            from qdrant_client import QdrantClient
            from qdrant_client.http.models import Distance, VectorParams

            self._client = QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY,
            )

            collections = self._client.get_collections().collections
            collection_names = [c.name for c in collections]

            if self.collection_name not in collection_names:
                self._client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=1536, distance=Distance.COSINE),
                )

        return self._client

    async def store(
        self,
        key: str,
        data: Dict[str, Any],
        embedding: Optional[List[float]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        client = await self._get_client()

        import uuid

        point_id = str(uuid.uuid4())

        payload = {
            "key": key,
            "data": data,
            **(metadata or {}),
        }

        if embedding:
            from qdrant_client.http.models import PointStruct

            client.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(
                        id=point_id,
                        vector=embedding,
                        payload=payload,
                    )
                ],
            )

        return point_id

    async def retrieve(self, key: str) -> Optional[Dict[str, Any]]:
        client = await self._get_client()

        results = client.scroll(
            collection_name=self.collection_name,
            scroll_filter={"must": [{"key": "key", "match": {"value": key}}]},
            limit=1,
        )

        if results and results[0]:
            return results[0][0].payload.get("data")

        return None

    async def search(
        self,
        query_embedding: List[float],
        limit: int = 10,
        filter_conditions: Optional[Dict] = None,
    ) -> List[Dict[str, Any]]:
        client = await self._get_client()

        search_params = {
            "collection_name": self.collection_name,
            "query_vector": query_embedding,
            "limit": limit,
        }

        if filter_conditions:
            search_params["query_filter"] = filter_conditions

        results = client.search(**search_params)

        return [
            {
                "id": hit.id,
                "score": hit.score,
                "data": hit.payload.get("data"),
                "metadata": {k: v for k, v in hit.payload.items() if k != "data"},
            }
            for hit in results
        ]

    async def delete(self, key: str) -> bool:
        client = await self._get_client()

        client.delete(
            collection_name=self.collection_name,
            points_selector={"filter": {"must": [{"key": "key", "match": {"value": key}}]}},
        )

        return True

    async def clear(self) -> bool:
        client = await self._get_client()

        client.delete_collection(collection_name=self.collection_name)

        from qdrant_client.http.models import Distance, VectorParams

        client.create_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(size=1536, distance=Distance.COSINE),
        )

        return True
