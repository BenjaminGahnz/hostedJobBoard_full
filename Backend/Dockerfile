# Stage 1: Builder stage to install dependencies

FROM python:3.10-slim AS builder

WORKDIR /install

COPY requirements.txt .
RUN pip install --prefix="/install" -r requirements.txt

#
FROM python:3.10-slim

RUN addgroup --system --gid 1001 appgroup && \
    adduser --system --uid 1001 --gid 1001 appuser

WORKDIR /app

COPY --from=builder /install /usr/local

COPY . .

RUN chown -R appuser:appgroup /app

USER appuser

EXPOSE 8080

CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8080"]


