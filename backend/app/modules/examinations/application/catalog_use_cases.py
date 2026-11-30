import math
from typing import Any

from app.modules.examinations.infrastructure.catalog_repository import PyMongoCatalogRepository


class ListListeningTestsUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(
        self,
        status: str | None = "published",
        page: int = 1,
        limit: int = 10,
    ) -> dict[str, Any]:
        tests, total = await self.repo.list_listening_tests(status=status, page=page, limit=limit)
        total_pages = 1 if total == 0 else math.ceil(total / limit)
        return {
            "count": len(tests),
            "pagination": {
                "total": total,
                "page": page,
                "limit": limit,
                "totalPages": total_pages,
                "hasPrevPage": page > 1,
                "hasNextPage": page < total_pages,
            },
            "tests": tests,
        }


class GetListeningTestDetailUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(self, test_id: str, status: str | None = None) -> dict[str, Any] | None:
        test = await self.repo.get_listening_test(test_id, status=status)
        if not test:
            return None
        return {
            "test": test,
            "sourceCollection": {
                "listeningTests": "listening_tests",
                "listeningBlocks": "listening_blocks",
                "listeningAudios": "listening_audios",
            },
        }


class ListListeningPartGroupsUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(self, status: str | None = "published") -> dict[str, Any]:
        groups = await self.repo.list_listening_part_groups(status=status)
        return {
            "count": len(groups),
            "filters": {
                "status": status or None,
            },
            "groups": groups,
            "sourceCollection": {
                "listeningTests": "listening_tests",
                "listeningBlocks": "listening_blocks",
                "listeningAudios": "listening_audios",
            },
        }


class ListListeningBlocksUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(
        self,
        question_family: str | None = None,
        block_type: str | None = None,
        page: int = 1,
        limit: int = 10,
    ) -> dict[str, Any]:
        blocks, total = await self.repo.list_listening_blocks(
            question_family=question_family,
            block_type=block_type,
            page=page,
            limit=limit,
        )
        total_pages = 1 if total == 0 else math.ceil(total / limit)
        return {
            "count": len(blocks),
            "pagination": {
                "total": total,
                "page": page,
                "limit": limit,
                "totalPages": total_pages,
                "hasPrevPage": page > 1,
                "hasNextPage": page < total_pages,
            },
            "filters": {
                "questionFamily": question_family or None,
                "blockType": block_type or None,
            },
            "blocks": blocks,
            "sourceCollection": "listening_blocks",
        }


class ListListeningPracticeBlocksUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(
        self,
        block_types: list[str],
        page: int = 1,
        limit: int = 10,
    ) -> dict[str, Any]:
        blocks, total = await self.repo.list_listening_practice_blocks(
            block_types=block_types,
            page=page,
            limit=limit,
        )
        total_pages = 1 if total == 0 else math.ceil(total / limit)
        return {
            "count": len(blocks),
            "pagination": {
                "total": total,
                "page": page,
                "limit": limit,
                "totalPages": total_pages,
                "hasPrevPage": page > 1,
                "hasNextPage": page < total_pages,
            },
            "filters": {
                "blockTypes": block_types,
            },
            "blocks": blocks,
            "sourceCollection": "listening_blocks",
        }


class ListListeningFamiliesUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(self, block_type: str | None = None) -> dict[str, Any]:
        families = await self.repo.list_listening_families(block_type=block_type)
        return {
            "count": len(families),
            "families": families,
            "sourceCollection": "listening_blocks",
        }


class GetListeningBlockDetailUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(self, block_id: str) -> dict[str, Any] | None:
        return await self.repo.get_listening_block(block_id)


class ListReadingTestsUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(self, status: str | None = "published") -> dict[str, Any]:
        tests = await self.repo.list_reading_tests(status=status)
        return {
            "count": len(tests),
            "filters": {
                "status": status or "all",
            },
            "tests": tests,
            "sourceCollections": {
                "tests": "reading_tests",
                "passages": "reading_passages",
                "blocks": "reading_blocks",
            },
        }


class GetReadingTestDetailUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(self, test_id: str, status: str | None = None) -> dict[str, Any] | None:
        test = await self.repo.get_reading_test(test_id, status=status)
        if not test:
            return None
        return {
            "test": test,
            "filters": {
                "status": status or "all",
            },
            "sourceCollections": {
                "tests": "reading_tests",
                "passages": "reading_passages",
                "blocks": "reading_blocks",
            },
        }


class ListReadingPassagesWithBlocksUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(
        self,
        test_id: str | None = None,
        passage_id: str | None = None,
        status: str | None = "published",
    ) -> dict[str, Any]:
        passages = await self.repo.list_reading_passages_with_blocks(
            test_id=test_id,
            passage_id=passage_id,
            status=status,
        )
        return {
            "count": len(passages),
            "filters": {
                "status": status or "all",
                "testId": test_id,
                "passageId": passage_id,
            },
            "passages": passages,
            "sourceCollections": {
                "tests": "reading_tests",
                "passages": "reading_passages",
                "blocks": "reading_blocks",
            },
        }


class ListReadingPracticeGroupsUseCase:
    def __init__(self, repo: PyMongoCatalogRepository):
        self.repo = repo

    async def execute(
        self,
        question_families: list[str],
        block_types: list[str],
        status: str | None = "published",
    ) -> dict[str, Any]:
        groups = await self.repo.list_reading_practice_groups(
            question_families=question_families,
            block_types=block_types,
            status=status,
        )
        return {
            "count": len(groups),
            "filters": {
                "status": status or "all",
                "questionFamilies": question_families,
                "blockTypes": block_types,
            },
            "groups": groups,
            "sourceCollections": {
                "tests": "reading_tests",
                "passages": "reading_passages",
                "blocks": "reading_blocks",
            },
        }
