from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.examinations.application.interfaces import IContentRepository
from app.modules.examinations.domain.entities import (
    QuestionSnapshotItem,
    SectionType,
)
from app.modules.examinations.domain.exceptions import TestNotFoundException


class PyMongoContentRepository(IContentRepository):
    def __init__(self, db: AsyncDatabase):
        self.db = db

    async def get_test_snapshot(
        self, test_id: str, section: SectionType
    ) -> tuple[str, list[QuestionSnapshotItem], int]:
        if section == SectionType.LISTENING:
            return await self._get_listening_snapshot(test_id)
        elif section == SectionType.READING:
            return await self._get_reading_snapshot(test_id)
        else:
            raise TestNotFoundException(test_id)

    async def _get_listening_snapshot(
        self, test_id: str
    ) -> tuple[str, list[QuestionSnapshotItem], int]:
        tests_col = self.db["listening_tests"]
        blocks_col = self.db["listening_blocks"]

        test_doc = await tests_col.find_one({"_id": test_id})
        if test_doc:
            title = test_doc.get("title") or test_id
            parts = test_doc.get("parts", [])
            block_ids = []
            for part in parts:
                for b in part.get("blocks", []):
                    bid = b.get("blockId")
                    if bid:
                        block_ids.append(bid)

            # Fetch blocks
            blocks_cursor = blocks_col.find({"_id": {"$in": block_ids}})
            blocks_by_id: dict[str, dict[str, Any]] = {}
            async for b_doc in blocks_cursor:
                blocks_by_id[b_doc["_id"]] = b_doc

            snapshot_items: list[QuestionSnapshotItem] = []
            q_num_fallback = 1

            for part in parts:
                p_num = part.get("partNumber")
                for b_ref in part.get("blocks", []):
                    b_id = b_ref.get("blockId")
                    b_doc = blocks_by_id.get(b_id, {})
                    b_type = b_doc.get("blockType") or b_doc.get("type", "")
                    q_family = b_doc.get("questionFamily", "")
                    instr = b_doc.get("instruction")
                    instr_text = (
                        instr.get("text")
                        if isinstance(instr, dict)
                        else (str(instr) if instr else None)
                    )
                    max_words = instr.get("maxWords") if isinstance(instr, dict) else None
                    disp = b_doc.get("display")
                    disp_title = disp.get("title") if isinstance(disp, dict) else None

                    for q in b_doc.get("questions", []):
                        q_id = q.get("id") or f"q{q.get('number', q_num_fallback)}"
                        q_number = q.get("number", q_num_fallback)
                        raw_answers = q.get("answer", [])
                        if isinstance(raw_answers, str):
                            answers = [raw_answers]
                        elif isinstance(raw_answers, list):
                            answers = [str(a) for a in raw_answers]
                        else:
                            answers = []

                        options = q.get("options") or b_doc.get("options", [])

                        snapshot_items.append(
                            QuestionSnapshotItem(
                                question_id=q_id,
                                question_number=q_number,
                                block_id=b_id,
                                part_number=p_num,
                                block_type=b_type,
                                question_family=q_family,
                                instruction=instr_text,
                                max_words=max_words,
                                display_title=disp_title,
                                options=options,
                                accepted_answers=answers,
                            )
                        )
                        q_num_fallback += 1

            return title, snapshot_items, 1800

        # Check if test_id is a single listening_block
        single_block = await blocks_col.find_one({"_id": test_id})
        if single_block:
            disp = single_block.get("display")
            title = disp.get("title") if isinstance(disp, dict) else test_id
            b_type = single_block.get("blockType") or single_block.get("type", "")
            q_family = single_block.get("questionFamily", "")
            instr = single_block.get("instruction")
            instr_text = (
                instr.get("text") if isinstance(instr, dict) else (str(instr) if instr else None)
            )
            max_words = instr.get("maxWords") if isinstance(instr, dict) else None

            snapshot_items = []
            for idx, q in enumerate(single_block.get("questions", []), start=1):
                q_id = q.get("id") or f"q{q.get('number', idx)}"
                q_number = q.get("number", idx)
                raw_answers = q.get("answer", [])
                if isinstance(raw_answers, str):
                    answers = [raw_answers]
                elif isinstance(raw_answers, list):
                    answers = [str(a) for a in raw_answers]
                else:
                    answers = []

                options = q.get("options") or single_block.get("options", [])
                snapshot_items.append(
                    QuestionSnapshotItem(
                        question_id=q_id,
                        question_number=q_number,
                        block_id=test_id,
                        part_number=1,
                        block_type=b_type,
                        question_family=q_family,
                        instruction=instr_text,
                        max_words=max_words,
                        display_title=title,
                        options=options,
                        accepted_answers=answers,
                    )
                )
            return title, snapshot_items, 600

        raise TestNotFoundException(test_id)

    async def _get_reading_snapshot(
        self, test_id: str
    ) -> tuple[str, list[QuestionSnapshotItem], int]:
        reading_tests_col = self.db["reading_tests"]
        reading_passages_col = self.db["reading_passages"]
        reading_blocks_col = self.db["reading_blocks"]

        test_doc = await reading_tests_col.find_one({"_id": test_id})
        if test_doc:
            title = test_doc.get("title") or test_id
            passages_refs = test_doc.get("passages", [])

            # Check if this test document has embedded questions (simplified/legacy format fallback)
            has_embedded_questions = any(
                isinstance(p, dict) and bool(p.get("questions")) for p in passages_refs
            )

            if has_embedded_questions:
                # Embedded format fallback
                snapshot_items: list[QuestionSnapshotItem] = []
                q_idx = 1
                for p in passages_refs:
                    p_num = p.get("passageNumber", 1)
                    for q in p.get("questions", []):
                        q_id = q.get("id") or f"q{q_idx}"
                        q_num = q.get("number", q_idx)
                        raw_answers = (
                            q.get("acceptedAnswers") or q.get("answer") or q.get("answers", [])
                        )
                        answers = (
                            [str(a) for a in raw_answers]
                            if isinstance(raw_answers, list)
                            else [str(raw_answers)]
                        )
                        snapshot_items.append(
                            QuestionSnapshotItem(
                                question_id=q_id,
                                question_number=q_num,
                                block_id=f"{test_id}_p{p_num}",
                                part_number=p_num,
                                block_type=q.get("type", "gap_fill"),
                                question_family=q.get("family", "gap_fill"),
                                instruction=q.get("instruction"),
                                max_words=q.get("maxWords"),
                                display_title=p.get("title"),
                                options=q.get("options", []),
                                accepted_answers=answers,
                            )
                        )
                        q_idx += 1
                return title, snapshot_items, 3600

            # Multi-collection model: reading_tests -> reading_passages & reading_blocks
            passage_ids = [
                p.get("passageId")
                for p in passages_refs
                if isinstance(p, dict) and p.get("passageId")
            ]
            all_block_ids: list[str] = []
            for p in passages_refs:
                if isinstance(p, dict):
                    for b in p.get("blocks", []):
                        bid = b.get("blockId") if isinstance(b, dict) else str(b)
                        if bid:
                            all_block_ids.append(bid)

            # Hydrate passages
            passages_by_id: dict[str, dict[str, Any]] = {}
            if passage_ids:
                async for p_doc in reading_passages_col.find({"_id": {"$in": passage_ids}}):
                    passages_by_id[p_doc["_id"]] = p_doc

            # Hydrate blocks
            blocks_by_id: dict[str, dict[str, Any]] = {}
            if all_block_ids:
                async for b_doc in reading_blocks_col.find({"_id": {"$in": all_block_ids}}):
                    blocks_by_id[b_doc["_id"]] = b_doc

            # Sort passages by passageNumber
            sorted_passages = sorted(
                passages_refs,
                key=lambda p: (
                    p.get("passageNumber", 0)
                    if isinstance(p, dict) and p.get("passageNumber")
                    else 0
                ),
            )

            snapshot_items: list[QuestionSnapshotItem] = []
            fallback_q_num = 1

            for p_entry in sorted_passages:
                if not isinstance(p_entry, dict):
                    continue
                p_id = p_entry.get("passageId")
                p_num = p_entry.get("passageNumber") or fallback_q_num
                p_doc = passages_by_id.get(p_id, {})
                passage_title = p_doc.get("title") or p_entry.get("title") or f"Passage {p_num}"

                # Sort blocks by order field if present
                blocks_refs = p_entry.get("blocks", [])
                sorted_blocks = sorted(
                    blocks_refs,
                    key=lambda b: (
                        b.get("order", 0)
                        if isinstance(b, dict) and b.get("order") is not None
                        else 0
                    ),
                )

                for b_entry in sorted_blocks:
                    b_id = b_entry.get("blockId") if isinstance(b_entry, dict) else str(b_entry)
                    b_doc = blocks_by_id.get(b_id)
                    if not b_doc:
                        continue

                    b_type = b_doc.get("blockType") or b_doc.get("type", "")
                    q_family = b_doc.get("questionFamily", "")
                    instr = b_doc.get("instruction")
                    instr_text = (
                        instr.get("text")
                        if isinstance(instr, dict)
                        else (str(instr) if instr else None)
                    )
                    max_words = instr.get("maxWords") if isinstance(instr, dict) else None
                    disp = b_doc.get("display")
                    disp_title = (
                        disp.get("title")
                        if isinstance(disp, dict) and disp.get("title")
                        else passage_title
                    )

                    # Questions in block
                    for q in b_doc.get("questions", []):
                        q_id = q.get("id") or f"q{q.get('number', fallback_q_num)}"
                        q_number = q.get("number", fallback_q_num)
                        raw_answers = q.get("answers") or q.get("answer") or []
                        if isinstance(raw_answers, str):
                            answers = [raw_answers]
                        elif isinstance(raw_answers, list):
                            answers = [str(a) for a in raw_answers]
                        else:
                            answers = []

                        options = q.get("options") or b_doc.get("options") or []
                        if not options and isinstance(disp, dict):
                            options = disp.get("headingOptions") or disp.get("options") or []

                        snapshot_items.append(
                            QuestionSnapshotItem(
                                question_id=q_id,
                                question_number=q_number,
                                block_id=b_id,
                                part_number=p_num,
                                block_type=b_type,
                                question_family=q_family,
                                instruction=instr_text,
                                max_words=max_words,
                                display_title=disp_title,
                                options=options,
                                accepted_answers=answers,
                            )
                        )
                        fallback_q_num += 1

            if not snapshot_items:
                raise ValueError(f"Reading test '{test_id}' has no valid question blocks.")

            return title, snapshot_items, 3600

        # Also support single reading_block practice if test_id matches a reading block
        single_block = await reading_blocks_col.find_one({"_id": test_id})
        if single_block:
            disp = single_block.get("display")
            title = disp.get("title") if isinstance(disp, dict) else test_id
            b_type = single_block.get("blockType") or single_block.get("type", "")
            q_family = single_block.get("questionFamily", "")
            instr = single_block.get("instruction")
            instr_text = (
                instr.get("text") if isinstance(instr, dict) else (str(instr) if instr else None)
            )
            max_words = instr.get("maxWords") if isinstance(instr, dict) else None

            snapshot_items = []
            for idx, q in enumerate(single_block.get("questions", []), start=1):
                q_id = q.get("id") or f"q{q.get('number', idx)}"
                q_number = q.get("number", idx)
                raw_answers = q.get("answers") or q.get("answer") or []
                if isinstance(raw_answers, str):
                    answers = [raw_answers]
                elif isinstance(raw_answers, list):
                    answers = [str(a) for a in raw_answers]
                else:
                    answers = []

                options = q.get("options") or single_block.get("options", [])
                snapshot_items.append(
                    QuestionSnapshotItem(
                        question_id=q_id,
                        question_number=q_number,
                        block_id=test_id,
                        part_number=1,
                        block_type=b_type,
                        question_family=q_family,
                        instruction=instr_text,
                        max_words=max_words,
                        display_title=title,
                        options=options,
                        accepted_answers=answers,
                    )
                )
            return title, snapshot_items, 1200

        raise TestNotFoundException(test_id)
