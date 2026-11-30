import ast
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

from httpx import AsyncClient
from pymongo.errors import PyMongoError
import pytest

from app.infrastructure.database import db_manager
from app.modules.classrooms.public import (
    ClassroomArchivedException,
    ClassroomDTO,
    ClassroomNotFoundException,
    ClassroomService,
    IClassroomService,
    UnauthorizedClassroomAccessException,
)


class ModularBoundaryVisitor(ast.NodeVisitor):
    """AST visitor that detects architectural violations in modular monolith dependencies.

    Enforces that modules in `app.modules.<module>` can only be imported across module
    boundaries via their explicitly public contract: `app.modules.<module>.public`.

    Detects:
      - Absolute cross-module imports (`import app.modules.X...`, `from app.modules.X... import ...`).
      - Relative cross-module imports (`from ..other_module import ...`).
      - Aliased and multiline imports.
      - Multiple imported names on a single line or split across lines.
      - Nested imports inside functions, classes, and conditional blocks.
      - Imports inside `if TYPE_CHECKING:` blocks.
      - Statically identifiable `importlib.import_module("...")` and `__import__("...")` calls.

    Allowed:
      - Same-module imports (private internal cohesion).
      - Standard library and third-party dependencies.
      - Framework / core / infrastructure imports outside `app.modules`.
      - Cross-module imports targeting `app.modules.<target>.public`.
    """

    def __init__(self, file_path: Path, modules_dir: Path, module_names: set[str]):
        self.file_path = file_path
        self.modules_dir = modules_dir
        self.module_names = module_names
        self.violations: list[dict[str, Any]] = []

        try:
            rel_to_modules = file_path.relative_to(modules_dir)
            self.source_module = rel_to_modules.parts[0]
        except Exception:
            self.source_module = ""

        # Build pkg_parts relative to app directory (e.g. ['app', 'modules', 'assignments', 'application'])
        try:
            rel_from_backend = file_path.relative_to(modules_dir.parent.parent)
            self.pkg_parts = list(rel_from_backend.parts[:-1])
        except Exception:
            self.pkg_parts = []

    def _check_target(self, full_import_path: str, lineno: int, raw_repr: str):
        if not full_import_path.startswith("app.modules."):
            return

        sub = full_import_path[len("app.modules."):]
        parts = sub.split(".")
        target_mod = parts[0]

        if target_mod not in self.module_names:
            return

        # Self-imports within the same module are private and allowed
        if target_mod == self.source_module:
            return

        # Cross-module imports MUST target .public
        if len(parts) >= 2 and parts[1] == "public":
            return

        # Otherwise it is a boundary violation
        self.violations.append({
            "file": str(self.file_path),
            "line": lineno,
            "source_mod": self.source_module,
            "target_mod": target_mod,
            "import_path": full_import_path,
            "repr": raw_repr,
        })

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            self._check_target(alias.name, node.lineno, f"import {alias.name}")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        if node.level == 0:
            base = node.module or ""
        else:
            # Resolve relative import according to PEP 328
            pop_count = node.level - 1
            if pop_count > len(self.pkg_parts):
                base_parts = []
            elif pop_count == 0:
                base_parts = self.pkg_parts
            else:
                base_parts = self.pkg_parts[:-pop_count]

            if node.module:
                base = ".".join(base_parts) + "." + node.module if base_parts else node.module
            else:
                base = ".".join(base_parts)

        for alias in node.names:
            if base:
                full_path = f"{base}.{alias.name}"
                if base.startswith("app.modules."):
                    sub = base[len("app.modules."):].split(".")
                    if len(sub) == 1 and sub[0] in self.module_names:
                        # e.g. from app.modules.<target> import <alias>
                        if alias.name != "public":
                            self._check_target(
                                f"{base}.{alias.name}",
                                node.lineno,
                                f"from {base} import {alias.name}",
                            )
                            continue
                self._check_target(
                    base if (base.endswith(".public") or len(base.split(".")) > 3) else full_path,
                    node.lineno,
                    f"from {base} import {alias.name}",
                )
            else:
                self._check_target(alias.name, node.lineno, f"from . import {alias.name}")

        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        is_dynamic_import = False
        if isinstance(node.func, ast.Attribute) and node.func.attr == "import_module":
            if isinstance(node.func.value, ast.Name) and node.func.value.id == "importlib":
                is_dynamic_import = True
        elif isinstance(node.func, ast.Name) and node.func.id == "__import__":
            is_dynamic_import = True

        if is_dynamic_import and node.args:
            first_arg = node.args[0]
            # Statically resolve string literal arguments
            if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
                self._check_target(
                    first_arg.value, node.lineno, f"dynamic import of {first_arg.value}"
                )

        self.generic_visit(node)


