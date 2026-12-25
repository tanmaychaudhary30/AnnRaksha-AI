from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3
from typing import Iterator

from services.knowledge_base import (load_source_registry, load_cloud_notes, rag_profile, CLOUD_REVIEW_STATUS)
from tools.schemas import EvidenceChunk, SupportedCrop


BASE_DIR = Path(__file__).resolve().parents[1]
EXTRACTED_DIR = BASE_DIR / "rag" / "extracted"
DEFAULT_RAG_DB = BASE_DIR / "rag" / "rag_index.sqlite3"

RAW_PAGE_MARKER = re.compile(r"========== PAGE (\d+) ==========")
SUPPLEMENTARY_PAGE_MARKER = re.compile(r"===== PAGE (\d+) =====")
CLEANED_PAGE_MARKER = re.compile(
    r"===== ORIGINAL PDF PAGE (\d+) ====="
)
SINGLE_PAGE_MARKER = re.compile(r"PDF PAGE: (\d+)")
UNCERTAIN_BLOCK = re.compile(
    r"\[UNCERTAIN:[^\]]*\]",
    flags=re.DOTALL,
)


@dataclass(frozen=True)
class RAGSourceSpec:
    source_id: str
    extracted_file: str
    cleaned: bool = False
    excluded_pages: frozenset[int] = frozenset()


RAG_SOURCE_SPECS = (
    RAGSourceSpec("RICE-001", "rice__rice.txt"),
    RAGSourceSpec(
        "RICE-002",
        "icar_ccari_rice_disease_management.txt",
        excluded_pages=frozenset(range(23, 26)),
    ),
    RAGSourceSpec(
        "RICE-002",
        "icar_ccari_rice_disease_management.cleaned.txt",
        cleaned=True,
    ),
    RAGSourceSpec("WHEAT-001", "wheat__wheat.txt"),
    RAGSourceSpec("TOMATO-001", "tomato__tomato_ipm_icar.txt"),
    RAGSourceSpec("TOMATO-002", "tomato__tomato.txt"),
    RAGSourceSpec("MAIZE-001", "maize__maize.txt"),
    RAGSourceSpec(
        "MAIZE-002",
        "tnau_maize_fall_armyworm.cleaned.txt",
        cleaned=True,
    ),
    RAGSourceSpec("CHICKPEA-001", "chickpea__chickpea.txt"),
    RAGSourceSpec(
        "CHICKPEA-002",
        "icrisat_chickpea_wilt_diagnosis.txt",
        excluded_pages=frozenset(range(37, 41)),
    ),
    RAGSourceSpec(
        "CHICKPEA-002",
        "icrisat_chickpea_wilt_diagnosis.cleaned.txt",
        cleaned=True,
    ),
    RAGSourceSpec("MUSTARD-001", "mustard__mustard.txt"),
)


def _source_metadata(profile: str = "local") -> dict[str, dict[str, str]]:
    return {
        row["document_id"]: row
        for row in load_source_registry(profile)
    }


def _page_marker(extracted_file: str) -> re.Pattern[str]:
    if extracted_file == "tnau_maize_fall_armyworm.cleaned.txt":
        return SINGLE_PAGE_MARKER
    if extracted_file.endswith(".cleaned.txt"):
        return CLEANED_PAGE_MARKER
    if extracted_file.startswith(
        ("icar_ccari_", "icrisat_")
    ):
        return SUPPLEMENTARY_PAGE_MARKER
    return RAW_PAGE_MARKER


def parse_page_text(
    text: str,
    *,
    extracted_file: str,
) -> Iterator[tuple[int, str]]:
    marker = _page_marker(extracted_file)
    matches = list(marker.finditer(text))

    for index, match in enumerate(matches):
        page_number = int(match.group(1))
        start = match.end()
        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(text)
        )
        yield page_number, text[start:end].strip()


