
from pathlib import Path
import csv
from pypdf import PdfReader

# Project directories
BASE_DIR = Path(__file__).resolve().parent
DOCUMENTS_DIR = BASE_DIR / "documents"
OUTPUT_DIR = BASE_DIR / "extracted"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

report = []

pdf_files = sorted(DOCUMENTS_DIR.rglob("*.pdf"))

if not pdf_files:
    print("No PDF files found.")
    raise SystemExit(1)

print(f"Found {len(pdf_files)} PDF files.\n")

for pdf_path in pdf_files:
    crop = pdf_path.parent.name
    output_name = f"{crop}__{pdf_path.stem}.txt"
    output_path = OUTPUT_DIR / output_name

    try:
        reader = PdfReader(str(pdf_path))

        page_texts = []
        empty_pages = 0

        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""

            if not text.strip():
                empty_pages += 1

            page_texts.append(
                f"\n\n========== PAGE {page_number} ==========\n\n"
                f"{text.strip()}"
            )

        extracted_text = (
            f"SOURCE FILE: {pdf_path.name}\n"
            f"CROP CATEGORY: {crop}\n"
            f"TOTAL PAGES: {len(reader.pages)}\n"
            + "".join(page_texts)
        )

        output_path.write_text(
            extracted_text,
            encoding="utf-8"
        )

        character_count = len(extracted_text)

        report.append({
            "crop": crop,
            "source_pdf": pdf_path.name,
            "pages": len(reader.pages),
            "characters": character_count,
            "empty_pages": empty_pages,
            "status": "success"
        })

        print(f"SUCCESS: {pdf_path.name}")
        print(f"  Pages: {len(reader.pages)}")
        print(f"  Characters: {character_count}")
        print(f"  Empty pages: {empty_pages}\n")

    except Exception as error:
        report.append({
            "crop": crop,
            "source_pdf": pdf_path.name,
            "pages": 0,
            "characters": 0,
            "empty_pages": 0,
            "status": f"failed: {error}"
        })

        print(f"FAILED: {pdf_path.name}")
        print(f"  Error: {error}\n")

# Save extraction report
report_path = OUTPUT_DIR / "extraction_report.csv"

with report_path.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=[
            "crop",
            "source_pdf",
            "pages",
            "characters",
            "empty_pages",
            "status"
        ]
    )
    writer.writeheader()
    writer.writerows(report)

print("=" * 45)
print("PDF EXTRACTION COMPLETED")
print(f"Successful: {sum(r['status'] == 'success' for r in report)}")
print(f"Failed: {sum(r['status'] != 'success' for r in report)}")
print(f"Output folder: {OUTPUT_DIR}")
print(f"Report: {report_path}")
