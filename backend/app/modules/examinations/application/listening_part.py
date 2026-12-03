import asyncio
import math
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from app.modules.assignments.public import AdditionalTaskCompletionDTO, practice_statuses
from app.modules.examinations.application.catalog_dtos import (
    ListeningPartBlockDTO,
    ListeningPartDetailDTO,
    ListeningPartProgressDTO,
    ListeningPartResponseDTO,
    ListeningPartSourcesDTO,
    ListeningPartTestDTO,
)
from app.modules.examinations.domain.sanitization import sanitize_question_dict
from app.modules.examinations.infrastructure.catalog_repository import (
    PyMongoCatalogRepository,
    parse_block_question_range,
)


class InvalidListeningPart(ValueError):
    pass


class ListeningPartNotFound(LookupError):
    pass


def _object(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _items(value: Any) -> list[dict[str, Any]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _number(item: dict[str, Any], key: str) -> float | None:
    if key not in item:
        return None
    try:
        value = float(item[key] or 0)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def _part_number(value: Any) -> int | None:
    match = re.match(r"^([+-]?)([0-9]+)", str(value or "").strip())
    if not match or match[1] == "-":
        return None
    digits = match[2].lstrip("0")
    if not digits or len(digits) > 309 or not math.isfinite(float(digits)):
        return None
    return int(digits)


def _timestamp(value: Any) -> float:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return 0.0
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=UTC)).timestamp()
    return 0.0


def _published_sequence(tests: list[dict[str, Any]]) -> list[str]:
    ordered = sorted(
        tests, key=lambda doc: (_timestamp(doc.get("createdAt")), str(doc["_id"]).casefold())
    )
    refs = []
    for test in ordered:
        test_id = str(test["_id"]).strip()[:200]
        if test_id:
            numbers = {
                number
                for part in _items(test.get("parts"))
                if (number := _part_number(part.get("partNumber"))) is not None
            }
            refs.extend(f"{test_id}::part:{number}" for number in sorted(numbers))
    return list(dict.fromkeys(refs))


def _question_range(part: dict[str, Any], blocks: list[ListeningPartBlockDTO]) -> dict[str, float]:
    explicit = _object(part.get("questionRange"))
    start, end = _number(explicit, "start"), _number(explicit, "end")
    if start is not None and end is not None and start <= end:
        return {"start": start, "end": end}
    ranges = [block.question_range for block in blocks if block.question_range]
    if ranges:
        return {
            "start": min(item["start"] for item in ranges),
            "end": max(item["end"] for item in ranges),
        }
    return {}


def _enriched_blocks(
    references: list[tuple[str, str, float | None]],
    metadata: dict[str, dict[str, Any]],
    audio_ids: set[str],
) -> list[ListeningPartBlockDTO]:
    blocks = []
    for block_id, audio_ref, order in references:
        block = metadata.get(block_id, {})
        blocks.append(
            ListeningPartBlockDTO(
                block_id=block_id,
                audio_id=audio_ref,
                audio_ref=audio_ref,
                order=order,
                question_range=parse_block_question_range(block_id),
                has_audio=audio_ref in audio_ids,
                block_type=str(block.get("blockType") or ""),
                question_family=str(block.get("questionFamily") or ""),
                display_title=str(_object(block.get("display")).get("title") or ""),
                instruction=sanitize_question_dict(_object(block.get("instruction"))),
                questions_count=block.get("questionsCount", 0),
            )
        )
    blocks.sort(
        key=lambda block: (
            block.order if block.order is not None else math.inf,
            block.question_range.get("start", math.inf),
            block.question_range.get("end", math.inf),
            block.block_id.casefold(),
        )
    )
    return blocks


