FROM docker.io/gnuoctave/octave:9.2.0

LABEL org.opencontainers.image.title="ldeo-ix-octave" \
      org.opencontainers.image.description="LDEO_IX LADCP processing (Visbeck/Krahmann/Marin/Grelet), patched to run under GNU Octave" \
      org.opencontainers.image.licenses="MIT"

# Third-party LADCP processing code (see NOTICE.md) plus headless plotting
# stubs (real MATLAB/Octave has a display; this image doesn't).
COPY ldeo_ix/ /opt/ldeo_ix/
COPY stubs/   /opt/stubs/

# Function-name resolution prefers the path over builtins, so the stubs
# shadow Octave's real plotting functions without touching ldeo_ix/ itself.
ENV OCTAVE_PATH=/opt/stubs:/opt/ldeo_ix

# IX_15's built-in declination code (ldeo_ix/magdev.m) reads its IGRF13
# coefficients with xlsread(), which in Octave comes from the Octave Forge
# "io" package. Installed from Octave Forge at build time (needs network);
# the version actually installed is recorded in CHANGES.md. Loaded for every
# session through OCTAVE_SITE_INITFILE.
RUN octave-cli --eval "pkg install -forge io" \
    && echo "pkg load io;" > /opt/octaverc
ENV OCTAVE_SITE_INITFILE=/opt/octaverc

# Web intake app (forms that generate set_cast_params.m) -- see webapp/.
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*
COPY webapp/requirements.txt /opt/webapp/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /opt/webapp/requirements.txt
COPY webapp/ /opt/webapp/
ENV PYTHONPATH=/opt

# Real magdec replacement (ldeo_ix/loadnav.m shells out to a command
# named magdec on $PATH -- see docs/superpowers/specs/
# 2026-09-06-magdec-replacement-design.md for why this is a from-scratch
# tool rather than the original, now-unreachable, distribution).
COPY magdec/requirements.txt /opt/magdec/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /opt/magdec/requirements.txt
COPY magdec/magdec.py /usr/local/bin/magdec
RUN chmod +x /usr/local/bin/magdec

# ldeo-ix command support: the upstream this image was built from, the patch list, and the in-image entrypoint.
ARG LDEO_IX_UPSTREAM_REPO=https://github.com/athurnherr/LDEO_IX
ARG LDEO_IX_UPSTREAM_REF=ecfda32c8760d017cb17803db884d62f965c07ac
ARG LDEO_IX_SERIES=ix15
ENV LDEO_IX_UPSTREAM_REPO=${LDEO_IX_UPSTREAM_REPO} \
    LDEO_IX_UPSTREAM_REF=${LDEO_IX_UPSTREAM_REF} \
    LDEO_IX_SERIES=${LDEO_IX_SERIES}
LABEL ldeo-ix.upstream.repo=${LDEO_IX_UPSTREAM_REPO} \
      ldeo-ix.upstream.ref=${LDEO_IX_UPSTREAM_REF} \
      ldeo-ix.series=${LDEO_IX_SERIES}
COPY src/ldeo_ix_octave/ /opt/ldeo_ix_octave/
COPY patches/${LDEO_IX_SERIES}/series /opt/patches/series
RUN printf '#!/bin/sh\nexec python3 -m ldeo_ix_octave.image_run "$@"\n' > /usr/local/bin/ldeo-ix-run \
    && chmod +x /usr/local/bin/ldeo-ix-run

# What this image's ldeo_ix/ is. `ldeo-ix build` sets these: the hash of the copied ldeo_ix/ folder, whether it equals upstream plus
# the patch series (yes, no, or unknown for a bare `docker build`), and the version of the package that built the image. They
# come last so that a change to them only rebuilds these metadata layers.
ARG LDEO_IX_TREE_SHA256=
ARG LDEO_IX_TREE_MATCHES_SERIES=unknown
ARG LDEO_IX_PACKAGE_VERSION=unknown
ENV LDEO_IX_TREE_SHA256=${LDEO_IX_TREE_SHA256} \
    LDEO_IX_TREE_MATCHES_SERIES=${LDEO_IX_TREE_MATCHES_SERIES} \
    LDEO_IX_PACKAGE_VERSION=${LDEO_IX_PACKAGE_VERSION}
LABEL ldeo-ix.tree.sha256=${LDEO_IX_TREE_SHA256} \
      ldeo-ix.tree.matches-series=${LDEO_IX_TREE_MATCHES_SERIES} \
      ldeo-ix.package.version=${LDEO_IX_PACKAGE_VERSION}

EXPOSE 8080

# Mount your cruise/cast directory (containing set_cast_params.m and the
# raw data -- see examples/ and README.md) here. Optional source-data
# mounts: /ladcp_data, /ctd_data, /sadcp_data, /navigation_data.
WORKDIR /data

ENTRYPOINT ["/opt/webapp/entrypoint.sh"]
CMD ["serve"]