def strip_uncertain_blocks(text: str) -> str:
    paragraphs = re.split(r"\n\s*\n", text)
    reliable = [
        paragraph
        for paragraph in paragraphs
        if "[UNCERTAIN:" not in paragraph
    ]
    return UNCERTAIN_BLOCK.sub("", "\n\n".join(reliable)).strip()


def chunk_page_text(
    text: str,
    *,
    max_chars: int = 1400,
    overlap_chars: int = 160,
) -> list[str]:
    normalized = " ".join(text.split())
    if not normalized:
        return []
    if len(normalized) <= max_chars:
        return [normalized]

    chunks = []
    start = 0
    while start < len(normalized):
        end = min(start + max_chars, len(normalized))
        if end < len(normalized):
            cut = normalized.rfind(" ", start, end)
            if cut > start:
                end = cut
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(normalized):
            break
        start = max(end - overlap_chars, start + 1)

    return chunks


def _build_fts_query(query: str) -> str:
    terms = re.findall(r"[A-Za-z0-9]+", query)
    if not terms:
        raise ValueError("A retrieval query must contain searchable text.")
    return " AND ".join(f'"{term}"' for term in terms)


# Narrow, explicit symptom vocabulary for the first retrieval milestone.
# Do not use unrestricted prefixes: "yellow*" also matches insect coloration,
# and "wilt*" can match disease lists instead of descriptions of symptoms.
_CASE_SYMPTOM_GROUPS = (
    (
        re.compile(r"\b(?:yellow|yellowing|yellowed|chlorosis|chlorotic)\b", re.I),
        (
            "yellowing", "chlorosis", "chlorotic", "yellow leaves",
            "yellow leaf", "yellow foliage", "leaves turning yellow",
            "leaves turn yellow", "leaf yellowing",
        ),
    ),
    (
        re.compile(r"\b(?:wilt|wilting|wilted|wilts)\b", re.I),
        (
            "wilting", "wilted", "wilts", "leaves wilt", "plants wilt",
        ),
    ),
)
_CASE_STOP_WORDS = frozenset(
    "a an and are as at be been being but by can could did do does for from "
    "had has have how i in is it its my of on or our that the their them "
    "there these they this those to was we were what when where which who "
    "will with would you your".split()
)


def _build_case_fts_query(query: str, symptom_query: str) -> str | None:
    # Expand only known symptom concepts explicitly mentioned in the farmer's
    # symptom description. Other context still reaches the model unchanged.
    variants = dict.fromkeys(
        phrase
        for pattern, phrases in _CASE_SYMPTOM_GROUPS
        if pattern.search(symptom_query)
        for phrase in phrases
    )
    if variants:
        return " OR ".join(f'"{phrase}"' for phrase in variants)

    # Conservative fallback for other English queries. This does not implement
    # Hindi-to-English translation, semantic relevance, or negation detection.
    terms = dict.fromkeys(
        term for term in re.findall(r"[a-z0-9]+", query.lower())
        if term not in _CASE_STOP_WORDS and not term.isdigit()
    )
    if not terms:
        return None
    return " AND ".join(f'"{term}"' for term in terms)


