# Must match .python-version: Docker cannot read it before FROM, so it is kept in sync manually.
ARG PYTHON_VERSION=3.11.18
FROM python:${PYTHON_VERSION}-slim

# Set environment variables for Python
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    # Playwright browsers (only used when INSTALL_DEV=true)
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    TEST_MODE=false

WORKDIR /app

# When true, also install test tooling and the Playwright browser.
# Production images keep it false: no pytest, no Chromium, no browser libs.
ARG INSTALL_DEV=false

# Build tooling for mysqlclient, removed again at the end of this layer set.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    default-libmysqlclient-dev \
    pkg-config \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
RUN /opt/venv/bin/pip install --upgrade pip setuptools wheel

COPY requirements.txt .
COPY requirements-api.txt .
COPY requirements-dev.txt .
RUN /opt/venv/bin/pip install --no-cache-dir -r requirements.txt
RUN if [ "$INSTALL_DEV" = "true" ]; then \
        /opt/venv/bin/pip install --no-cache-dir -r requirements-dev.txt && \
        apt-get update && \
        apt-get install -y --no-install-recommends default-mysql-client && \
        /opt/venv/bin/playwright install --with-deps chromium && \
        rm -rf /var/lib/apt/lists/*; \
    fi

# Drop the compiler toolchain; keep only the MySQL client runtime library.
RUN apt-get purge -y --auto-remove build-essential default-libmysqlclient-dev pkg-config \
    && apt-get update \
    && apt-get install -y --no-install-recommends libmariadb3 \
    && rm -rf /var/lib/apt/lists/*

# Copy the app code (will be overridden by volume mount)
COPY . .

# Expose Streamlit port
EXPOSE 8501

# Health check
HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

# Default command (for production)
CMD ["/opt/venv/bin/python", "-m", "streamlit", "run", "prof.py", "--server.port=8501", "--server.address=0.0.0.0"]
