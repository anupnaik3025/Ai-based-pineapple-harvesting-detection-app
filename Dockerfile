FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PINEHARVEST_DATA_DIR=/app/data \
    PORT=7860

WORKDIR /app

# System libraries needed for OpenCV, Pillow, and Ultralytics CLIP
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install -r requirements.txt && \
    pip install --no-deps git+https://github.com/ultralytics/CLIP.git

COPY backend/ ./backend/
COPY frontend/ ./frontend/
COPY ml/__init__.py ml/features.py ml/prepare_and_train.py ml/detector.py ./ml/
COPY ml/models/pineapple_vision_artifacts.joblib ml/models/training_metrics.json ./ml/models/
COPY releases/PineHarvest.apk ./releases/PineHarvest.apk

# Pre-warm Vision AI weights during image build so runtime startup is fast
RUN python -c "from ml.detector import get_detector; get_detector()"

RUN mkdir -p /app/data && chmod 777 /app/data

EXPOSE 7860

CMD ["sh", "-c", "uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1"]
