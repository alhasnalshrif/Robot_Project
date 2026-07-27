"""Central, environment-based configuration for VOLT."""

from dataclasses import dataclass
from pathlib import Path
import os
import platform

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_DIR = PROJECT_ROOT
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    secret_key: str = os.getenv("SECRET_KEY", "")
    robot_port: str | None = os.getenv("ROBOT_PORT") or ("COM4" if platform.system() == "Windows" else None)
    server_port: int = int(os.getenv("PORT", "8080"))
    robot_db_path: str = str(PROJECT_ROOT / os.getenv("ROBOT_DB_PATH", "data/robot_config.db"))
    portal_db_path: str = str(PROJECT_ROOT / os.getenv("PORTAL_DB_PATH", "data/portal.db"))
    knowledge_db_path: str = str(PROJECT_ROOT / os.getenv("KNOWLEDGE_DB_PATH", "data/knowledge.db"))
    whisper_model: str = os.getenv("WHISPER_MODEL", "small")
    whisper_cpu_threads: int = int(os.getenv("WHISPER_CPU_THREADS", "4"))
    enable_noise_reduction: bool = os.getenv("ENABLE_NOISE_REDUCTION", "true").lower() in {"1", "true", "yes"}
    piper_ar_model: str = os.getenv("PIPER_AR_MODEL", str(PROJECT_ROOT / "assets/models" / "models" / "ar_JO-kareem-medium.onnx"))
    piper_en_model: str = os.getenv("PIPER_EN_MODEL", str(PROJECT_ROOT / "assets/models" / "models" / "en_US-lessac-medium.onnx"))
    ar_tts_engine: str = os.getenv("AR_TTS_ENGINE", "piper").lower()
    ar_system_voice: str = os.getenv("AR_SYSTEM_VOICE", "Majed")
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
    robot_outbound_timeout: float = float(os.getenv("ROBOT_OUTBOUND_TIMEOUT", "60"))
    robot_return_timeout: float = float(os.getenv("ROBOT_RETURN_TIMEOUT", "60"))
    voice_max_record_seconds: float = float(os.getenv("VOICE_MAX_RECORD_SECONDS", "8"))
    voice_silence_seconds: float = float(os.getenv("VOICE_SILENCE_SECONDS", "0.7"))
    robot_auto_return: bool = os.getenv("ROBOT_AUTO_RETURN", "false").lower() in {"1", "true", "yes"}
    qwen_base_url: str = os.getenv("QWEN_BASE_URL", "")
    qwen_api_key: str = os.getenv("QWEN_API_KEY", "")
    qwen_model: str = os.getenv("QWEN_MODEL", "")
    qwen_timeout: float = float(os.getenv("QWEN_TIMEOUT", "20"))

    def require_production_secret(self) -> None:
        if not self.secret_key:
            raise RuntimeError("SECRET_KEY must be set in .env before starting VOLT.")
