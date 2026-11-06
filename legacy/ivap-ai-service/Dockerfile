# Base Image: Python 3.11 (เหมือนตัวหลัก แต่เน้นลง lib AI)
FROM python:3.11-slim-bookworm

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install system dependencies required for OpenCV and AI libraries
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Set work directory
WORKDIR /app

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
# แยก Layer นี้เพื่อให้ Docker cache ได้ ถ้า code เปลี่ยนแต่ lib ไม่เปลี่ยน จะได้ไม่ต้องลงใหม่
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# โฟลเดอร์เก็บ InsightFace models (buffalo_l จะโหลดครั้งแรกที่รัน)
RUN mkdir -p /app/models

# Expose port 5000 (แยกจาก 8000 ของ API หลัก)
EXPOSE 5000

# Run the application
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "5000"]