class GetListeningPart:
    def __init__(
        self,
        repository: PyMongoCatalogRepository,
        get_completions: Callable[
            [str, list[str]],
            Awaitable[
                tuple[
                    dict[str, AdditionalTaskCompletionDTO], dict[str, AdditionalTaskCompletionDTO]
                ]
            ],
        ],
    ):
        self.repository = repository
        self.get_completions = get_completions

    async def execute(
        self, test_id: str, part_number: str, status: str | None, student_id: str | None
    ) -> ListeningPartResponseDTO:
        number = _part_number(part_number)
        if number is None:
            raise InvalidListeningPart("Part number must be a positive number.")
        test_id = test_id.strip()
        test = await self.repository.get_listening_test_parts(test_id, (status or "").strip())
        if test is None:
            raise ListeningPartNotFound(f"Listening test '{test_id}' not found.")
        parts = [
            item for item in _items(test.get("parts")) if _number(item, "partNumber") == number
        ]
        if not parts:
            raise ListeningPartNotFound(
                f"Part {number} was not found for listening test '{test_id}'."
            )
        collection, published = await asyncio.gather(
            self.repository.resolve_listening_blocks_collection(),
            self.repository.list_published_listening_part_numbers(),
        )
        valid_references = []
        for part in parts:
            references = []
            for reference in _items(part.get("blocks")):
                block_id = str(reference.get("blockId") or "").strip()
                if block_id.startswith(f"{test_id}_"):
                    audio_ref = str(reference.get("audioRef") or block_id).strip() or block_id
                    references.append((block_id, audio_ref, _number(reference, "order")))
            valid_references.append(references)
        metadata, audio_ids = await asyncio.gather(
            self.repository.get_listening_part_block_metadata(
                collection, {block_id for rows in valid_references for block_id, _, _ in rows}
            ),
            self.repository.get_existing_listening_audio_ids(
                {audio_ref for rows in valid_references for _, audio_ref, _ in rows}
            ),
        )
        candidates = []
        for part, references in zip(parts, valid_references, strict=True):
            blocks = _enriched_blocks(references, metadata, audio_ids)
            candidates.append((_question_range(part, blocks), blocks))
        question_range, blocks = min(candidates, key=lambda entry: entry[0].get("start", 0))
        test_title = str(test.get("title") or test_id)
        task_ref = f"{test_id}::part:{number}"
        sequence = _published_sequence(published)
        previous: list[str] = []
        if task_ref in sequence:
            previous = sequence[: sequence.index(task_ref) + 1]
        attempts, completions = (
            await self.get_completions(student_id, previous)
            if student_id and previous
            else ({}, {})
        )
        progress_status = (
            practice_statuses(previous, completions).get(task_ref, "locked")
            if student_id
            else "locked"
        )
        completed = completions.get(task_ref) if progress_status == "completed" else None
        available = progress_status == "available"
        access_status = "locked" if progress_status == "locked" else "unlocked"
        latest_attempt = attempts.get(task_ref)
        latest_number = (
            latest_attempt.attempt_number
            if latest_attempt
            else 0
            if student_id and previous
            else None
        )
        return ListeningPartResponseDTO(
            test=ListeningPartTestDTO(
                id=test_id,
                title=test_title,
                module=str(test.get("module") or ""),
                status=str(test.get("status") or ""),
            ),
            part=ListeningPartDetailDTO(
                part_number=number,
                question_range=question_range,
                blocks=blocks,
                task_id=f"{test_id}::{number}",
                test_id=test_id,
                test_title=test_title,
                blocks_count=len(blocks),
                task_ref_id=task_ref,
                progress_status=progress_status,
                access_status=access_status,
                progression=ListeningPartProgressDTO(
                    status=progress_status,
                    access_status=access_status,
                    sequence_order=max(1, len(previous)),
                    is_locked=access_status == "locked",
                    is_available=available,
                    is_completed=completed is not None,
                    completed_at=completed.completed_at if completed else None,
                    latest_attempt_number=latest_number,
                ),
            ),
            source_collection=ListeningPartSourcesDTO(listening_blocks=collection),
        )
