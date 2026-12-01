FROM python:3.11-slim

# Cap CPU threads for a laptop Core i5 (avoids RAM/CPU spikes during inference)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=2 \
    MKL_NUM_THREADS=2 \
    TORCH_NUM_THREADS=2

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# PyTorch, CPU version only (much smaller than the default download, which includes GPU libraries)
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# Other Python packages
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# spaCy English model used by the feature extractor (pinned to match training: en_core_web_sm 3.8.0)
RUN pip install --no-cache-dir https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl

# Copy source code (the model files in ./models are NOT copied, see .dockerignore: they are mounted by docker-compose)
COPY . .

ENV MODEL_DIR=/app/models/roberta_features_model
EXPOSE 8000

# One worker only: multiple workers would duplicate RoBERTa in RAM
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
