import asyncio
import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.core.security import create_refresh_token
from app.infrastructure.database import db_manager
from app.modules.identity.application.dtos import (
    RefreshTokenCommand,
    VerifyRegisterOtpCommand,
)
from app.modules.identity.application.use_cases import (
    LogoutUseCase,
    RefreshTokenUseCase,
    VerifyRegisterOtpUseCase,
)
from app.modules.identity.domain.entities import EmailOtp, RefreshSession, User
from app.modules.identity.domain.exceptions import (
    InvalidOtpException,
    InvalidTokenException,
)
from app.modules.identity.infrastructure.repositories import (
    PyMongoEmailOtpRepository,
    PyMongoRefreshSessionRepository,
    PyMongoUserRepository,
)


@pytest.mark.asyncio
async def test_database_isolation_guard(async_client: AsyncClient):
    """Verify that tests strictly target isolated 'english_test' and never the development database."""
    db = db_manager.get_database()
    assert db.name == "english_test"
    assert db.name != "english"
    assert settings.MONGO_DB_NAME == "english_test"


# ============================================================================
# STAGE 1: Refresh-Token Rotation & Logout Concurrency Tests (Cases 1-8)
# ============================================================================


@pytest.mark.asyncio
async def test_r05_case_01_refresh_succeeds_when_valid_and_unchanged(async_client: AsyncClient):
    """Case 1: A refresh succeeds when the session is valid and unchanged."""
    db = db_manager.get_database()
    user_repo = PyMongoUserRepository(db)
    session_repo = PyMongoRefreshSessionRepository(db)
    use_case = RefreshTokenUseCase(user_repo=user_repo, session_repo=session_repo)

    user = User(
        id="",
        email=f"valid_refresh_{uuid.uuid4().hex[:6]}@aven.edu",
        password_hash="argon2id$hashed",
        full_name="Valid Student",
    )
    user = await user_repo.create(user)

    refresh_token = create_refresh_token(user.id, user.email, user.role, remember_me=True)
    token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

    session = RefreshSession(
        id="",
        user_id=user.id,
        session_family_id=str(uuid.uuid4()),
        current_token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    session = await session_repo.create(session)

    res = await use_case.execute(RefreshTokenCommand(refresh_token=refresh_token))
    assert res.access_token is not None
    assert res.refresh_token is not None
    assert res.refresh_token != refresh_token

    # Verify session was updated in DB
    updated_session = await session_repo.get_by_family_id(session.session_family_id)
    assert updated_session is not None
    assert updated_session.current_token_hash != token_hash
    assert token_hash in updated_session.previous_token_hashes
    assert updated_session.is_revoked is False


@pytest.mark.asyncio
async def test_r05_case_02_revoked_session_cannot_be_refreshed(async_client: AsyncClient):
    """Case 2: A revoked session cannot be refreshed."""
    db = db_manager.get_database()
    user_repo = PyMongoUserRepository(db)
    session_repo = PyMongoRefreshSessionRepository(db)
    use_case = RefreshTokenUseCase(user_repo=user_repo, session_repo=session_repo)

    user = User(
        id="",
        email=f"revoked_refresh_{uuid.uuid4().hex[:6]}@aven.edu",
        password_hash="argon2id$hashed",
        full_name="Revoked Student",
    )
    user = await user_repo.create(user)

    refresh_token = create_refresh_token(user.id, user.email, user.role, remember_me=True)
    token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

    session = RefreshSession(
        id="",
        user_id=user.id,
        session_family_id=str(uuid.uuid4()),
        current_token_hash=token_hash,
        is_revoked=True,
        revoked_reason="logout",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    session = await session_repo.create(session)

    with pytest.raises(InvalidTokenException, match="Session is revoked or expired"):
        await use_case.execute(RefreshTokenCommand(refresh_token=refresh_token))


@pytest.mark.asyncio
async def test_r05_case_03_concurrent_refresh_requests_only_one_succeeds(async_client: AsyncClient):
    """
    Case 3: Two concurrent refresh requests using the same old token cannot both rotate.
    Compare-and-set enforces that exactly one rotates; the second fails atomically.
    """
    db = db_manager.get_database()
    user_repo = PyMongoUserRepository(db)
    session_repo = PyMongoRefreshSessionRepository(db)
    use_case = RefreshTokenUseCase(user_repo=user_repo, session_repo=session_repo)

    user = User(
        id="",
        email=f"concurrent_refresh_{uuid.uuid4().hex[:6]}@aven.edu",
        password_hash="argon2id$hashed",
        full_name="Concurrent Student",
    )
    user = await user_repo.create(user)

    refresh_token = create_refresh_token(user.id, user.email, user.role, remember_me=True)
    token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

    session = RefreshSession(
        id="",
        user_id=user.id,
        session_family_id=str(uuid.uuid4()),
        current_token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    session = await session_repo.create(session)

    # Launch two concurrent rotations
    results = await asyncio.gather(
        use_case.execute(RefreshTokenCommand(refresh_token=refresh_token)),
        use_case.execute(RefreshTokenCommand(refresh_token=refresh_token)),
        return_exceptions=True,
    )

    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, Exception)]

    assert len(successes) == 1, f"Expected exactly 1 success, got {len(successes)}"
    assert len(failures) == 1, f"Expected exactly 1 failure, got {len(failures)}"
    assert isinstance(failures[0], (InvalidTokenException, Exception))


@pytest.mark.asyncio
async def test_r05_case_04_logout_before_refresh_causes_refresh_to_fail(async_client: AsyncClient):
    """
    Case 4: A logout that revokes the session before the refresh update causes the
    refresh update to fail. Stale in-memory state cannot overwrite the database revocation!
    """
    db = db_manager.get_database()
    user_repo = PyMongoUserRepository(db)
    session_repo = PyMongoRefreshSessionRepository(db)

    user = User(
        id="",
        email=f"race_logout_{uuid.uuid4().hex[:6]}@aven.edu",
        password_hash="argon2id$hashed",
        full_name="Race Student",
    )
    user = await user_repo.create(user)

    refresh_token = create_refresh_token(user.id, user.email, user.role, remember_me=True)
    token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

    session = RefreshSession(
        id="",
        user_id=user.id,
        session_family_id=str(uuid.uuid4()),
        current_token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    session = await session_repo.create(session)

    # Simulate Request A fetching active session from DB
    stale_session = await session_repo.get_by_token_hash(token_hash)
    assert stale_session is not None
    assert stale_session.is_revoked is False

    # Simulate Request B executing logout concurrently before Request A finishes
    logout_use_case = LogoutUseCase(session_repo=session_repo, user_repo=user_repo)
    await logout_use_case.execute(refresh_token)

    # Verify session is now revoked in database
    db_session = await session_repo.get_by_family_id(session.session_family_id)
    assert db_session is not None
    assert db_session.is_revoked is True

    # Now Request A attempts atomic compare-and-set rotation with its stale in-memory state
    new_token = create_refresh_token(user.id, user.email, user.role)
    new_hash = hashlib.sha256(new_token.encode("utf-8")).hexdigest()
    rotated = await session_repo.rotate_session(
        session_id=stale_session.id,
        expected_token_hash=token_hash,
        new_token_hash=new_hash,
        new_expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    # Must fail because is_revoked is True!
    assert rotated is False, "CAS rotation must fail when session was concurrently revoked!"

    # Invariant: MongoDB document MUST STILL BE REVOKED!
    final_db_session = await session_repo.get_by_family_id(session.session_family_id)
    assert final_db_session is not None
    assert final_db_session.is_revoked is True
    assert final_db_session.current_token_hash == token_hash, "Token hash must not be overwritten!"


@pytest.mark.asyncio
async def test_r05_case_05_refresh_before_logout_subsequently_revoked_by_logout(
    async_client: AsyncClient,
):
    """Case 5: A refresh update that completes before logout is subsequently revoked by logout."""
    db = db_manager.get_database()
    user_repo = PyMongoUserRepository(db)
    session_repo = PyMongoRefreshSessionRepository(db)
    refresh_use_case = RefreshTokenUseCase(user_repo=user_repo, session_repo=session_repo)
    logout_use_case = LogoutUseCase(session_repo=session_repo, user_repo=user_repo)

    user = User(
        id="",
        email=f"refresh_then_logout_{uuid.uuid4().hex[:6]}@aven.edu",
        password_hash="argon2id$hashed",
        full_name="Sequence Student",
    )
    user = await user_repo.create(user)

    old_refresh_token = create_refresh_token(user.id, user.email, user.role, remember_me=True)
    old_token_hash = hashlib.sha256(old_refresh_token.encode("utf-8")).hexdigest()

    session = RefreshSession(
        id="",
        user_id=user.id,
        session_family_id=str(uuid.uuid4()),
        current_token_hash=old_token_hash,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    session = await session_repo.create(session)

    # 1. Refresh succeeds first
    refreshed = await refresh_use_case.execute(RefreshTokenCommand(refresh_token=old_refresh_token))
    new_refresh_token = refreshed.refresh_token

    # 2. Logout executes with the newly issued refresh token
    await logout_use_case.execute(new_refresh_token)

    # 3. Session is now revoked in DB
    db_session = await session_repo.get_by_family_id(session.session_family_id)
    assert db_session is not None
    assert db_session.is_revoked is True


@pytest.mark.asyncio
async def test_r05_case_06_stale_refresh_request_cannot_overwrite_newer_hash(
    async_client: AsyncClient,
):
    """Case 6: A stale refresh request cannot overwrite a newer token hash."""
    db = db_manager.get_database()
    session_repo = PyMongoRefreshSessionRepository(db)

    family_id = str(uuid.uuid4())
    hash_v1 = hashlib.sha256(b"token_v1").hexdigest()
    hash_v2 = hashlib.sha256(b"token_v2").hexdigest()
    hash_stale = hashlib.sha256(b"token_stale").hexdigest()

    session = RefreshSession(
        id="",
        user_id="user_123",
        session_family_id=family_id,
        current_token_hash=hash_v1,
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    session = await session_repo.create(session)

    # Successfully rotate v1 -> v2
    rotated_v2 = await session_repo.rotate_session(
        session_id=session.id,
        expected_token_hash=hash_v1,
        new_token_hash=hash_v2,
        new_expires_at=datetime.now(UTC) + timedelta(days=2),
    )
    assert rotated_v2 is True

    # Stale request expecting v1 tries to rotate to stale_hash
    stale_rotated = await session_repo.rotate_session(
        session_id=session.id,
        expected_token_hash=hash_v1,  # Stale! DB already has hash_v2
        new_token_hash=hash_stale,
        new_expires_at=datetime.now(UTC) + timedelta(days=3),
    )
    assert stale_rotated is False, "Stale CAS update must fail!"

    # Verify DB current_token_hash is STILL hash_v2
    db_session = await session_repo.get_by_family_id(family_id)
    assert db_session is not None
    assert db_session.current_token_hash == hash_v2


@pytest.mark.asyncio
async def test_r05_case_07_failed_conditional_update_never_returns_new_token(
    async_client: AsyncClient,
):
    """Case 7: A failed conditional update never returns the newly generated refresh token."""
    db = db_manager.get_database()
    user_repo = PyMongoUserRepository(db)
    session_repo = PyMongoRefreshSessionRepository(db)
    use_case = RefreshTokenUseCase(user_repo=user_repo, session_repo=session_repo)

    user = User(
        id="",
        email=f"fail_cas_{uuid.uuid4().hex[:6]}@aven.edu",
        password_hash="argon2id$hashed",
        full_name="Fail CAS Student",
    )
    user = await user_repo.create(user)

    refresh_token = create_refresh_token(user.id, user.email, user.role)
    token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

    # Session expired 1 hour ago
    session = RefreshSession(
        id="",
        user_id=user.id,
        session_family_id=str(uuid.uuid4()),
        current_token_hash=token_hash,
        expires_at=datetime.now(UTC) - timedelta(hours=1),
    )
    await session_repo.create(session)

    with pytest.raises(InvalidTokenException):
        await use_case.execute(RefreshTokenCommand(refresh_token=refresh_token))


@pytest.mark.asyncio
async def test_r05_case_08_repeated_logout_remains_safe_and_idempotent(async_client: AsyncClient):
    """Case 8: Repeated logout remains safe, idempotent, and never reactivates a session."""
    db = db_manager.get_database()
    user_repo = PyMongoUserRepository(db)
    session_repo = PyMongoRefreshSessionRepository(db)
    logout_use_case = LogoutUseCase(session_repo=session_repo, user_repo=user_repo)

    user = User(
        id="",
        email=f"repeat_logout_{uuid.uuid4().hex[:6]}@aven.edu",
        password_hash="argon2id$hashed",
        full_name="Idempotent Student",
    )
    user = await user_repo.create(user)

    refresh_token = create_refresh_token(user.id, user.email, user.role)
    token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

    session = RefreshSession(
        id="",
        user_id=user.id,
        session_family_id=str(uuid.uuid4()),
        current_token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    session = await session_repo.create(session)

    # First logout
    res1 = await logout_use_case.execute(refresh_token)
    assert res1 is True

    # Second logout (idempotent call)
    res2 = await logout_use_case.execute(refresh_token)
    assert res2 is True

    # Third logout with None
    res3 = await logout_use_case.execute(None)
    assert res3 is True

    # Final DB check
    db_session = await session_repo.get_by_family_id(session.session_family_id)
    assert db_session is not None
    assert db_session.is_revoked is True


# ============================================================================
# STAGE 3: Atomic OTP Failed-Attempt Counting Concurrency Tests (Cases 1-7)
# ============================================================================


@pytest.mark.asyncio
async def test_otp_case_01_single_failed_attempt_increments_count(async_client: AsyncClient):
    """Case 1: A single failed attempt increments the count exactly once."""
    db = db_manager.get_database()
    otp_repo = PyMongoEmailOtpRepository(db)
    email = f"single_fail_{uuid.uuid4().hex[:6]}@aven.edu"

    otp = EmailOtp(
        id="",
        email=email,
        otp_hash=hashlib.sha256(b"123456").hexdigest(),
        purpose="register",
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )
    await otp_repo.create(otp)

    new_count = await otp_repo.record_failed_attempt(email, purpose="register", max_attempts=5)
    assert new_count == 1

    latest = await otp_repo.get_latest_usable(email, purpose="register")
    assert latest is not None
    assert latest.attempts == 1


@pytest.mark.asyncio
async def test_otp_case_02_concurrent_failed_attempts_do_not_lose_increments(
    async_client: AsyncClient,
):
    """
    Case 2: Multiple concurrent failed attempts do not lose increments.
    5 concurrent requests with wrong code all increment via MongoDB $inc.
    """
    db = db_manager.get_database()
    otp_repo = PyMongoEmailOtpRepository(db)
    email = f"concurrent_otp_{uuid.uuid4().hex[:6]}@aven.edu"

    otp = EmailOtp(
        id="",
        email=email,
        otp_hash=hashlib.sha256(b"123456").hexdigest(),
        purpose="register",
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )
    await otp_repo.create(otp)

    # 4 concurrent failed attempts
    results = await asyncio.gather(
        otp_repo.record_failed_attempt(email, purpose="register", max_attempts=5),
        otp_repo.record_failed_attempt(email, purpose="register", max_attempts=5),
        otp_repo.record_failed_attempt(email, purpose="register", max_attempts=5),
        otp_repo.record_failed_attempt(email, purpose="register", max_attempts=5),
    )

    # Every concurrent call must return a unique incremented integer between 1 and 4
    counts = sorted([r for r in results if r is not None])
    assert counts == [1, 2, 3, 4], f"Lost increments detected in concurrent calls: {results}"


@pytest.mark.asyncio
async def test_otp_case_03_max_attempt_limit_cannot_be_exceeded_concurrency(
    async_client: AsyncClient,
):
    """
    Case 3: The maximum-attempt limit (5) cannot be exceeded through concurrency.
    10 concurrent attempts stop matching at 5; subsequent attempts return None.
    """
    db = db_manager.get_database()
    otp_repo = PyMongoEmailOtpRepository(db)
    email = f"max_exceeded_{uuid.uuid4().hex[:6]}@aven.edu"

    otp = EmailOtp(
        id="",
        email=email,
        otp_hash=hashlib.sha256(b"123456").hexdigest(),
        purpose="register",
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )
    await otp_repo.create(otp)

    # Launch 10 concurrent failed attempts
    tasks = [
        otp_repo.record_failed_attempt(email, purpose="register", max_attempts=5) for _ in range(10)
    ]
    results = await asyncio.gather(*tasks)

    successful_increments = [r for r in results if r is not None]
    blocked_attempts = [r for r in results if r is None]

    assert len(successful_increments) == 5, (
        f"Expected 5 increments, got {len(successful_increments)}"
    )
    assert sorted(successful_increments) == [1, 2, 3, 4, 5]
    assert len(blocked_attempts) == 5, (
        "Remaining 5 concurrent requests must be rejected by CAS filter"
    )


@pytest.mark.asyncio
async def test_otp_case_04_exhausted_otp_cannot_be_consumed(async_client: AsyncClient):
    """Case 4: An exhausted OTP cannot subsequently be consumed, even with the correct code."""
    db = db_manager.get_database()
    otp_repo = PyMongoEmailOtpRepository(db)
    user_repo = PyMongoUserRepository(db)
    session_repo = PyMongoRefreshSessionRepository(db)
    use_case = VerifyRegisterOtpUseCase(
        user_repo=user_repo, otp_repo=otp_repo, session_repo=session_repo
    )

    email = f"exhausted_{uuid.uuid4().hex[:6]}@aven.edu"
    raw_code = "654321"

    otp = EmailOtp(
        id="",
        email=email,
        otp_hash=hashlib.sha256(raw_code.encode("utf-8")).hexdigest(),
        purpose="register",
        attempts=5,  # Exhausted!
        max_attempts=5,
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
        metadata={"fullName": "Exhausted User", "password": "SecurePassword123!"},
    )
    await otp_repo.create(otp)

    # Entering correct code MUST fail because attempts is exhausted
    with pytest.raises(InvalidOtpException, match="Maximum verification attempts exceeded|expired"):
        await use_case.execute(VerifyRegisterOtpCommand(email=email, otp=raw_code))


@pytest.mark.asyncio
async def test_otp_case_05_expired_otp_remains_invalid(async_client: AsyncClient):
    """Case 5: Expired OTPs remain invalid."""
    db = db_manager.get_database()
    otp_repo = PyMongoEmailOtpRepository(db)
    email = f"expired_otp_{uuid.uuid4().hex[:6]}@aven.edu"
    raw_code = "111222"

    otp = EmailOtp(
        id="",
        email=email,
        otp_hash=hashlib.sha256(raw_code.encode("utf-8")).hexdigest(),
        purpose="register",
        expires_at=datetime.now(UTC) - timedelta(minutes=5),  # Expired!
    )
    await otp_repo.create(otp)

    consumed = await otp_repo.consume_valid_otp(email, raw_code, purpose="register")
    assert consumed is None

    inc = await otp_repo.record_failed_attempt(email, purpose="register", max_attempts=5)
    assert inc is None


@pytest.mark.asyncio
async def test_otp_case_06_valid_otp_can_be_consumed_once(async_client: AsyncClient):
    """Case 6: A valid OTP can still be consumed exactly once atomically."""
    db = db_manager.get_database()
    otp_repo = PyMongoEmailOtpRepository(db)
    email = f"consume_once_{uuid.uuid4().hex[:6]}@aven.edu"
    raw_code = "998877"

    otp = EmailOtp(
        id="",
        email=email,
        otp_hash=hashlib.sha256(raw_code.encode("utf-8")).hexdigest(),
        purpose="register",
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )
    await otp_repo.create(otp)

    # First consumption succeeds
    c1 = await otp_repo.consume_valid_otp(email, raw_code, purpose="register")
    assert c1 is not None

    # Second consumption fails
    c2 = await otp_repo.consume_valid_otp(email, raw_code, purpose="register")
    assert c2 is None


@pytest.mark.asyncio
async def test_otp_case_07_failed_attempts_isolated_between_records(async_client: AsyncClient):
    """Case 7: Failed attempts for one email/purpose do not affect another OTP record."""
    db = db_manager.get_database()
    otp_repo = PyMongoEmailOtpRepository(db)

    email_a = f"student_a_{uuid.uuid4().hex[:6]}@aven.edu"
    email_b = f"student_b_{uuid.uuid4().hex[:6]}@aven.edu"

    otp_a = EmailOtp(
        id="",
        email=email_a,
        otp_hash=hashlib.sha256(b"111111").hexdigest(),
        purpose="register",
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )
    otp_b = EmailOtp(
        id="",
        email=email_b,
        otp_hash=hashlib.sha256(b"222222").hexdigest(),
        purpose="register",
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )
    await otp_repo.create(otp_a)
    await otp_repo.create(otp_b)

    # 3 failed attempts on email_a
    await otp_repo.record_failed_attempt(email_a, purpose="register", max_attempts=5)
    await otp_repo.record_failed_attempt(email_a, purpose="register", max_attempts=5)
    count_a = await otp_repo.record_failed_attempt(email_a, purpose="register", max_attempts=5)
    assert count_a == 3

    # email_b should still be 0 attempts
    latest_b = await otp_repo.get_latest_usable(email_b, purpose="register")
    assert latest_b is not None
    assert latest_b.attempts == 0
