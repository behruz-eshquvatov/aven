import re
from functools import cmp_to_key
from math import isfinite
from typing import Any, Literal

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.examinations.domain.sanitization import (
    sanitize_block_doc,
    sanitize_question_dict,
)

BLOCK_RANGE_ID_PATTERN = re.compile(r"^(.*)_(\d+)-(\d+)$")


def parse_block_question_range(block_id: str) -> dict[str, int]:
    safe_id = str(block_id or "").strip()
    match = BLOCK_RANGE_ID_PATTERN.match(safe_id)
    if not match:
        return {}
    try:
        start = int(match.group(2))
        end = int(match.group(3))
        if start <= end:
            return {"start": start, "end": end}
    except (ValueError, TypeError):
        pass
    return {}


def format_iso_datetime(val: Any) -> str | None:
    if not val:
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def _compare_reading_documents(left: dict[str, Any], right: dict[str, Any]) -> int:
    for field in ("book", "test", "passageNumber"):
        if field not in left or field not in right:
            continue
        try:
            a, b = float(left[field] or 0), float(right[field] or 0)
        except (TypeError, ValueError, OverflowError):
            continue
        if isfinite(a) and isfinite(b) and a != b:
            return -1 if a < b else 1
    a = (format_iso_datetime(left.get("createdAt")) or "", str(left["_id"]).casefold())
    b = (format_iso_datetime(right.get("createdAt")) or "", str(right["_id"]).casefold())
    return (a > b) - (a < b)


def _part_numbers(document: dict[str, Any]) -> list[int]:
    numbers = set()
    for part in document.get("parts") or []:
        match = re.match(r"^\s*\+?([0-9]+)", str(part.get("partNumber") or ""))
        if match and (number := int(match[1])) > 0:
            numbers.add(number)
    return sorted(numbers)


