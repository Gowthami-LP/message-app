
# ==========================================
# Stage 1: Build React frontend
# ==========================================
FROM node:24-bookworm-slim AS ui

WORKDIR /ui

# Update operating-system packages
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# Install frontend dependencies
COPY frontend/package*.json ./
RUN npm ci

# Build React application
COPY frontend/ ./
RUN npm run build


# ==========================================
# Stage 2: Build FastAPI backend
# ==========================================
FROM python:3.12-slim

WORKDIR /app

# Update operating-system packages
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# Copy Python dependencies
COPY backend/requirements.txt ./

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source code
COPY backend/ backend/

# Copy compiled React frontend
COPY --from=ui /ui/dist/ frontend/dist/

# Run application as non-root user
USER 10001

# Expose FastAPI port
EXPOSE 8000

# Start FastAPI application
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
