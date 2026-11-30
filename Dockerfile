FROM python:3.11-slim

WORKDIR /app

# Install curl for healthcheck and build essentials for psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code and data
COPY src/ ./src/
COPY api/ ./api/
COPY scripts/ ./scripts/
COPY data/ ./data/
COPY results/ ./results/
COPY .env.example .env

# Expose FastAPI port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=5s --timeout=5s --retries=5 \
    CMD curl -f http://localhost:8000/health || exit 1

# Start the application server
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
