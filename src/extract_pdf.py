#!/usr/bin/env python3
"""Simple PDF extraction utility.

Features:
- extract per-page text to files
- produce a combined `full_text.txt`
- extract simple images found on pages
- save metadata to `metadata.txt`
- optional OCR (requires `pytesseract` and tesseract installed)

Usage: python -m src.extract_pdf --input B2B_Connect_Motorrad_1-Pager_reference.pdf --outdir outputs
"""
from pathlib import Path
import argparse
import logging
import sys

try:
    import pdfplumber
except Exception as e:
    print("pdfplumber is required. Install from requirements.txt", file=sys.stderr)
    raise

from PyPDF2 import PdfReader
from PIL import Image

try:
    import pytesseract
    OCR_AVAILABLE = True
except Exception:
    OCR_AVAILABLE = False


def extract_text_and_images(pdf_path, outdir, ocr=False):
    pdf_path = Path(pdf_path)
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    if not pdf_path.exists():
        logging.error(f"File not found: {pdf_path}")
        return False

    full_text = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                # If requested, and no text found, try OCR
                if ocr and (not text.strip()):
                    if OCR_AVAILABLE:
                        im = page.to_image(resolution=200).original
                        try:
                            text = pytesseract.image_to_string(im)
                        except Exception as e:
                            logging.warning(f"OCR failed on page {idx}: {e}")
                    else:
                        logging.warning("OCR requested but pytesseract not available")

                full_text.append(text)
                page_file = outdir / f"page_{idx:03}.txt"
                page_file.write_text(text, encoding="utf-8")

                # extract images (simple approach)
                images = page.images or []
                for j, img in enumerate(images, start=1):
                    try:
                        # pdfplumber stores coordinates; use crop to extract
                        x0, top, x1, bottom = img.get("x0"), img.get("top"), img.get("x1"), img.get("bottom")
                        if None in (x0, top, x1, bottom):
                            continue
                        bbox = (x0, top, x1, bottom)
                        pil = page.crop(bbox).to_image(resolution=150).original
                        img_path = outdir / f"page_{idx:03}_img_{j}.png"
                        pil.save(img_path)
                    except Exception as e:
                        logging.debug(f"Could not extract image on page {idx}: {e}")

    except Exception as e:
        logging.error(f"Failed to process PDF: {e}")
        return False

    (outdir / "full_text.txt").write_text("\n\n".join(full_text), encoding="utf-8")
    return True


def extract_metadata(pdf_path, outdir):
    pdf_path = Path(pdf_path)
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    try:
        reader = PdfReader(str(pdf_path))
        info = reader.metadata
        metadata = {}
        if info:
            for k, v in info.items():
                key = k.lstrip("/")
                metadata[key] = v
        lines = [f"{k}: {v}" for k, v in metadata.items()]
        (outdir / "metadata.txt").write_text("\n".join(lines), encoding="utf-8")
        return True
    except Exception as e:
        logging.error(f"Failed to read metadata: {e}")
        return False


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Extract text/images/metadata from a PDF")
    p.add_argument("--input", "-i", required=True, help="Input PDF file")
    p.add_argument("--outdir", "-o", default="outputs", help="Output directory")
    p.add_argument("--ocr", action="store_true", help="Run OCR on pages with no text (requires pytesseract)")
    return p.parse_args(argv)


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args(argv)
    ok1 = extract_text_and_images(args.input, args.outdir, ocr=args.ocr)
    ok2 = extract_metadata(args.input, args.outdir)
    if ok1 and ok2:
        logging.info(f"Extraction completed. Outputs in {args.outdir}")
        return 0
    else:
        logging.error("Extraction failed (see messages above)")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
