import csv
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
REGISTRY_PATH = BASE_DIR / "rag" / "metadata" / "source_registry.csv"
COVERAGE_PATH = BASE_DIR / "rag" / "metadata" / "crop_coverage_matrix.csv"


def _load_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required CSV not found: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def load_source_registry() -> list[dict[str, str]]:
    return _load_csv(REGISTRY_PATH)


def load_crop_coverage() -> list[dict[str, str]]:
    return _load_csv(COVERAGE_PATH)
