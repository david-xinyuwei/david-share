FROM python:3.12-slim
ENV PYTHONNOUSERSITE=1
RUN apt-get update && apt-get install -y --no-install-recommends curl procps && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .
EXPOSE 8088 3000
CMD ["python", "main.py"]
