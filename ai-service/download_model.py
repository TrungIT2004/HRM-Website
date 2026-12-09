#!/usr/bin/env python3
"""Tải model HuggingFace vào /app/models ngay lúc build image.

Nhờ vậy container không cần bind mount /app/models từ host nữa.
google/embeddinggemma-300m là repo gated -> cần token đã accept license:
    DOCKER_BUILDKIT=1 docker build --secret id=hf_token,src=hf_token.txt -t ...
Token đọc từ /run/secrets/hf_token hoặc env HF_TOKEN.
"""
import os

from huggingface_hub import snapshot_download

MODELS = [
    ("google/embeddinggemma-300m", "/app/models/embeddinggemma-300m"),
    ("AITeamVN/Vietnamese_Reranker", "/app/models/Vietnamese_Reranker"),
]


def main():
    secret_path = "/run/secrets/hf_token"
    token = open(secret_path).read().strip() if os.path.exists(secret_path) else os.getenv("HF_TOKEN")
    if not token:
        raise RuntimeError(
            "HF_TOKEN not found. Pass it with --secret id=hf_token,src=<file> "
            "or set HF_TOKEN env var."
        )

    for repo_id, local_dir in MODELS:
        print(f"Downloading {repo_id} -> {local_dir}...")
        snapshot_download(repo_id=repo_id, token=token, local_dir=local_dir)
        print(f"Done: {repo_id}")


if __name__ == "__main__":
    main()
