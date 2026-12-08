# Container for Hugging Face Spaces (or any Docker host).
# The image downloads the public Kaggle dataset and builds the index at build time,
# so the running app starts in about a second.
FROM python:3.13-slim

RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /home/user/app

COPY --chown=user requirements-web.txt .
RUN pip install --no-cache-dir --user -r requirements-web.txt

COPY --chown=user . .
RUN python scripts/download_data.py \
 && python scripts/import_data.py data/raw/questions.csv \
 && rm -rf data/raw

EXPOSE 7860
CMD ["gunicorn", "--bind", "0.0.0.0:7860", "--workers", "1", "--threads", "8", "--timeout", "120", "server:create_app(preload=True)"]
