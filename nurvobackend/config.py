"""Application configuration loaded from environment variables."""

import os

from dotenv import load_dotenv

load_dotenv()


OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_PATIENT_VOICE_ID: str = os.getenv("ELEVENLABS_PATIENT_VOICE_ID", "")
ELEVENLABS_PATIENT_MALE_VOICE_ID: str = os.getenv(
    "ELEVENLABS_PATIENT_MALE_VOICE_ID",
    ELEVENLABS_PATIENT_VOICE_ID,
)
ELEVENLABS_PATIENT_FEMALE_VOICE_ID: str = os.getenv(
    "ELEVENLABS_PATIENT_FEMALE_VOICE_ID",
    ELEVENLABS_PATIENT_VOICE_ID,
)
ELEVENLABS_FAMILY_VOICE_ID_0: str = os.getenv(
    "ELEVENLABS_FAMILY_VOICE_ID_0",
    os.getenv("ELEVENLABS_FAMILY_VOICE_ID", ""),
)
ELEVENLABS_FAMILY_VOICE_ID_1: str = os.getenv(
    "ELEVENLABS_FAMILY_VOICE_ID_1",
    os.getenv("ELEVENLABS_FAMILY_VOICE_ID", ""),
)
ELEVENLABS_FAMILY_VOICE_ID_2: str = os.getenv(
    "ELEVENLABS_FAMILY_VOICE_ID_2",
    os.getenv("ELEVENLABS_FAMILY_VOICE_ID", ""),
)
ELEVENLABS_FAMILY_0_MALE_VOICE_ID: str = os.getenv(
    "ELEVENLABS_FAMILY_0_MALE_VOICE_ID",
    ELEVENLABS_FAMILY_VOICE_ID_0,
)
ELEVENLABS_FAMILY_0_FEMALE_VOICE_ID: str = os.getenv(
    "ELEVENLABS_FAMILY_0_FEMALE_VOICE_ID",
    ELEVENLABS_FAMILY_VOICE_ID_0,
)
ELEVENLABS_FAMILY_1_MALE_VOICE_ID: str = os.getenv(
    "ELEVENLABS_FAMILY_1_MALE_VOICE_ID",
    ELEVENLABS_FAMILY_VOICE_ID_1,
)
ELEVENLABS_FAMILY_1_FEMALE_VOICE_ID: str = os.getenv(
    "ELEVENLABS_FAMILY_1_FEMALE_VOICE_ID",
    ELEVENLABS_FAMILY_VOICE_ID_1,
)
ELEVENLABS_FAMILY_2_MALE_VOICE_ID: str = os.getenv(
    "ELEVENLABS_FAMILY_2_MALE_VOICE_ID",
    ELEVENLABS_FAMILY_VOICE_ID_2,
)
ELEVENLABS_FAMILY_2_FEMALE_VOICE_ID: str = os.getenv(
    "ELEVENLABS_FAMILY_2_FEMALE_VOICE_ID",
    ELEVENLABS_FAMILY_VOICE_ID_2,
)

OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o")
OPENAI_CONVERSATION_MODEL: str = os.getenv("OPENAI_CONVERSATION_MODEL", "gpt-4.1-mini")
OPENAI_TIMEOUT: int = int(os.getenv("OPENAI_TIMEOUT", "30"))

# Background image. Renamed from DALLE_* when DALL·E 3 was retired (2026-05-12): the old
# values (1792x1024, standard) are rejected by the GPT image models, so a leftover
# DALLE_* line in an existing .env is deliberately ignored.
IMAGE_MODEL: str = os.getenv("IMAGE_MODEL", "gpt-image-2.6-flare")
IMAGE_SIZE: str = os.getenv("IMAGE_SIZE", "1536x1024")
IMAGE_QUALITY: str = os.getenv("IMAGE_QUALITY", "medium")
IMAGE_TIMEOUT: int = int(os.getenv("IMAGE_TIMEOUT", "60"))

ELEVENLABS_TTS_MODEL: str = os.getenv("ELEVENLABS_TTS_MODEL", "eleven_flash_v2_5")

GAME_TIME_LIMIT: int = int(os.getenv("GAME_TIME_LIMIT", "480"))

DATABASE_URL: str = os.getenv("DATABASE_URL", "")

GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI: str = os.getenv(
    "GOOGLE_REDIRECT_URI", "http://localhost:8000/api/auth/google/callback"
)
FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
if not JWT_SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY is not set. HS256 signs and verifies with an empty key just "
        "fine, so anyone could forge a token for any user — including an admin. "
        "Set it in nurvobackend/.env; generate one with:\n"
        '  python -c "import secrets; print(secrets.token_urlsafe(32))"'
    )
JWT_EXPIRE_DAYS: int = int(os.getenv("JWT_EXPIRE_DAYS", "7"))


def _parse_thresholds(raw: str) -> list[int]:
    """Parse comma-separated idle thresholds into a list of positive ints."""
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    return [int(p) for p in parts] or [25, 20, 15]


PROACTIVE_ENABLED: bool = os.getenv("PROACTIVE_ENABLED", "true").lower() in ("1", "true", "yes", "on")
PROACTIVE_IDLE_THRESHOLDS: list[int] = _parse_thresholds(os.getenv("PROACTIVE_IDLE_THRESHOLDS", "25,20,15"))
PROACTIVE_COOLDOWN_SECONDS: int = int(os.getenv("PROACTIVE_COOLDOWN_SECONDS", "10"))
PROACTIVE_ENDGAME_GUARD_SECONDS: int = int(os.getenv("PROACTIVE_ENDGAME_GUARD_SECONDS", "30"))
RECONNECT_GRACE_SECONDS: int = int(os.getenv("RECONNECT_GRACE_SECONDS", "10"))

# Family emotion scores driven by JSE behaviour in the nurse's sentences. Off = the
# family behaves exactly as before the feature existed.
FAMILY_EMOTION_ENABLED: bool = os.getenv("FAMILY_EMOTION_ENABLED", "true").lower() in ("1", "true", "yes", "on")
