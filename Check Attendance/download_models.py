"""Fetch the ArcFace w600k_r50 (512-d) ONNX model used by face_utils.py.

The file is 166 MB, above GitHub's 100 MB limit, so it is git-ignored.
Run once after cloning: python download_models.py
"""
import sys
import urllib.request
from pathlib import Path

URL = "https://huggingface.co/immich-app/buffalo_l/resolve/main/recognition/model.onnx"
DEST = Path(__file__).resolve().parent / "src" / "cascades" / "arcface_w600k_r50.onnx"


def main():
    if DEST.exists() and DEST.stat().st_size > 100_000_000:
        print(f"[OK] Model already present: {DEST}")
        return
    DEST.parent.mkdir(parents=True, exist_ok=True)
    print(f"[INFO] Downloading {URL}")
    print(f"[INFO] -> {DEST} (~166 MB)")
    urllib.request.urlretrieve(URL, DEST)
    size_mb = DEST.stat().st_size / 1_000_000
    if size_mb < 100:
        print(f"[ERROR] Downloaded file is only {size_mb:.1f} MB - download looks truncated.")
        sys.exit(1)
    print(f"[OK] Downloaded {size_mb:.1f} MB")


if __name__ == "__main__":
    main()
