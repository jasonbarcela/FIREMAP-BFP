FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt waitress
COPY . .
ENV BFP_HTTPS=1 BFP_DEMO_MODE=0
EXPOSE 8000
# Mount a volume at /app/instance so the SQLite database survives container restarts.
CMD ["waitress-serve", "--listen=0.0.0.0:8000", "wsgi:app"]
