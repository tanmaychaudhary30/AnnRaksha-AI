
from pathlib import Path
import csv
import pymupdf
import pytesseract

# Project directories
BASE_DIR = Path(__file__).resolve().parent
DOCUMENTS_DIR = BASE_DIR / "documents"
OUTPUT_DIR = BASE_DIR / "extracted"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# OCR settings
OCR_LANGUAGE = "eng"
RENDER_DPI = 250

# Find PDFs recursively
pdf_files = sorted(DOCUMENTS_DIR.rglob("*.pdf"))

report = []

print(f"Found {len(pdf_files)} PDF files.\n")

for pdf_path in pdf_files:

    crop = pdf_path.parent.name

    # Preserve the existing ICAR text extraction
    if pdf_path.name.lower() == "tomato_ipm_icar.pdf":
        print(f"SKIPPED (existing text): {pdf_path.name}\n")
        continue

    output_path = OUTPUT_DIR / f"{crop}__{pdf_path.stem}.txt"

    print(f"Processing: {pdf_path.name}")

    try:
        document = pymupdf.open(pdf_path)

        extracted_pages = []
        empty_pages = 0

        for page_number, page in enumerate(document, start=1):

            # Render PDF page as an image
            pix = page.get_pixmap(
                dpi=RENDER_DPI,
                colorspace=pymupdf.csGRAY,
                alpha=False
            )

            # Convert rendered image to PIL format
            from PIL import Image
            import io

            image = Image.open(
                io.BytesIO(pix.tobytes("png"))
            )

            # Recognize text using Tesseract
            page_text = pytesseract.image_to_string(
                image,
                lang=OCR_LANGUAGE,
                config="--psm 3"
            )

            if not page_text.strip():
                empty_pages += 1

            extracted_pages.append(
                f"\n\n========== PAGE {page_number} ==========\n\n"
                f"{page_text.strip()}"
            )

            print(
                f"  Page {page_number}/{len(document)} processed"
            )

        final_text = (
            f"SOURCE FILE: {pdf_path.name}\n"
            f"CROP CATEGORY: {crop}\n"
            f"TOTAL PAGES: {len(document)}\n"
            + "".join(extracted_pages)
        )

        output_path.write_text(
            final_text,
            encoding="utf-8"
        )

        report.append({
            "crop": crop,
            "source_pdf": pdf_path.name,
            "pages": len(document),
            "characters": len(final_text),
            "empty_pages": empty_pages,
            "status": "success"
        })

        print(f"SUCCESS: {output_path.name}")
        print(f"  Characters: {len(final_text)}")
        print(f"  Empty pages: {empty_pages}\n")

        document.close()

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


# Save OCR report separately
report_path = OUTPUT_DIR / "ocr_report.csv"

with report_path.open(
    "w",
    newline="",
    encoding="utf-8"
) as file:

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
print("OCR EXTRACTION COMPLETED")

print(
    "Successful:",
    sum(r["status"] == "success" for r in report)
)

print(
    "Failed:",
    sum(r["status"] != "success" for r in report)
)

print(f"Output folder: {OUTPUT_DIR}")
print(f"Report: {report_path}")