def test_no_cross_module_private_imports_ast():
    """Verify via Python AST that no module in backend/app/modules imports private internals of another module.

    All cross-module imports must strictly point to app.modules.<target_module>.public.
    """
    modules_dir = Path(__file__).parent.parent / "app" / "modules"
    assert modules_dir.is_dir(), f"Modules directory not found at {modules_dir}"

    module_names = {
        d.name for d in modules_dir.iterdir() if d.is_dir() and not d.name.startswith("__")
    }
    assert len(module_names) >= 10, f"Expected at least 10 modules, found {len(module_names)}"

    violations = []
    scanned_file_count = 0

    for mod_name in sorted(module_names):
        mod_path = modules_dir / mod_name
        for py_file in mod_path.rglob("*.py"):
            scanned_file_count += 1
            with open(py_file, "r", encoding="utf-8") as fh:
                code = fh.read()
            tree = ast.parse(code, filename=str(py_file))
            visitor = ModularBoundaryVisitor(py_file, modules_dir, module_names)
            visitor.visit(tree)
            for v in visitor.violations:
                rel_path = py_file.relative_to(modules_dir.parent.parent)
                violations.append(
                    f"{rel_path}:{v['line']} [{v['source_mod']} -> {v['target_mod']}] {v['repr']}"
                )

    assert scanned_file_count > 0, "No Python files were scanned!"
    assert not violations, (
        f"Found {len(violations)} forbidden cross-module private import(s) in {scanned_file_count} files:\n"
        + "\n".join(violations)
    )


def test_ast_scanner_positive_and_negative_cases():
    """Verify that the AST scanner accurately distinguishes valid public imports from forbidden private patterns."""
    modules_dir = Path(__file__).parent.parent / "app" / "modules"
    module_names = {
        "assignments", "classrooms", "enrollment", "examinations", "identity",
        "organizations", "profiles", "study_activity", "system", "writing",
    }

    test_matrix = [
        # (case_name, file_rel, code_snippet, should_fail)
        # Negative Cases: Must be flagged as violations
        ("neg_absolute_private", "assignments/application/foo.py", "from app.modules.classrooms.domain.entities import Classroom", True),
        ("neg_absolute_root_private", "assignments/application/foo.py", "from app.modules.classrooms import domain", True),
        ("neg_relative_cross_module", "assignments/application/foo.py", "from ...classrooms.domain.entities import Classroom", True),
        ("neg_relative_cross_module_root", "assignments/application/foo.py", "from ...classrooms import domain", True),
        ("neg_aliased", "assignments/application/foo.py", "from app.modules.classrooms.domain.entities import Classroom as C", True),
        ("neg_multiline", "assignments/application/foo.py", "from app.modules.classrooms.domain.entities import (\n    Classroom,\n    ClassroomStatus\n)", True),
        ("neg_multiple_names", "assignments/application/foo.py", "from app.modules.classrooms.domain.entities import Classroom, ClassroomStatus", True),
        ("neg_nested_func", "assignments/application/foo.py", "def foo():\n    from app.modules.classrooms.domain.entities import Classroom", True),
        ("neg_nested_class", "assignments/application/foo.py", "class MyClass:\n    from app.modules.classrooms.domain.entities import Classroom", True),
        ("neg_type_checking", "assignments/application/foo.py", "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from app.modules.classrooms.domain.entities import Classroom", True),
        ("neg_importlib", "assignments/application/foo.py", 'import importlib\nimportlib.import_module("app.modules.classrooms.domain.entities")', True),
        ("neg_dunder_import", "assignments/application/foo.py", '__import__("app.modules.classrooms.domain.entities")', True),
        ("neg_direct_module_import", "assignments/application/foo.py", "import app.modules.classrooms", True),

        # Positive Cases: Must pass cleanly
        ("pos_public_from", "assignments/application/foo.py", "from app.modules.classrooms.public import ClassroomDTO", False),
        ("pos_public_import_as", "assignments/application/foo.py", "import app.modules.classrooms.public as classrooms_public", False),
        ("pos_from_module_import_public", "assignments/application/foo.py", "from app.modules.classrooms import public", False),
        ("pos_same_module_absolute", "classrooms/application/foo.py", "from app.modules.classrooms.domain.entities import Classroom", False),
        ("pos_same_module_relative", "classrooms/application/foo.py", "from ..domain.entities import Classroom", False),
        ("pos_same_module_sibling", "classrooms/application/foo.py", "from .dtos import ClassroomDTO", False),
        ("pos_stdlib", "assignments/application/foo.py", "import os, sys\nfrom datetime import UTC, datetime", False),
        ("pos_core_infra", "assignments/application/foo.py", "from app.core.exceptions import EntityNotFoundException\nfrom app.infrastructure.database import db_manager", False),
    ]

    for case_name, rel_file, snippet, expected_failure in test_matrix:
        file_path = modules_dir / rel_file
        tree = ast.parse(snippet)
        visitor = ModularBoundaryVisitor(file_path, modules_dir, module_names)
        visitor.visit(tree)
        has_violations = len(visitor.violations) > 0
        assert has_violations == expected_failure, (
            f"Test case '{case_name}' failed: expected violation={expected_failure}, "
            f"got violations={visitor.violations}"
        )


