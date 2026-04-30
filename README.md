# PDF to Markdown

A robust CLI tool to convert PDF documents to Markdown format.

## Features
- **Smart Detection**: Automatically detects text-based vs scanned PDFs.
- **High-Quality OCR**: Uses `marker-pdf` (Surya) for complex layouts, tables, and equations.
- **Fast Fallback**: Uses `tesseract` for quick plain-text extraction when `marker` is unavailable.
- **Batch Processing**: Handle multiple files at once.
- **Image Extraction**: Extract embedded images or OCR page snapshots.

## Installation

### Dependencies

```bash
pip install pymupdf pymupdf4llm
# For OCR support:
pip install marker-pdf  # High quality (Recommended)
# OR
pip install pytesseract pdf2image  # Fast fallback
```

## Usage

```bash
# Convert a single PDF
python pdf_to_markdown.py report.pdf -o output.md

# Check environment
python pdf_to_markdown.py --check

# Force OCR
python pdf_to_markdown.py report.pdf --ocr

# Batch processing
python pdf_to_markdown.py ./pdfs/*.pdf -o ./output/
```

## License
MIT
