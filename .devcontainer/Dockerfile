# Dev image for scilab2py: Python 3.12 + the official Scilab binary release.
# The desktop (noVNC), uv and the Python env are added by devcontainer.json.
FROM mcr.microsoft.com/devcontainers/python:1-3.12-bookworm

ARG SCILAB_VERSION=2027.0.0

# Runtime libraries the Scilab tarball does not bundle (OpenGL, X11 bits for
# the Java GUI, fonts, OpenMP). The base image's Yarn apt repo has an expired
# signing key that breaks apt-get update, and Yarn is not needed here.
RUN rm -f /etc/apt/sources.list.d/yarn.list \
    && apt-get update \
    && export DEBIAN_FRONTEND=noninteractive \
    && apt-get install -y --no-install-recommends \
        xz-utils libgomp1 \
        libgl1 libglu1-mesa libegl1 \
        libx11-6 libxext6 libxrender1 libxtst6 libxi6 libxrandr2 \
        libxcursor1 libxinerama1 libxft2 libxxf86vm1 \
        libfontconfig1 libfreetype6 fonts-dejavu-core \
        libasound2 libgtk-3-0 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL "https://www.scilab.org/download/${SCILAB_VERSION}/scilab-${SCILAB_VERSION}.bin.x86_64-linux-gnu.tar.xz" \
        -o /tmp/scilab.tar.xz \
    && mkdir -p /opt/scilab \
    && tar -xJf /tmp/scilab.tar.xz -C /opt/scilab --strip-components=1 \
    && rm /tmp/scilab.tar.xz \
    && for b in scilab scilab-cli scilab-adv-cli xcos scinotes; do \
         if [ -e "/opt/scilab/bin/$b" ]; then ln -s "/opt/scilab/bin/$b" "/usr/local/bin/$b"; fi; \
       done \
    && /opt/scilab/bin/scilab-cli -nwni -quit -e 'disp(getversion())'

# uv, pinned through its image tag so rebuilds are reproducible.
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /uvx /usr/local/bin/

ENV SCILAB_HOME=/opt/scilab \
    UV_LINK_MODE=copy