def test_ast_scanner_dynamic_string_limitation():
    """Document and verify limitation: dynamically constructed import strings cannot be statically resolved."""
    modules_dir = Path(__file__).parent.parent / "app" / "modules"
    module_names = {"assignments", "classrooms"}
    file_path = modules_dir / "assignments" / "foo.py"

    dynamic_snippet = (
        "import importlib\n"
        "target = 'classrooms.domain'\n"
        "mod = importlib.import_module(f'app.modules.{target}')\n"
    )
    tree = ast.parse(dynamic_snippet)
    visitor = ModularBoundaryVisitor(file_path, modules_dir, module_names)
    visitor.visit(tree)

    # Documented limitation: f-strings and variable expressions cannot be statically determined via AST literal inspection
    assert len(visitor.violations) == 0, "Dynamic f-strings cannot be resolved statically by AST literal visitor"


@pytest.mark.asyncio
async def test_classroom_public_service_error_propagation(async_client: AsyncClient):
    """Verify that ClassroomService.get_classroom propagates infrastructure exceptions (PyMongoError) without swallowing them."""
    db = db_manager.get_database()
    service = ClassroomService(db)

    # Patch repo.get_by_id to simulate an unexpected database infrastructure outage
    with patch.object(service.repo, "get_by_id", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = PyMongoError("MongoDB connection lost during query")

        # PyMongoError must NOT be swallowed or converted to None
        with pytest.raises(PyMongoError) as exc_info:
            await service.get_classroom("any_classroom_id")

        assert "MongoDB connection lost" in str(exc_info.value)


@pytest.mark.asyncio
async def test_classroom_public_service_contract(async_client: AsyncClient):
    """Verify that ClassroomService satisfies the IClassroomService contract and error semantics."""
    db = db_manager.get_database()
    service = ClassroomService(db)

    assert isinstance(service, IClassroomService)

    # 1. Non-existent classroom returns None on get_classroom
    non_existent = "non_existent_class_id_12345"
    assert await service.get_classroom(non_existent) is None
    assert await service.is_classroom_active(non_existent) is False

    # 2. get_classroom_or_raise raises ClassroomNotFoundException
    with pytest.raises(ClassroomNotFoundException):
        await service.get_classroom_or_raise(non_existent)

    # 3. verify_teacher_access raises ClassroomNotFoundException when classroom does not exist
    with pytest.raises(ClassroomNotFoundException):
        await service.verify_teacher_access(non_existent, "any_teacher_id")

    # 4. Create an active classroom in DB to test positive & unauthorized cases
    import uuid
    from datetime import UTC, datetime

    suffix = uuid.uuid4().hex[:6]
    real_teacher_id = f"teacher_owner_{suffix}"
    other_teacher_id = f"teacher_intruder_{suffix}"

    inserted = await db["classes"].insert_one({
        "name": f"Boundary Test Cohort {suffix}",
        "teacherId": real_teacher_id,
        "organizationId": None,
        "description": "Public contract test classroom",
        "startTime": "10:00",
        "status": "active",
        "createdAt": datetime.now(UTC),
        "updatedAt": datetime.now(UTC),
    })
    created_id = str(inserted.inserted_id)

    try:
        # Fetch via public get_classroom
        dto = await service.get_classroom(created_id)
        assert dto is not None
        assert isinstance(dto, ClassroomDTO)
        assert dto.id == created_id
        assert dto.teacher_id == real_teacher_id
        assert await service.is_classroom_active(created_id) is True

        # Fetch via get_classroom_or_raise
        dto_raised = await service.get_classroom_or_raise(created_id)
        assert dto_raised.id == created_id

        # Verify teacher access succeeds for legitimate teacher
        verified_dto = await service.verify_teacher_access(created_id, real_teacher_id)
        assert verified_dto.id == created_id

        # Verify teacher access fails with UnauthorizedClassroomAccessException for wrong teacher
        with pytest.raises(UnauthorizedClassroomAccessException):
            await service.verify_teacher_access(created_id, other_teacher_id)

    finally:
        await db["classes"].delete_one({"_id": inserted.inserted_id})
