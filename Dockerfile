FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install .

# The embedding model is downloaded here on first use. Writable by any user,
# and a new volume mounted here takes the same permissions.
RUN install -d -m 777 /app/embeddings

COPY scenarios ./scenarios

ENTRYPOINT ["rumor-mill"]
CMD ["run"]
