# Optional dev environment: Debian (Microsoft's devcontainer base image, which
# adds a non-root "vscode" user, git, etc.), a pinned uv, and a pinned OpenSCAD
# nightly. There's no Python 3.14 devcontainer image, so uv installs the Python
# named in .python-version itself. Debian's own openscad package is 2021.01, which is
# much slower and lacks the Manifold geometry engine.
FROM mcr.microsoft.com/devcontainers/base:trixie

# Official way to install uv in an image: copy the static binaries from Astral's image.
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /uvx /usr/local/bin/

# OpenSCAD nightly AppImage (x86_64), extracted so it runs without FUSE.
# Nightlies are listed at https://files.openscad.org/snapshots/; if this one has
# been removed, pick the newest file there and update the version.
ARG OPENSCAD_VERSION=2026.12.12
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libfontconfig1 libegl1 libopengl0 libharfbuzz0b \
 && rm -rf /var/lib/apt/lists/* \
 && cd /opt \
 && curl -fsSL -o openscad.AppImage \
      "https://files.openscad.org/snapshots/OpenSCAD-${OPENSCAD_VERSION}-x86_64.AppImage" \
 && chmod +x openscad.AppImage \
 && ./openscad.AppImage --appimage-extract >/dev/null \
 && mv squashfs-root openscad \
 && rm openscad.AppImage \
 && ln -s /opt/openscad/AppRun /usr/local/bin/openscad
