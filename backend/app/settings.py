"""Load server settings without performing I/O against a provider."""
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


@dataclass(frozen=True)
class Settings:
    url: str
    key: str = field(repr=False)
    origin: str = "http://127.0.0.1:3000"

    @classmethod
    def from_env(cls):
        return cls(
            os.getenv("SUPABASE_URL", "").strip().rstrip("/"),
            os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip(),
            os.getenv("WEB_ORIGIN", "http://127.0.0.1:3000").rstrip("/"),
        )


def has_model_files(folder):
    files = ("config.json", "tokenizer.json", "modules.json", "1_Pooling/config.json")
    weights = ("model.safetensors", "pytorch_model.bin")
    return all((folder / p).is_file() for p in files) and any(
        (folder / p).is_file() for p in weights
    )


def checklist(env):
    """Describe local readiness using names only. Never print values or tokens."""
    groups = {
        "Project access": ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY"),
        "Optional Cloudflare diagnostics": ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"),
        "Optional offline embeddings": ("BGE_REVISION", "BGE_CACHE_DIR"),
    }
    for label, names in groups.items():
        missing = [name for name in names if not env.get(name, "").strip()]
        if missing:
            yield f"{label} — missing {', '.join(missing)}"
        elif "BGE_REVISION" in names:
            if not re.fullmatch("[a-f0-9]{40}", env["BGE_REVISION"]):
                yield f"{label} — BGE_REVISION must be a full commit hash"
                continue
            folder = Path(env["BGE_CACHE_DIR"]).expanduser() / env["BGE_REVISION"]
            if not has_model_files(folder):
                yield f"{label} — model files missing from BGE_CACHE_DIR for BGE_REVISION"
            else:
                yield f"{label} — files present, offline encoding unverified"
        else:
            yield f"{label} — settings present, connection unverified"


if __name__ == "__main__":
    print(*checklist(os.environ), sep="\n")
