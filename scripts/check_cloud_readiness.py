"""Check configured cloud demo prerequisites without uploading data or calling an API.

Run python -m scripts.check_cloud_readiness from the repository root.
"""
import os
import sys

from services.rag import RAGIndex
from services.postgres import database_backend, PostgresSettings
from services.database import DatabaseUnavailableError
from services.knowledge_base import rag_profile
from tools.model_client import model_backend, model_label


def main() -> int:
    blockers = []
    if model_backend() != "gemini":
        blockers.append("Select ANNRAKSHA_MODEL_BACKEND=gemini for cloud inference.")
    if not os.getenv("GEMINI_API_KEY", "").strip():
        blockers.append("Set GEMINI_API_KEY privately in the deployment environment.")
    if os.getenv("ANNRAKSHA_HOSTED_DEMO", "").lower() not in {"1", "true", "yes"}:
        blockers.append("Enable ANNRAKSHA_HOSTED_DEMO=true.")
    if not os.getenv("ANNRAKSHA_DEMO_ALLOWED_EMAILS", "").strip():
        blockers.append("Specify approved Google accounts privately.")
    if os.getenv("ANNRAKSHA_DEV_MODE", "").lower() in {"1", "true", "yes"}:
        blockers.append("Disable development login before publishing.")
    try:
        if rag_profile() != "cloud_demo":
            blockers.append("Select ANNRAKSHA_RAG_PROFILE=cloud_demo; do not upload private local PDFs.")
        else:
            with RAGIndex(":memory:", profile="cloud_demo") as index:
                index.rebuild()
                chunks = index.list_chunks()
                if not chunks:
                    blockers.append("Cloud demo knowledge index is empty.")
                else:
                    print(f"Cloud demo evidence: {len(chunks)} notes across {len({c.crop for c in chunks})} crops.")
    except (OSError, ValueError) as error:
        blockers.append(f"Knowledge profile unavailable: {error}")
    try:
        backend = database_backend()
        if backend == "postgres":
            PostgresSettings.from_environment()
        print("Case database:", backend, "(configuration only; connection not tested)")
    except DatabaseUnavailableError:
        blockers.append("Persistent database configuration incomplete or invalid.")
    print("Configured inference:", model_label())
    for blocker in blockers:
        print("BLOCKER:", blocker)
    print("Manual gates: expert review of notes, OAuth callback, private demo access, provider quota/privacy, and durable storage.")
    print("No API requests or uploads performed.")
    return int(bool(blockers))


if __name__ == "__main__":
    sys.exit(main())
