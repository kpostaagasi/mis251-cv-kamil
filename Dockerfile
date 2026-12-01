# Optional: Render's native Python runtime (render.yaml) is the primary path.
# This image is for running the same app anywhere Docker is available.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=10000
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY data ./data
COPY templates ./templates
COPY static ./static
RUN useradd --create-home appuser
USER appuser
EXPOSE 10000
CMD ["sh", "-c", "gunicorn app:app --workers 2 --timeout 60 --bind 0.0.0.0:${PORT}"]
