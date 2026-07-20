FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    CHEMIXHUB_ROOT=/app/Chem-World \
    PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
WORKDIR /app/web

RUN sed -i 's|http://deb.debian.org|https://mirrors.aliyun.com|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends build-essential libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/web-requirements.txt
COPY Chem-World/requirements.txt /tmp/chem-requirements.txt
RUN pip install --no-cache-dir \
        --index-url https://download.pytorch.org/whl/cpu \
        --extra-index-url https://mirrors.aliyun.com/pypi/simple \
        "torch==2.6.0+cpu" \
    && pip install --no-cache-dir -r /tmp/chem-requirements.txt \
    && pip install --no-cache-dir -r /tmp/web-requirements.txt

COPY Chem-World /app/Chem-World
COPY . /app/web

EXPOSE 8000
CMD ["gunicorn", "--workers", "1", "--threads", "4", "--timeout", "300", "--bind", "0.0.0.0:8000", "server:app"]
