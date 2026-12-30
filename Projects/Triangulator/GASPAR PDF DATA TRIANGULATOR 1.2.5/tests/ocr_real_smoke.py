"""Run real Tesseract against a synthetic scanned PDF on the configured machine."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
from learning import DocumentReader
from ocr12 import PRIMARY, detect

info=detect({"tesseract_path":PRIMARY},refresh=True)
assert info["selected"],info
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/"scan.pdf"
    with fitz.open() as source:
        page=source.new_page()
        page.insert_text((72,100),"GASPAR 12345",fontsize=28)
        image=page.get_pixmap(matrix=fitz.Matrix(2,2)).tobytes("png")
    with fitz.open() as target:
        page=target.new_page()
        page.insert_image(page.rect,stream=image)
        target.save(path)
    doc=DocumentReader({"tesseract_path":PRIMARY}).read(path)
    assert doc.pages[0].method=="OCR" and "12345" in doc.text and doc.pages[0].words,doc.pages[0]
print("Real Tesseract OCR PASS",info["version"],info["selected"])
