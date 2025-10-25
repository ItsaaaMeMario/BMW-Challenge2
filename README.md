# PDF Document Extraction Project
First Commit
Kurzanleitung zum Extrahieren von Text, Bildern und Metadaten aus PDFs.

Voraussetzungen
- Python 3.10+ empfohlen
- Installiere Abhängigkeiten:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Optional: Für OCR installiere tesseract (macOS, Homebrew):

```bash
brew install tesseract
```

Benutzung

Einfaches Extrahieren (Text + Bilder + Metadaten):

```bash
python -m src.extract_pdf --input B2B_Connect_Motorrad_1-Pager_reference.pdf --outdir outputs
```

Mit OCR (falls Seiten keine eingebetteten Texte enthalten):

```bash
python -m src.extract_pdf --input scanned.pdf --outdir outputs --ocr
```

Ausgabe
- `outputs/full_text.txt` — gesamter extrahierter Text
- `outputs/page_001.txt`, `page_002.txt`, ... — per Seite
- `outputs/page_001_img_1.png`, ... — gefundene Bilder
- `outputs/metadata.txt` — PDF Metadaten (sofern vorhanden)

Test

Ein einfacher Test existiert in `tests/test_extract.py`. Du kannst ihn mit pytest ausführen (optional):

```bash
pip install pytest
pytest -q
```

Hinweise
- Dieses Projekt zielt auf zuverlässige Text-Extraktion mit `pdfplumber`. Bei gescannten PDF-Dateien ist OCR nötig.
- Die Bild-Extraktion ist eine einfache Heuristik und kann je nach PDF komplexer Bilder fehlschlagen.

NER (Skills & Education)
------------------------

Du kannst die extrahierten Texte (z. B. `outputs/full_text.txt`) mit einem spezialisierten NER-Modell für Lebensläufe analysieren. Dieses Repo enthält `src/ner_extract.py`, das `yashpwr/resume-ner-bert-v2` verwendet (Hugging Face).

Beispiel: analysiere die extrahierten Texte und zeige gefundene Skills und Education-Einträge

```bash
# erstelle/aktiviere die venv und installiere deps (einschließlich transformers, torch)
source .venv/bin/activate
pip install -r requirements.txt

# NER ausführen (dies lädt das Modell beim ersten Lauf herunter)
python -m src.ner_extract --input outputs/full_text.txt

# JSON-Ausgabe
python -m src.ner_extract --input outputs/full_text.txt --json
```

Hinweis: Das Herunterladen des Modells benötigt Internetzugang. Falls du hinter einem Proxy arbeitest oder private Modelle nutzen willst, konfiguriere die Hugging Face CLI (`huggingface-cli login`) oder setze Umgebungsvariablen entsprechend.
