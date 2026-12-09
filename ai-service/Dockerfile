FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
# Note: libgl1-mesa-glx renamed to libgl1 in Debian 12 (trixie)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Install PyTorch CPU-only (force reinstall to override any CUDA version pulled by deps)
RUN pip install --no-cache-dir --no-deps --force-reinstall torch==2.5.1+cpu --index-url https://download.pytorch.org/whl/cpu && \
    pip uninstall -y -q nvidia-cublas nvidia-cuda-cccl nvidia-cuda-cupti nvidia-cuda-nvrtc nvidia-cuda-runtime nvidia-cuda-cccl nvidia-cudnn-cu13 nvidia-cufft nvidia-cufile nvidia-cusolver nvidia-cusparse nvidia-cusparselt-cu13 nvidia-nccl-cu13 nvidia-nvjitlink nvidia-nvshmem-cu13 nvidia-nvtx cuda-toolkit cuda-bindings cuda-pathfinder 2>/dev/null || true

# Smoke check: bắt lệch ABI (vd "operator torchvision::nms does not exist") ngay lúc build
# thay vì để container chết ở lúc khởi động.
RUN python -c "import torch, sentence_transformers; print('deps OK', torch.__version__)"

# Pull embedding + reranker models from HuggingFace into the image (no /app/models mount needed).
# google/embeddinggemma-300m is gated: pass --secret id=hf_token,src=<file>.
COPY download_model.py .
RUN --mount=type=secret,id=hf_token,required=false \
    HF_TOKEN="$(cat /run/secrets/hf_token 2>/dev/null || true)" \
    python download_model.py

# Copy source code
COPY . .

# Create uploads directory
RUN mkdir -p uploads/documents

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]