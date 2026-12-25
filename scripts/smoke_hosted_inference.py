"""Optional two-call hosted smoke test. Synthetic inputs only; uses provider quota.

Run with a privately configured GEMINI_API_KEY and ANNRAKSHA_MODEL_BACKEND=gemini:
    python -m scripts.smoke_hosted_inference
"""
import struct
import zlib

from tools.model_client import create_model_client, model_backend, model_label
from tools.schemas import InvestigationDraft, VisualObservationResult


def sample_png() -> bytes:
    # Generate a tiny synthetic yellow/green color pattern, no farm imagery.
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data) & 0xffffffff)
    pixels = b"".join(b"\0" + b"\xff\xff\x00" * 16 + b"\x00\x80\x00" * 16 for _ in range(32))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(pixels))
            + chunk(b"IEND", b""))


def main():
    if model_backend() != "gemini":
        raise SystemExit("Select the hosted Gemini backend explicitly before running this test.")
    client = create_model_client()
    print("Testing", model_label(), "with two synthetic requests (no personal data).")
    vision = client.generate_structured(
        "This is a synthetic color pattern, not a crop photo. Describe only visible colors, no diagnosis.",
        VisualObservationResult, images=[sample_png()],
    )
    print("Vision schema accepted:", vision.model_dump_json())
    print("Vision metrics:", client.last_metrics)
    draft = client.generate_structured(
        "Synthetic crop test only: tomato, no real evidence, no diagnosis. "
        "Return an empty possible_causes list and one missing-information item and question.",
        InvestigationDraft,
    )
    print("Investigation draft schema accepted:", draft.model_dump_json())
    print("Draft metrics:", client.last_metrics)
    print("Schema smoke test passed. This does not establish agricultural accuracy or deployment readiness.")


if __name__ == "__main__":
    main()
