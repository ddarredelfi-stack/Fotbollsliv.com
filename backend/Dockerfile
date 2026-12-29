FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py .
COPY data data
COPY fonts fonts
COPY shirt shirt
COPY static static
COPY templates templates

USER nobody
# Many hosts decide the port and pass it in PORT
ENV PORT=8001
CMD ["sh", "-c", "exec uvicorn server:app --host 0.0.0.0 --port $PORT"]
