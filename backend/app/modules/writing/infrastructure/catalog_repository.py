from typing import Any, Literal

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase


class PyMongoWritingCatalogRepository:
    """Repository providing read operations for Writing task prompts and visual assets."""

    def __init__(self, db: AsyncDatabase):
        self.db = db
        self.task1_items_col = db["writing_task1_items"]
        self.task1_visuals_col = db["writing_task1_visuals"]
        self.task2_items_col = db["writing_task2_items"]
        self.task2_opinions_col = db["writing_task2_opinions"]

    async def list_curriculum_prompt_sources(
        self, task_number: Literal[1, 2]
    ) -> list[dict[str, Any]]:
        collection = self.task1_items_col if task_number == 1 else self.task2_items_col
        category = "visualType" if task_number == 1 else "essayType"
        cursor = collection.find(
            {}, {"questionTopic": 1, category: 1, "status": 1, "createdAt": 1, "updatedAt": 1}
        ).sort([("updatedAt", -1), ("createdAt", -1), ("_id", 1)])
        return await cursor.to_list()

    def _safe_object_id_query(self, id_str: str) -> dict[str, Any]:
        if ObjectId.is_valid(id_str):
            return {"$or": [{"_id": ObjectId(id_str)}, {"_id": id_str}]}
        return {"_id": id_str}

    async def list_additional_task_refs(self, task_number: int, task_ref: str) -> list[str]:
        collection = self.task1_items_col if task_number == 1 else self.task2_items_col
        field = "visualType" if task_number == 1 else "essayType"
        target = await collection.find_one(
            {"status": "published", **self._safe_object_id_query(task_ref)}, {field: 1}
        )
        if not target:
            return []
        query = {"status": "published"}
        kind = str(target.get(field) or "").strip().lower()
        if kind:
            query[field] = "_".join(kind.split())
        cursor = collection.find(query, {"_id": 1}).sort([("createdAt", 1), ("_id", 1)])
        return [str(doc["_id"]) async for doc in cursor]

    def _normalize_doc(self, doc: dict[str, Any] | None) -> dict[str, Any] | None:
        if not doc:
            return None
        res = dict(doc)
        res["_id"] = str(res["_id"])
        res["id"] = str(res["_id"])
        return res

    async def get_result_topics(self, ids: set[str], *, task_number: int) -> dict[str, str]:
        metadata = await self.get_result_metadata(ids, task_number=task_number)
        return {item_id: item["questionTopic"] for item_id, item in metadata.items()}

    async def get_result_metadata(
        self, ids: set[str], *, task_number: int
    ) -> dict[str, dict[str, str]]:
        if not ids:
            return {}
        collection = self.task1_items_col if task_number == 1 else self.task2_items_col
        type_field = "visualType" if task_number == 1 else "essayType"
        object_ids = [ObjectId(value) for value in ids if ObjectId.is_valid(value)]
        cursor = collection.find(
            {"_id": {"$in": [*ids, *object_ids]}}, {"questionTopic": 1, "title": 1, type_field: 1}
        )
        metadata = {}
        async for doc in cursor:
            item_id = str(doc["_id"])
            if isinstance(doc["_id"], str) or item_id not in metadata:
                metadata[item_id] = {
                    "questionTopic": str(doc.get("questionTopic") or doc.get("title") or ""),
                    type_field: str(doc.get(type_field) or ""),
                }
        return metadata

    async def list_task1_items(
        self,
        visual_type: str | None = None,
        status: str = "published",
        limit: int = 100,
        skip: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if status:
            query["status"] = status
        if visual_type and visual_type.lower() != "all":
            query["visualType"] = visual_type.lower()

        total = await self.task1_items_col.count_documents(query)
        cursor = (
            self.task1_items_col.find(query)
            .sort([("updatedAt", DESCENDING), ("_id", ASCENDING)])
            .skip(skip)
            .limit(limit)
        )
        items = [self._normalize_doc(doc) async for doc in cursor]
        return [i for i in items if i is not None], total

    async def get_task1_item_by_id(self, item_id: str) -> dict[str, Any] | None:
        doc = await self.task1_items_col.find_one(self._safe_object_id_query(item_id))
        return self._normalize_doc(doc)

    async def get_task1_visual_by_id(self, image_id: str) -> tuple[bytes, str] | None:
        doc = await self.task1_visuals_col.find_one(self._safe_object_id_query(image_id))
        if not doc:
            return None

        raw_data = doc.get("imageData")
        mime_type = doc.get("mimeType", "image/png")

        if isinstance(raw_data, bytes):
            return raw_data, mime_type
        if hasattr(raw_data, "buffer"):
            return bytes(raw_data.buffer), mime_type
        return None

    async def list_task2_items(
        self,
        essay_type: str | None = None,
        status: str = "published",
        limit: int = 100,
        skip: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if status:
            query["status"] = status
        if essay_type and essay_type.lower() != "all":
            query["essayType"] = essay_type.lower()

        total = await self.task2_items_col.count_documents(query)
        cursor = (
            self.task2_items_col.find(query)
            .sort([("updatedAt", DESCENDING), ("_id", ASCENDING)])
            .skip(skip)
            .limit(limit)
        )
        items = [self._normalize_doc(doc) async for doc in cursor]
        return [i for i in items if i is not None], total

    async def get_task2_item_by_id(self, item_id: str) -> dict[str, Any] | None:
        doc = await self.task2_items_col.find_one(self._safe_object_id_query(item_id))
        return self._normalize_doc(doc)

    async def list_task2_opinions(
        self, limit: int = 50, skip: int = 0
    ) -> tuple[list[dict[str, Any]], int]:
        total = await self.task2_opinions_col.count_documents({})
        cursor = self.task2_opinions_col.find({}).sort([("_id", ASCENDING)]).skip(skip).limit(limit)
        items = [self._normalize_doc(doc) async for doc in cursor]
        return [i for i in items if i is not None], total

    async def get_task2_opinion_by_id(self, essay_id: str) -> dict[str, Any] | None:
        query = {"$or": [{"essayId": essay_id}, self._safe_object_id_query(essay_id)]}
        doc = await self.task2_opinions_col.find_one(query)
        return self._normalize_doc(doc)

    def get_task2_opinion_structure(self) -> dict[str, Any]:
        return {
            "title": "Band 9 Opinion Essay Structure",
            "paragraphs": [
                {
                    "title": "Introduction",
                    "elements": [
                        "Paraphrase the background prompt",
                        "Clear thesis statement with explicit opinion",
                        "Outline main supporting reasons",
                    ],
                },
                {
                    "title": "Body Paragraph 1",
                    "elements": [
                        "Topic sentence presenting first main argument",
                        "Explanation and causal elaboration",
                        "Concrete illustrative example",
                        "Concluding link back to thesis",
                    ],
                },
                {
                    "title": "Body Paragraph 2",
                    "elements": [
                        "Topic sentence presenting second main argument or counter-view refute",
                        "Detailed explanation and real-world implication",
                        "Supporting example",
                        "Concluding sentence",
                    ],
                },
                {
                    "title": "Conclusion",
                    "elements": [
                        "Restate thesis in fresh words",
                        "Summarize the key points without introducing new ideas",
                        "Final thought or recommendation",
                    ],
                },
            ],
        }
