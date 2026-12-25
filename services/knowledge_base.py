import csv
import json
import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
REGISTRY_PATH = BASE_DIR / "rag" / "metadata" / "source_registry.csv"
COVERAGE_PATH = BASE_DIR / "rag" / "metadata" / "crop_coverage_matrix.csv"
CLOUD_NOTES_PATH = BASE_DIR / "rag" / "cloud_demo" / "notes.json"
CLOUD_REVIEW_STATUS = "source_link_checked_expert_review_pending"


def rag_profile() -> str:
    profile = os.getenv("ANNRAKSHA_RAG_PROFILE", "local").strip().lower()
    if profile not in {"local", "cloud_demo"}:
        raise ValueError("ANNRAKSHA_RAG_PROFILE must be local or cloud_demo.")
    return profile


def load_cloud_notes() -> list[dict[str, str]]:
    notes = json.loads(CLOUD_NOTES_PATH.read_text(encoding="utf-8"))
    required = {"id", "crop", "title", "publisher", "url", "topics", "text"}
    if not isinstance(notes, list) or not notes:
        raise ValueError("Cloud demo knowledge notes are unavailable.")
    ids = set()
    for note in notes:
        if (not isinstance(note, dict) or required - note.keys()
                or any(not isinstance(note[key], str) or not note[key].strip() for key in required)
                or not note["id"].startswith("CLOUD-")
                or not note["url"].startswith("https://")
                or note["id"] in ids):
            raise ValueError("Invalid or duplicate cloud knowledge note.")
        ids.add(note["id"])
    return notes



def _load_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required CSV not found: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def load_source_registry(profile: str | None = None) -> list[dict[str, str]]:
    if (profile or rag_profile()) == "cloud_demo":
        return [
            {"document_id": note["id"], "crop": note["crop"],
             "document_title": note["title"], "publisher": note["publisher"],
             "source_url": note["url"], "topics": note["topics"],
             "review_status": CLOUD_REVIEW_STATUS,
             "license_status": "original_summary_not_source_document",
             "local_file": "rag/cloud_demo/notes.json"}
            for note in load_cloud_notes()
        ]
    return _load_csv(REGISTRY_PATH)


def load_crop_coverage() -> list[dict[str, str]]:
    return _load_csv(COVERAGE_PATH)