class PyMongoCatalogRepository:
    """Repository executing queries across Listening & Reading catalog collections."""

    def __init__(self, db: AsyncDatabase):
        self.db = db

    async def resolve_listening_blocks_collection(self) -> str:
        for name in ("listening_blocks", "listeninig_blocks"):
            if await self.db[name].find_one({}, {"_id": 1}):
                return name
        return "listening_blocks"

    async def get_listening_test_parts(self, test_id: str, status: str) -> dict[str, Any] | None:
        query = {"_id": test_id}
        if status:
            query["status"] = status
        return await self.db["listening_tests"].find_one(
            query, {"title": 1, "module": 1, "status": 1, "parts": 1}
        )

    async def list_published_listening_part_numbers(self) -> list[dict[str, Any]]:
        cursor = self.db["listening_tests"].find(
            {"status": "published"}, {"parts.partNumber": 1, "createdAt": 1}
        )
        return await cursor.to_list()

    async def list_additional_task_refs(self, source: str, families: tuple[str, ...]) -> list[str]:
        published: dict[str, Any] = {"status": "published"}
        if source in {"listening_block", "listening_question_family"}:
            collection = self.db[await self.resolve_listening_blocks_collection()]
            query = {"blockType": {"$in": list(families)}} if families else {}
            return [
                str(doc["_id"]) async for doc in collection.find(query, {"_id": 1}).sort("_id", 1)
            ]

        if source in {"listening_full", "listening_part"}:
            documents = (
                await self.db["listening_tests"]
                .find(published, {"parts.partNumber": 1, "createdAt": 1})
                .to_list()
            )
            documents.sort(
                key=lambda doc: (format_iso_datetime(doc.get("createdAt")) or "", str(doc["_id"]))
            )
            if source == "listening_full":
                return [str(doc["_id"]) for doc in documents]
            return [
                f"{doc['_id']}::part:{part}" for doc in documents for part in _part_numbers(doc)
            ]

        projection = {"book": 1, "test": 1, "passageNumber": 1, "createdAt": 1}
        if source == "reading_full":
            documents = await self.db["reading_tests"].find(published, projection).to_list()
        else:
            if families:
                published["questionFamily"] = {"$in": list(families)}
            passage_ids = await self.db["reading_blocks"].distinct("passageId", published)
            documents = (
                await self.db["reading_passages"]
                .find({"status": "published", "_id": {"$in": passage_ids}}, projection)
                .to_list()
            )
        documents.sort(key=cmp_to_key(_compare_reading_documents))
        return [str(doc["_id"]) for doc in documents]

    async def list_curriculum_test_sources(
        self, section: Literal["reading", "listening"]
    ) -> list[dict[str, Any]]:
        cursor = (
            self.db[f"{section}_tests"]
            .find({}, {"title": 1, "module": 1, "status": 1, "createdAt": 1, "updatedAt": 1})
            .sort([("updatedAt", -1), ("createdAt", -1), ("_id", 1)])
        )
        return await cursor.to_list()

    async def get_listening_part_block_metadata(
        self, collection: str, block_ids: set[str]
    ) -> dict[str, dict[str, Any]]:
        if not block_ids:
            return {}
        cursor = await self.db[collection].aggregate(
            [
                {"$match": {"_id": {"$in": list(block_ids)}}},
                {
                    "$project": {
                        "blockType": 1,
                        "questionFamily": 1,
                        "display.title": 1,
                        "instruction": 1,
                        "questionsCount": {
                            "$cond": [{"$isArray": "$questions"}, {"$size": "$questions"}, 0]
                        },
                    }
                },
            ]
        )
        return {doc["_id"]: doc async for doc in cursor}

    async def get_existing_listening_audio_ids(self, audio_ids: set[str]) -> set[str]:
        if not audio_ids:
            return set()
        cursor = self.db["listening_audios"].find({"_id": {"$in": list(audio_ids)}}, {"_id": 1})
        return {doc["_id"] async for doc in cursor}

    async def get_result_titles(self, kind: str, ids: set[str]) -> dict[str, tuple[str, str]]:
        metadata = await self.get_result_metadata(kind, ids)
        return {
            item_id: (str(item["title"] or ""), str(item.get("questionFamily") or ""))
            for item_id, item in metadata.items()
        }

    async def get_result_metadata(self, kind: str, ids: set[str]) -> dict[str, dict[str, Any]]:
        if not ids:
            return {}
        collection_name, fields = {
            "reading_test": ("reading_tests", ("title", "module", "book", "test")),
            "listening_test": (
                "listening_tests",
                ("title", "module", "section", "parts.partNumber", "parts.questionRange"),
            ),
            "reading_passage": ("reading_passages", ("title", "passageTitle", "heading")),
            "listening_block": (
                "listening_blocks",
                ("display.title", "questionFamily", "blockType"),
            ),
        }[kind]
        if kind == "listening_block":
            collection_name = await self.resolve_listening_blocks_collection()
        cursor = self.db[collection_name].find(
            {"_id": {"$in": list(ids)}}, dict.fromkeys(fields, 1)
        )
        metadata = {}
        async for doc in cursor:
            item_id = str(doc.pop("_id"))
            if kind == "listening_block":
                display = doc.pop("display", None)
                title = display.get("title") if isinstance(display, dict) else ""
            elif kind == "reading_passage":
                title = doc.get("title") or doc.get("passageTitle") or doc.get("heading")
            else:
                title = doc.get("title")
            if kind == "listening_test":
                counts = {}
                for part in doc.pop("parts", None) or []:
                    if not isinstance(part, dict):
                        continue
                    question_range = part.get("questionRange") or {}
                    if not isinstance(question_range, dict):
                        continue
                    start, end = question_range.get("start"), question_range.get("end")
                    if (
                        isinstance(start, (int, float))
                        and isinstance(end, (int, float))
                        and (
                            1 <= start <= end
                            and float(start).is_integer()
                            and float(end).is_integer()
                        )
                    ):
                        counts[str(part.get("partNumber"))] = int(end - start + 1)
                doc["partQuestionCounts"] = counts
            metadata[item_id] = {**doc, "title": title or ""}
        return metadata

    async def list_listening_tests(
        self,
        status: str | None = "published",
        page: int = 1,
        limit: int = 10,
    ) -> tuple[list[dict[str, Any]], int]:
        collection = self.db["listening_tests"]
        query: dict[str, Any] = {}
        if status and status != "all":
            query["status"] = status

        total = await collection.count_documents(query)
        skip = (page - 1) * limit
        cursor = collection.find(query).sort([("createdAt", 1), ("_id", 1)]).skip(skip).limit(limit)

        tests: list[dict[str, Any]] = []
        async for doc in cursor:
            parts = doc.get("parts", []) or []
            total_blocks = sum(len(p.get("blocks", []) or []) for p in parts if isinstance(p, dict))
            tests.append(
                {
                    "_id": str(doc["_id"]),
                    "title": doc.get("title", ""),
                    "section": doc.get("section", "listening"),
                    "module": doc.get("module", "academic"),
                    "totalQuestions": doc.get("totalQuestions", 40),
                    "status": doc.get("status", "published"),
                    "partsCount": len(parts),
                    "totalBlocks": total_blocks,
                    "progressStatus": "available",
                    "accessStatus": "unlocked",
                    "progression": {"status": "available", "accessStatus": "unlocked"},
                    "createdAt": format_iso_datetime(doc.get("createdAt")),
                    "updatedAt": format_iso_datetime(doc.get("updatedAt")),
                }
            )
        return tests, total

    async def get_listening_test(
        self,
        test_id: str,
        status: str | None = None,
    ) -> dict[str, Any] | None:
        collection = self.db["listening_tests"]
        query: dict[str, Any] = {"_id": test_id}
        if status and status != "all":
            query["status"] = status

        test = await collection.find_one(query)
        if not test:
            return None

        parts = test.get("parts", []) or []
        block_ids: list[str] = []
        for p in parts:
            if isinstance(p, dict):
                for b in p.get("blocks", []) or []:
                    bid = b.get("blockId") if isinstance(b, dict) else str(b)
                    if bid:
                        block_ids.append(bid)

        # Hydrate blocks
        blocks_col = self.db["listening_blocks"]
        blocks_by_id: dict[str, dict[str, Any]] = {}
        if block_ids:
            async for b_doc in blocks_col.find({"_id": {"$in": block_ids}}):
                blocks_by_id[b_doc["_id"]] = b_doc

        # Hydrate audios
        audios_col = self.db["listening_audios"]
        audio_ids_set = set()
        if block_ids:
            async for a_doc in audios_col.find({"_id": {"$in": block_ids}}, {"_id": 1}):
                audio_ids_set.add(a_doc["_id"])

        enriched_parts = []
        for p in parts:
            if not isinstance(p, dict):
                continue
            p_num = p.get("partNumber", 1)
            raw_blocks = p.get("blocks", []) or []
            enriched_blocks = []
            for b in raw_blocks:
                bid = b.get("blockId") if isinstance(b, dict) else str(b)
                b_doc = blocks_by_id.get(bid, {})
                parsed_range = parse_block_question_range(bid)
                q_range = (
                    b.get("questionRange")
                    if isinstance(b, dict) and b.get("questionRange")
                    else parsed_range
                )
                disp = b_doc.get("display", {}) or {}
                instr = b_doc.get("instruction", {}) or {}
                q_list = b_doc.get("questions", []) or []
                enriched_blocks.append(
                    {
                        "blockId": bid,
                        "audioId": b.get("audioRef")
                        if isinstance(b, dict) and b.get("audioRef")
                        else bid,
                        "audioRef": b.get("audioRef")
                        if isinstance(b, dict) and b.get("audioRef")
                        else bid,
                        "order": b.get("order") if isinstance(b, dict) else None,
                        "questionRange": q_range,
                        "hasAudio": (bid in audio_ids_set),
                        "blockType": b_doc.get("blockType", ""),
                        "questionFamily": b_doc.get("questionFamily", ""),
                        "displayTitle": disp.get("title", "") if isinstance(disp, dict) else "",
                        "instruction": instr if isinstance(instr, dict) else {"text": str(instr)},
                        "questionsCount": len(q_list),
                    }
                )

            enriched_parts.append(
                {
                    "partNumber": p_num,
                    "questionRange": p.get("questionRange") or {},
                    "blocks": enriched_blocks,
                }
            )

        return {
            "_id": str(test["_id"]),
            "title": test.get("title", ""),
            "section": test.get("section", "listening"),
            "module": test.get("module", "academic"),
            "totalQuestions": test.get("totalQuestions", 40),
            "status": test.get("status", "published"),
            "parts": enriched_parts,
            "progressStatus": "available",
            "accessStatus": "unlocked",
            "progression": {"status": "available", "accessStatus": "unlocked"},
            "createdAt": format_iso_datetime(test.get("createdAt")),
            "updatedAt": format_iso_datetime(test.get("updatedAt")),
        }

    async def list_listening_part_groups(
        self,
        status: str | None = "published",
    ) -> list[dict[str, Any]]:
        collection = self.db["listening_tests"]
        query: dict[str, Any] = {}
        if status and status != "all":
            query["status"] = status

        tests_cursor = collection.find(query).sort(
            [("updatedAt", -1), ("createdAt", -1), ("_id", 1)]
        )
        tests = [t async for t in tests_cursor]

        all_block_ids: list[str] = []
        for t in tests:
            for p in t.get("parts", []) or []:
                if isinstance(p, dict):
                    for b in p.get("blocks", []) or []:
                        bid = b.get("blockId") if isinstance(b, dict) else str(b)
                        if bid:
                            all_block_ids.append(bid)

        blocks_col = self.db["listening_blocks"]
        blocks_by_id: dict[str, dict[str, Any]] = {}
        if all_block_ids:
            async for b_doc in blocks_col.find({"_id": {"$in": all_block_ids}}):
                blocks_by_id[b_doc["_id"]] = b_doc

        audios_col = self.db["listening_audios"]
        audio_ids_set = set()
        if all_block_ids:
            async for a_doc in audios_col.find({"_id": {"$in": all_block_ids}}, {"_id": 1}):
                audio_ids_set.add(a_doc["_id"])

        groups: list[dict[str, Any]] = []
        for test in tests:
            test_id = str(test["_id"])
            test_title = test.get("title", test_id)
            module = test.get("module", "academic")
            t_status = test.get("status", "published")

            for part in test.get("parts", []) or []:
                if not isinstance(part, dict):
                    continue
                p_num = part.get("partNumber", 1)
                part_blocks = []
                for b in part.get("blocks", []) or []:
                    bid = b.get("blockId") if isinstance(b, dict) else str(b)
                    b_doc = blocks_by_id.get(bid, {})
                    parsed_range = parse_block_question_range(bid)
                    q_range = (
                        b.get("questionRange")
                        if isinstance(b, dict) and b.get("questionRange")
                        else parsed_range
                    )
                    disp = b_doc.get("display", {}) or {}
                    instr = b_doc.get("instruction", {}) or {}
                    q_list = b_doc.get("questions", []) or []
                    part_blocks.append(
                        {
                            "blockId": bid,
                            "audioId": b.get("audioRef")
                            if isinstance(b, dict) and b.get("audioRef")
                            else bid,
                            "audioRef": b.get("audioRef")
                            if isinstance(b, dict) and b.get("audioRef")
                            else bid,
                            "order": b.get("order") if isinstance(b, dict) else None,
                            "questionRange": q_range,
                            "hasAudio": (bid in audio_ids_set),
                            "blockType": b_doc.get("blockType", ""),
                            "questionFamily": b_doc.get("questionFamily", ""),
                            "displayTitle": disp.get("title", "") if isinstance(disp, dict) else "",
                            "instruction": instr
                            if isinstance(instr, dict)
                            else {"text": str(instr)},
                            "questionsCount": len(q_list),
                        }
                    )

                total_questions = sum(b["questionsCount"] for b in part_blocks)
                task_id = f"{test_id}::{p_num}"
                groups.append(
                    {
                        "taskId": task_id,
                        "testId": test_id,
                        "testTitle": test_title,
                        "module": module,
                        "status": t_status,
                        "partNumber": p_num,
                        "questionRange": part.get("questionRange") or {},
                        "blocks": part_blocks,
                        "blocksCount": len(part_blocks),
                        "totalQuestionsInBlocks": total_questions,
                        "progressStatus": "available",
                        "accessStatus": "unlocked",
                        "progression": {"status": "available", "accessStatus": "unlocked"},
                        "taskRefId": f"{test_id}::part:{p_num}",
                        "updatedAt": format_iso_datetime(test.get("updatedAt")),
                        "createdAt": format_iso_datetime(test.get("createdAt")),
                    }
                )
        return groups

    async def list_listening_blocks(
        self,
        question_family: str | None = None,
        block_type: str | None = None,
        page: int = 1,
        limit: int = 10,
    ) -> tuple[list[dict[str, Any]], int]:
        collection = self.db["listening_blocks"]
        query: dict[str, Any] = {}
        if question_family:
            query["questionFamily"] = question_family
        if block_type:
            query["blockType"] = block_type

        total = await collection.count_documents(query)
        skip = (page - 1) * limit
        cursor = collection.find(query).sort([("_id", 1)]).skip(skip).limit(limit)

        blocks = [b async for b in cursor]
        bids = [b["_id"] for b in blocks]
        audios_col = self.db["listening_audios"]
        audio_ids = {a["_id"] async for a in audios_col.find({"_id": {"$in": bids}}, {"_id": 1})}

        result = []
        for b in blocks:
            q_list = b.get("questions", []) or []
            disp = b.get("display", {}) or {}
            instr = b.get("instruction", {}) or {}
            q_numbers = [
                q.get("number")
                for q in q_list
                if isinstance(q, dict) and q.get("number") is not None
            ]
            result.append(
                {
                    "_id": str(b["_id"]),
                    "blockType": b.get("blockType", ""),
                    "questionFamily": b.get("questionFamily", ""),
                    "instruction": instr if isinstance(instr, dict) else {"text": str(instr)},
                    "displayTitle": disp.get("title", "") if isinstance(disp, dict) else "",
                    "questionsCount": len(q_list),
                    "questionNumbers": q_numbers,
                    "hasAudio": (b["_id"] in audio_ids),
                    "progressStatus": "available",
                    "accessStatus": "unlocked",
                    "progression": {"status": "available", "accessStatus": "unlocked"},
                }
            )
        return result, total

    async def list_listening_practice_blocks(
        self,
        block_types: list[str],
        page: int = 1,
        limit: int = 10,
    ) -> tuple[list[dict[str, Any]], int]:
        collection = self.db["listening_blocks"]
        query: dict[str, Any] = {}
        if block_types:
            query["blockType"] = {"$in": block_types}

        total = await collection.count_documents(query)
        skip = (page - 1) * limit
        cursor = collection.find(query).sort([("_id", 1)]).skip(skip).limit(limit)

        blocks = [b async for b in cursor]
        bids = [b["_id"] for b in blocks]
        audios_col = self.db["listening_audios"]
        audio_ids = {a["_id"] async for a in audios_col.find({"_id": {"$in": bids}}, {"_id": 1})}

        result = []
        for b in blocks:
            q_list = b.get("questions", []) or []
            disp = b.get("display", {}) or {}
            instr = b.get("instruction", {}) or {}
            q_numbers = [
                q.get("number")
                for q in q_list
                if isinstance(q, dict) and q.get("number") is not None
            ]
            result.append(
                {
                    "_id": str(b["_id"]),
                    "blockType": b.get("blockType", ""),
                    "questionFamily": b.get("questionFamily", ""),
                    "instruction": instr if isinstance(instr, dict) else {"text": str(instr)},
                    "displayTitle": disp.get("title", "") if isinstance(disp, dict) else "",
                    "questionsCount": len(q_list),
                    "questionNumbers": q_numbers,
                    "hasAudio": (b["_id"] in audio_ids),
                    "progressStatus": "available",
                    "accessStatus": "unlocked",
                    "progression": {"status": "available", "accessStatus": "unlocked"},
                }
            )
        return result, total

    async def list_listening_families(
        self,
        block_type: str | None = None,
    ) -> list[dict[str, Any]]:
        collection = self.db["listening_blocks"]
        pipeline: list[dict[str, Any]] = []
        if block_type:
            pipeline.append({"$match": {"blockType": block_type}})

        pipeline.extend(
            [
                {
                    "$group": {
                        "_id": "$questionFamily",
                        "count": {"$sum": 1},
                        "blockTypes": {"$addToSet": "$blockType"},
                    }
                },
                {"$sort": {"_id": 1}},
            ]
        )
        cursor = await collection.aggregate(pipeline)
        families = []
        async for item in cursor:
            q_family = str(item.get("_id") or "other")
            b_types = sorted(item.get("blockTypes") or [])
            families.append(
                {
                    "questionFamily": q_family,
                    "count": item.get("count", 0),
                    "blockTypes": b_types,
                }
            )
        return families

    async def get_listening_block(self, block_id: str) -> dict[str, Any] | None:
        collection = self.db["listening_blocks"]
        block = await collection.find_one({"_id": block_id})
        if not block:
            return None

        audios_col = self.db["listening_audios"]
        audio_doc = await audios_col.find_one({"_id": block_id}, {"_id": 1})

        q_list = block.get("questions", []) or []
        disp = block.get("display", {}) or {}
        instr = block.get("instruction", {}) or {}
        q_numbers = [
            q.get("number") for q in q_list if isinstance(q, dict) and q.get("number") is not None
        ]
        sanitized_questions = [
            sanitize_question_dict(q) if isinstance(q, dict) else q for q in q_list
        ]

        return {
            "_id": str(block["_id"]),
            "blockType": block.get("blockType", ""),
            "questionFamily": block.get("questionFamily", ""),
            "instruction": instr if isinstance(instr, dict) else {"text": str(instr)},
            "display": disp,
            "displayTitle": disp.get("title", "") if isinstance(disp, dict) else "",
            "questions": sanitized_questions,
            "questionsCount": len(sanitized_questions),
            "questionNumbers": q_numbers,
            "hasAudio": bool(audio_doc),
            "progressStatus": "available",
            "accessStatus": "unlocked",
            "progression": {"status": "available", "accessStatus": "unlocked"},
        }

    # =========================================================================
    # READING CATALOG IMPLEMENTATION
    # =========================================================================

    async def list_reading_tests(
        self,
        status: str | None = "published",
    ) -> list[dict[str, Any]]:
        collection = self.db["reading_tests"]
        query: dict[str, Any] = {}
        if status and status != "all":
            query["status"] = status

        tests_cursor = collection.find(query).sort(
            [("updatedAt", -1), ("createdAt", -1), ("_id", 1)]
        )
        tests = [t async for t in tests_cursor]

        all_passage_ids: list[str] = []
        all_block_ids: list[str] = []
        for t in tests:
            for p in t.get("passages", []) or []:
                if isinstance(p, dict):
                    pid = p.get("passageId")
                    if pid:
                        all_passage_ids.append(pid)
                    for b in p.get("blocks", []) or []:
                        bid = b.get("blockId") if isinstance(b, dict) else str(b)
                        if bid:
                            all_block_ids.append(bid)

        passages_col = self.db["reading_passages"]
        passages_by_id: dict[str, dict[str, Any]] = {}
        if all_passage_ids:
            async for p_doc in passages_col.find({"_id": {"$in": all_passage_ids}}):
                passages_by_id[p_doc["_id"]] = p_doc

        blocks_col = self.db["reading_blocks"]
        blocks_by_id: dict[str, dict[str, Any]] = {}
        if all_block_ids:
            async for b_doc in blocks_col.find({"_id": {"$in": all_block_ids}}):
                blocks_by_id[b_doc["_id"]] = b_doc

        result = []
        for t in tests:
            passages_refs = t.get("passages", []) or []
            enriched_passages = []
            total_questions = 0
            for idx, p in enumerate(passages_refs, start=1):
                if not isinstance(p, dict):
                    continue
                pid = p.get("passageId")
                p_doc = passages_by_id.get(pid, {})
                p_num = p.get("passageNumber") or idx
                blocks_for_p = []
                for b in p.get("blocks", []) or []:
                    bid = b.get("blockId") if isinstance(b, dict) else str(b)
                    b_doc = blocks_by_id.get(bid, {})
                    blocks_for_p.append(sanitize_block_doc(b_doc) if b_doc else {"_id": bid})
                    q_list = b_doc.get("questions", []) or []
                    total_questions += len(q_list)

                enriched_passages.append(
                    {
                        "passageId": pid,
                        "passageNumber": p_num,
                        "questionRange": p.get("questionRange") or {},
                        "passage": p_doc or None,
                        "blocks": blocks_for_p,
                    }
                )

            result.append(
                {
                    "_id": str(t["_id"]),
                    "title": t.get("title", str(t["_id"])),
                    "testNumber": t.get("testNumber"),
                    "status": t.get("status", "published"),
                    "passagesCount": len(passages_refs),
                    "totalQuestions": total_questions
                    if total_questions > 0
                    else t.get("totalQuestions", 40),
                    "passages": enriched_passages,
                    "progressStatus": "available",
                    "accessStatus": "unlocked",
                    "progression": {"status": "available", "accessStatus": "unlocked"},
                    "createdAt": format_iso_datetime(t.get("createdAt")),
                    "updatedAt": format_iso_datetime(t.get("updatedAt")),
                }
            )
        return result

    async def get_reading_test(
        self,
        test_id: str,
        status: str | None = None,
    ) -> dict[str, Any] | None:
        collection = self.db["reading_tests"]
        query: dict[str, Any] = {"_id": test_id}
        if status and status != "all":
            query["status"] = status

        test = await collection.find_one(query)
        if not test:
            return None

        passages_refs = test.get("passages", []) or []
        passage_ids = [
            p.get("passageId") for p in passages_refs if isinstance(p, dict) and p.get("passageId")
        ]
        block_ids: list[str] = []
        for p in passages_refs:
            if isinstance(p, dict):
                for b in p.get("blocks", []) or []:
                    bid = b.get("blockId") if isinstance(b, dict) else str(b)
                    if bid:
                        block_ids.append(bid)

        passages_col = self.db["reading_passages"]
        passages_by_id = {}
        if passage_ids:
            async for p_doc in passages_col.find({"_id": {"$in": passage_ids}}):
                passages_by_id[p_doc["_id"]] = p_doc

        blocks_col = self.db["reading_blocks"]
        blocks_by_id = {}
        if block_ids:
            async for b_doc in blocks_col.find({"_id": {"$in": block_ids}}):
                blocks_by_id[b_doc["_id"]] = b_doc

        enriched_passages = []
        total_questions = 0
        for idx, p in enumerate(passages_refs, start=1):
            if not isinstance(p, dict):
                continue
            pid = p.get("passageId")
            p_doc = passages_by_id.get(pid, {})
            p_num = p.get("passageNumber") or idx
            blocks_for_p = []
            for b in p.get("blocks", []) or []:
                bid = b.get("blockId") if isinstance(b, dict) else str(b)
                b_doc = blocks_by_id.get(bid, {})
                blocks_for_p.append(sanitize_block_doc(b_doc) if b_doc else {"_id": bid})
                q_list = b_doc.get("questions", []) or []
                total_questions += len(q_list)

            enriched_passages.append(
                {
                    "passageId": pid,
                    "passageNumber": p_num,
                    "questionRange": p.get("questionRange") or {},
                    "passage": p_doc or None,
                    "blocks": blocks_for_p,
                }
            )

        return {
            "_id": str(test["_id"]),
            "title": test.get("title", str(test["_id"])),
            "testNumber": test.get("testNumber"),
            "status": test.get("status", "published"),
            "passagesCount": len(passages_refs),
            "totalQuestions": total_questions
            if total_questions > 0
            else test.get("totalQuestions", 40),
            "passages": enriched_passages,
            "progressStatus": "available",
            "accessStatus": "unlocked",
            "progression": {"status": "available", "accessStatus": "unlocked"},
            "createdAt": format_iso_datetime(test.get("createdAt")),
            "updatedAt": format_iso_datetime(test.get("updatedAt")),
        }

    async def list_reading_passages_with_blocks(
        self,
        test_id: str | None = None,
        passage_id: str | None = None,
        status: str | None = "published",
    ) -> list[dict[str, Any]]:
        passages_col = self.db["reading_passages"]
        blocks_col = self.db["reading_blocks"]

        if test_id:
            reading_test = await self.get_reading_test(test_id, status)
            if not reading_test:
                return []
            passages = reading_test.get("passages", [])
            if passage_id:
                passages = [p for p in passages if str(p.get("passageId")) == passage_id]
            return passages

        query: dict[str, Any] = {}
        if status and status != "all":
            query["status"] = status
        if passage_id:
            query["_id"] = passage_id

        passages_cursor = passages_col.find(query).sort([("passageNumber", 1), ("_id", 1)])
        passages = [p async for p in passages_cursor]

        passage_ids = [str(p["_id"]) for p in passages]
        blocks_by_pid: dict[str, list[dict[str, Any]]] = {}
        if passage_ids:
            blocks_query: dict[str, Any] = {"passageId": {"$in": passage_ids}}
            if status and status != "all":
                blocks_query["status"] = status
            blocks_cursor = blocks_col.find(blocks_query)
            async for b in blocks_cursor:
                pid = b.get("passageId")
                if pid:
                    blocks_by_pid.setdefault(pid, []).append(sanitize_block_doc(b))

        result = []
        for p in passages:
            pid = str(p["_id"])
            p_blocks = blocks_by_pid.get(pid, [])
            result.append(
                {
                    "passageId": pid,
                    "passageNumber": p.get("passageNumber"),
                    "questionRange": p.get("questionRange") or {},
                    "passage": p,
                    "blocks": p_blocks,
                    "progressStatus": "available",
                    "accessStatus": "unlocked",
                    "progression": {"status": "available", "accessStatus": "unlocked"},
                }
            )
        return result

    async def list_reading_practice_groups(
        self,
        question_families: list[str],
        block_types: list[str],
        status: str | None = "published",
    ) -> list[dict[str, Any]]:
        blocks_col = self.db["reading_blocks"]
        passages_col = self.db["reading_passages"]

        blocks_query: dict[str, Any] = {}
        if status and status != "all":
            blocks_query["status"] = status
        if question_families:
            blocks_query["questionFamily"] = {"$in": question_families}
        if block_types:
            blocks_query["blockType"] = {"$in": block_types}

        matched_blocks = [b async for b in blocks_col.find(blocks_query)]
        p_ids = list({b.get("passageId") for b in matched_blocks if b.get("passageId")})

        passages_by_id = {}
        if p_ids:
            async for p in passages_col.find({"_id": {"$in": p_ids}}):
                passages_by_id[p["_id"]] = p

        groups_by_pid: dict[str, dict[str, Any]] = {}
        for b in matched_blocks:
            pid = b.get("passageId")
            if not pid or pid not in passages_by_id:
                continue
            if pid not in groups_by_pid:
                p_doc = passages_by_id[pid]
                groups_by_pid[pid] = {
                    "passageId": pid,
                    "passageNumber": p_doc.get("passageNumber"),
                    "passage": p_doc,
                    "blocks": [],
                    "progressStatus": "available",
                    "accessStatus": "unlocked",
                    "progression": {"status": "available", "accessStatus": "unlocked"},
                }
            groups_by_pid[pid]["blocks"].append(sanitize_block_doc(b))

        return list(groups_by_pid.values())