class RAGIndex:
    def __init__(
        self,
        db_path: str | Path | None = None,
        *, profile: str | None = None,
    ) -> None:
        self.profile = profile or rag_profile()
        if self.profile not in {"local", "cloud_demo"}:
            raise ValueError("Invalid RAG profile.")
        if db_path is None:
            db_path = ":memory:" if self.profile == "cloud_demo" else DEFAULT_RAG_DB
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(self.db_path))
        self._initialize()

    def _initialize(self) -> None:
        self._connection.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS rag_chunks_fts USING fts5(
                source_id UNINDEXED,
                crop UNINDEXED,
                document_name UNINDEXED,
                text,
                source_title UNINDEXED,
                publisher UNINDEXED,
                authors UNINDEXED,
                publication_date UNINDEXED,
                source_url UNINDEXED,
                topics UNINDEXED,
                review_status UNINDEXED,
                license_status UNINDEXED,
                page_start UNINDEXED,
                page_end UNINDEXED,
                cleaned UNINDEXED,
                uncertain UNINDEXED,
                tokenize='unicode61'
            )
            """
        )
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "RAGIndex":
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def _insert_chunk(self, chunk: EvidenceChunk) -> None:
        self._connection.execute(
            """
            INSERT INTO rag_chunks_fts (
                source_id, crop, document_name, text, source_title,
                publisher, authors, publication_date, source_url, topics,
                review_status, license_status, page_start, page_end,
                cleaned, uncertain
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                chunk.source_id,
                chunk.crop,
                chunk.document_name,
                chunk.text,
                chunk.source_title,
                chunk.publisher,
                chunk.authors,
                chunk.publication_date,
                chunk.source_url,
                chunk.topics,
                chunk.review_status,
                chunk.license_status,
                chunk.page_start,
                chunk.page_end,
                int(chunk.cleaned),
                int(chunk.uncertain),
            ),
        )

    def _ingest_spec(
        self,
        spec: RAGSourceSpec,
        metadata: dict[str, dict[str, str]],
    ) -> None:
        source = metadata[spec.source_id]
        source_path = EXTRACTED_DIR / spec.extracted_file
        if not source_path.is_file():
            raise FileNotFoundError(
                f"Required extracted text not found: {source_path}"
            )

        text = source_path.read_text(encoding="utf-8")
        document_name = Path(source["local_file"]).name

        for page_number, page_text in parse_page_text(
            text,
            extracted_file=spec.extracted_file,
        ):
            if page_number in spec.excluded_pages:
                continue

            reliable_text = strip_uncertain_blocks(page_text)
            if not reliable_text:
                continue

            for chunk_text in chunk_page_text(reliable_text):
                chunk = EvidenceChunk(
                    source_id=spec.source_id,
                    crop=source["crop"],
                    document_name=document_name,
                    source_title=source["document_title"],
                    publisher=source["publisher"],
                    authors=source["authors"],
                    publication_date=source["publication_date"],
                    source_url=source["source_url"],
                    topics=source["topics"],
                    review_status=source["review_status"],
                    license_status=source["license_status"],
                    page_start=page_number,
                    page_end=page_number,
                    text=chunk_text,
                    cleaned=spec.cleaned,
                    uncertain=False,
                )
                self._insert_chunk(chunk)

    def rebuild(
        self,
        source_ids: list[str] | None = None,
    ) -> None:
        metadata = _source_metadata(self.profile)
        selected = set(source_ids) if source_ids else None
        if selected:
            unknown = selected - set(metadata)
            if unknown:
                raise ValueError(
                    f"Unknown source IDs: {', '.join(sorted(unknown))}"
                )

        if self.profile == "cloud_demo":
            # Each note is an original summary of a linked web source, not a PDF
            # excerpt. The required numeric page field is the note's section 1.
            chunks = [
                EvidenceChunk(source_id=note["id"], crop=note["crop"],
                              document_name="AnnRaksha cloud demo note",
                              source_title=note["title"], publisher=note["publisher"],
                              authors="", publication_date="", source_url=note["url"],
                              topics=note["topics"], review_status=CLOUD_REVIEW_STATUS,
                              license_status="original_summary_not_source_document",
                              page_start=1, page_end=1, text=note["text"],
                              cleaned=False, uncertain=False)
                for note in load_cloud_notes()
                if selected is None or note["id"] in selected
            ]
            with self._connection:
                self._connection.execute("DELETE FROM rag_chunks_fts")
                for chunk in chunks:
                    self._insert_chunk(chunk)
            return
        self._connection.execute("DELETE FROM rag_chunks_fts")
        for spec in RAG_SOURCE_SPECS:
            if selected is not None and spec.source_id not in selected:
                continue
            self._ingest_spec(spec, metadata)
        self._connection.commit()

    def list_chunks(self) -> list[EvidenceChunk]:
        rows = self._connection.execute(
            """
            SELECT source_id, crop, document_name, text, source_title,
                   publisher, authors, publication_date, source_url, topics,
                   review_status, license_status, page_start, page_end,
                   cleaned, uncertain
            FROM rag_chunks_fts
            ORDER BY rowid
            """
        ).fetchall()
        return [
            EvidenceChunk(
                source_id=row[0],
                crop=row[1],
                document_name=row[2],
                text=row[3],
                source_title=row[4],
                publisher=row[5],
                authors=row[6],
                publication_date=row[7],
                source_url=row[8],
                topics=row[9],
                review_status=row[10],
                license_status=row[11],
                page_start=int(row[12]),
                page_end=int(row[13]),
                cleaned=bool(int(row[14])),
                uncertain=bool(int(row[15])),
            )
            for row in rows
        ]

    def retrieve(
        self,
        query: str,
        *,
        crop: SupportedCrop | None = None,
        limit: int = 5,
    ) -> list[EvidenceChunk]:
        if limit < 1:
            raise ValueError("limit must be at least 1.")

        return self._retrieve_fts(_build_fts_query(query), crop=crop, limit=limit)

    def retrieve_case_evidence(
        self,
        query: str,
        *,
        symptom_query: str,
        crop: SupportedCrop,
        limit: int = 3,
    ) -> list[EvidenceChunk]:
        """Return lexical candidate context, not confirmed diagnostic evidence."""
        if limit < 1:
            raise ValueError("limit must be at least 1.")
        fts_query = _build_case_fts_query(query, symptom_query)
        if self.profile == "cloud_demo":
            # Notes are short, symptom-specific and already restricted by crop.
            # Add only explicit observed symptom words (not arbitrary context).
            symptom_terms = {
                "curl": ("curl", "curled", "curling"), "droop": ("droop", "drooped", "drooping"),
                "spot": ("spot", "spots", "lesion", "lesions"),
                "hole": ("hole", "holes", "openings"), "whorl": ("whorl", "whorls"),
                "stripe": ("stripe", "stripes", "striped"), "pustule": ("pustule", "pustules"),
            }
            observed = set(re.findall(r"[a-z]+", symptom_query.lower()))
            variants = dict.fromkeys(term for terms in symptom_terms.values()
                                     if observed.intersection(terms) for term in terms)
            if variants:
                symptom_match = " OR ".join(f'"{term}"' for term in variants)
                fts_query = f"({fts_query}) OR ({symptom_match})" if fts_query else symptom_match
        if fts_query is None:
            return []
        return self._retrieve_fts(
            fts_query, crop=crop, limit=limit, exclude_uncertain=True,
        )

    def _retrieve_fts(
        self,
        fts_query: str,
        *,
        crop: SupportedCrop | None,
        limit: int,
        exclude_uncertain: bool = False,
    ) -> list[EvidenceChunk]:
        params: list[object] = [fts_query]
        sql = """
            SELECT source_id, crop, document_name, text, source_title,
                   publisher, authors, publication_date, source_url, topics,
                   review_status, license_status, page_start, page_end,
                   cleaned, uncertain
            FROM rag_chunks_fts
            WHERE rag_chunks_fts MATCH ?
        """

        if crop is not None:
            sql += " AND crop = ?"
            params.append(crop)

        if exclude_uncertain:
            sql += " AND uncertain = 0"
        sql += " ORDER BY bm25(rag_chunks_fts), rowid LIMIT ?"
        params.append(limit)

        rows = self._connection.execute(sql, params).fetchall()
        return [
            EvidenceChunk(
                source_id=row[0],
                crop=row[1],
                document_name=row[2],
                text=row[3],
                source_title=row[4],
                publisher=row[5],
                authors=row[6],
                publication_date=row[7],
                source_url=row[8],
                topics=row[9],
                review_status=row[10],
                license_status=row[11],
                page_start=int(row[12]),
                page_end=int(row[13]),
                cleaned=bool(int(row[14])),
                uncertain=bool(int(row[15])),
            )
            for row in rows
        ]
