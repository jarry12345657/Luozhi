import argparse
import os
from pathlib import Path

from huggingface_hub import snapshot_download


def main() -> None:
    parser = argparse.ArgumentParser(description="Download faster-whisper model for packaging.")
    parser.add_argument("--model", default=os.getenv("ASR_MODEL", "base"), help="Systran model suffix, e.g. base or small")
    parser.add_argument("--output", default="models")
    args = parser.parse_args()

    repo_id = f"Systran/faster-whisper-{args.model}"
    output_dir = Path(args.output) / f"faster-whisper-{args.model}"
    output_dir.mkdir(parents=True, exist_ok=True)

    snapshot_download(
        repo_id=repo_id,
        local_dir=output_dir,
        allow_patterns=["config.json", "model.bin", "tokenizer.json", "vocabulary.*", "preprocessor_config.json"],
    )
    print(f"Downloaded {repo_id} to {output_dir.resolve()}")


if __name__ == "__main__":
    main()
