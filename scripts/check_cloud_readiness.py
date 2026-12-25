"""Check configured cloud demo prerequisites without uploading data or calling an API.

Run python -m scripts.check_cloud_readiness from the repository root.
"""
import os
import sys

from services.rag import EXTRACTED_DIR, RAG_SOURCE_SPECS
from tools.model_client import model_backend, model_label


def main() -> int:
    blockers = []
    if model_backend() != "gemini":
        blockers.append("Select ANNRAKSHA_MODEL_BACKEND=gemini for cloud inference.")
    if not os.getenv("GEMINI_API_KEY", "").strip():
        blockers.append("Set GEMINI_API_KEY privately in the deployment environment.")
    if os.getenv("ANNRAKSHA_DEV_MODE", "").lower() in {"1", "true", "yes"}:
        blockers.append("Disable development login before publishing.")
    missing = [spec.extracted_file for spec in RAG_SOURCE_SPECS if not (EXTRACTED_DIR / spec.extracted_file).is_file()]
    if missing:
        blockers.append("Missing RAG corpus files: " + ", ".join(missing))
    print("Configured inference:", model_label())
    for blocker in blockers:
        print("BLOCKER:", blocker)
    print("Manual gates: verify approved corpus rights, OAuth callback, private demo access, provider quota/privacy, and durable storage.")
    print("No API requests or uploads performed.")
    return int(bool(blockers))


if __name__ == "__main__":
    sys.exit(main())
