# Python matches ruff.toml's target-version; Hugo and every other tool
# come pinned from requirements.txt, as on the host.
FROM python:3.14-slim-trixie AS compile-dev-base

WORKDIR /devsrc

# Install runtime packages
# These COPY commands only invalidate cache if the copied file has changed
COPY --chmod=755 docker/stuff/packages-runtime.sh /tmp/
RUN bash -o pipefail -c '/tmp/packages-runtime.sh 2>&1 | tee /var/packages-runtime.out'

# Install development packages
COPY --chmod=755 docker/stuff/packages-dev.sh /tmp/
RUN bash -o pipefail -c '/tmp/packages-dev.sh 2>&1 | tee /var/packages-dev.out'

# Create dev user for non-root operations
RUN useradd -ms /bin/bash dev

# Install gosu for privilege management
RUN apt-get update && apt-get install -y --no-install-recommends \
      gosu \
    && rm -rf /var/lib/apt/lists/*

# The venv lives outside the /devsrc bind mount, which would otherwise
# hide it and expose the host's .venv (whose interpreter paths do not
# exist here).  tools/check.sh reads VENV to find it.
ENV VENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt /tmp/requirements.txt
RUN python -m venv "$VENV" \
    && "$VENV/bin/pip" install --no-cache-dir -r /tmp/requirements.txt

# Add entrypoint script for UID/GID mapping
COPY --chmod=755 docker/stuff/entrypoint.sh /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["bash"]


# Development target - extends base with no changes
FROM compile-dev-base AS compile-for-dev
