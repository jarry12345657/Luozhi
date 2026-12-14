from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import wave
from dataclasses import replace
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import Config, app_base_dir, refine_text, transcribe  # noqa: E402


def normalize_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[\s，。！？；：、,.!?;:]+", "", text)
    return text


def edit_distance(left: str, right: str) -> int:
    if left == right:
        return 0
    prev = list(range(len(right) + 1))
    for i, c1 in enumerate(left, 1):
        curr = [i]
        for j, c2 in enumerate(right, 1):
            curr.append(
                min(
                    prev[j] + 1,
                    curr[j - 1] + 1,
                    prev[j - 1] + (c1 != c2),
                )
            )
        prev = curr
    return prev[-1]


def cer(reference: str, hypothesis: str) -> float | None:
    ref = normalize_text(reference)
    hyp = normalize_text(hypothesis)
    if not ref:
        return None
    return edit_distance(ref, hyp) / len(ref)


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def parse_case(value: str) -> tuple[Path, str]:
    if "|" in value:
        path, expected = value.split("|", 1)
        return Path(path), expected
    return Path(value), ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark ASR and LLM correction latency.")
    parser.add_argument(
        "--case",
        action="append",
        required=True,
        help="Audio case as path.wav or path.wav|expected text. Can be repeated.",
    )
    parser.add_argument("--models", default="", help="ASR model IDs; defaults to the configured model.")
    parser.add_argument("--language", default=None)
    parser.add_argument("--skip-refine", action="store_true")
    parser.add_argument("--csv", default="")
    parser.add_argument("--json", default="")
    args = parser.parse_args()

    load_dotenv(app_base_dir() / ".env", encoding="utf-8-sig")
    base_config = Config.from_env()
    cases = [parse_case(item) for item in args.case]
    models = [item.strip() for item in args.models.split(",") if item.strip()] or [base_config.asr_model]

    rows = []
    for model in models:
        config = replace(base_config, asr_model=model)
        if args.language:
            config = replace(config, asr_language=args.language)
        for audio_path, expected in cases:
            audio_path = audio_path.resolve()
            duration = wav_duration(audio_path)

            total_start = time.perf_counter()
            asr_start = time.perf_counter()
            error = ""
            try:
                raw = transcribe(audio_path, config)
            except Exception as exc:
                raw = ""
                error = "asr:" + type(exc).__name__
            asr_seconds = time.perf_counter() - asr_start

            refined = ""
            refine_seconds = 0.0
            if not args.skip_refine and raw:
                refine_start = time.perf_counter()
                try:
                    refined = refine_text(raw, config)
                except Exception as exc:
                    error = "llm:" + type(exc).__name__
                refine_seconds = time.perf_counter() - refine_start

            total_seconds = time.perf_counter() - total_start
            row = {
                "audio": str(audio_path),
                "duration_s": round(duration, 3),
                "model": model,
                "provider": config.asr_provider,
                "error": error,
                "language": config.asr_language,
                "asr_s": round(asr_seconds, 3),
                "refine_s": round(refine_seconds, 3),
                "total_s": round(total_seconds, 3),
                "rtf": round(asr_seconds / duration, 3) if duration else None,
                "expected": expected,
                "raw": raw,
                "refined": refined,
                "raw_cer": None if not normalize_text(expected) else round(cer(expected, raw), 4),
                "refined_cer": None if not normalize_text(expected) or not refined else round(cer(expected, refined), 4),
            }
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False, indent=2))

    if args.csv:
        csv_path = Path(args.csv)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else [])
            writer.writeheader()
            writer.writerows(rows)

    if args.json:
        json_path = Path(args.json)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    if any(row["error"] for row in rows):
        sys.exit(1)


if __name__ == "__main__":
    main()
