"""NER extraction helper using a resume-specific model.

This script uses the Hugging Face Transformers pipeline to run
`yashpwr/resume-ner-bert-v2` on extracted text (e.g. from
`outputs/full_text.txt`) and prints aggregated SKILLS and EDUCATION entities.

Usage:
    python -m src.ner_extract --input outputs/full_text.txt

Requirements:
    pip install transformers torch

Notes:
 - The first run will download the model from Hugging Face.
 - If you are behind a firewall or using private models, configure HF token/login.
"""
from pathlib import Path
import argparse
import json
import logging
from collections import defaultdict

try:
    from transformers import pipeline
except Exception as e:
    raise SystemExit("transformers is required. Install with: pip install transformers torch")


def load_text(input_path: Path) -> str:
    if input_path.exists():
        return input_path.read_text(encoding="utf-8")
    else:
        raise FileNotFoundError(f"Input file not found: {input_path}")


def aggregate_entities(ner_results):
    """Normalize and aggregate NER results into categories.

    The resume model returns grouped entities. We detect types containing
    'skill' and 'edu' (case-insensitive) and collect their text. This is
    intentionally permissive to work with different label namings.
    """
    buckets = defaultdict(list)
    for ent in ner_results:
        label = ent.get("entity_group") or ent.get("entity") or ""
        word = ent.get("word") or ent.get("text") or ent.get("entity")
        if not word:
            continue
        lbl = label.lower()
        if "skill" in lbl:
            buckets["skills"].append(word.strip())
        elif "edu" in lbl or "degree" in lbl or "qualification" in lbl or "school" in lbl or "univ" in lbl:
            buckets["education"].append(word.strip())
        else:
            # keep other detected entity types as generic
            buckets[lbl].append(word.strip())

    # deduplicate while preserving order
    for k, arr in list(buckets.items()):
        seen = set()
        dedup = []
        for x in arr:
            key = x.lower()
            if key in seen:
                continue
            seen.add(key)
            dedup.append(x)
        buckets[k] = dedup
    return buckets


def run_ner(text: str, model_name: str = "yashpwr/resume-ner-bert-v2"):
    logging.info(f"Loading model {model_name} (this may download weights)...")
    nlp = pipeline("ner", model=model_name, grouped_entities=True)
    logging.info("Running NER pipeline...")
    return nlp(text)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Run resume NER to extract skills and education")
    p.add_argument("--input", "-i", required=True, help="Text file to analyze (e.g. outputs/full_text.txt)")
    p.add_argument("--model", default="yashpwr/resume-ner-bert-v2", help="Hugging Face model to use")
    p.add_argument("--json", action="store_true", help="Output JSON to stdout")
    return p.parse_args(argv)


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args(argv)
    input_path = Path(args.input)
    try:
        text = load_text(input_path)
    except FileNotFoundError as e:
        logging.error(e)
        return 2

    ner_res = run_ner(text, model_name=args.model)
    buckets = aggregate_entities(ner_res)

    if args.json:
        print(json.dumps(buckets, ensure_ascii=False, indent=2))
    else:
        print("\nDetected SKILLS:")
        for s in buckets.get("skills", []):
            print(f" - {s}")

        print("\nDetected EDUCATION:")
        for e in buckets.get("education", []):
            print(f" - {e}")

        # optionally show other entity groups
        others = {k: v for k, v in buckets.items() if k not in ("skills", "education")}
        if others:
            print("\nOther detected entity groups:")
            for k, v in others.items():
                print(f"{k}: {', '.join(v)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
