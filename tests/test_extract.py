import shutil
from pathlib import Path

from src.extract_pdf import extract_text_and_images


def test_nonexistent_pdf():
    outdir = Path("tmp_out_test")
    if outdir.exists():
        shutil.rmtree(outdir)

    ok = extract_text_and_images("this_file_does_not_exist_12345.pdf", outdir)
    # expect False when file doesn't exist
    assert ok is False
