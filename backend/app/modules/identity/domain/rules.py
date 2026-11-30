import random
import re

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PASSWORD_LETTER_REGEX = re.compile(r"[A-Za-z]")
PASSWORD_DIGIT_REGEX = re.compile(r"\d")


def normalize_email(email: str) -> str:
    return str(email or "").strip().lower()


def validate_password_strength(password: str) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not password or len(password) < 8:
        errors.append("Password must be at least 8 characters.")
    if not PASSWORD_LETTER_REGEX.search(password or ""):
        errors.append("Password must contain at least one letter.")
    if not PASSWORD_DIGIT_REGEX.search(password or ""):
        errors.append("Password must contain at least one number.")
    return len(errors) == 0, errors


def generate_six_digit_otp() -> str:
    return f"{random.randint(100000, 999999)}"
