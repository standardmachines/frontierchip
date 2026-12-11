FROM ghcr.io/standardmachines/frontierchip-physical-verifier:v1.0@sha256:1797c7fae2329d1fed88096423620cfa4af16cf46a24a7a63c8eeb63cf8cb607
USER root
COPY . /tests/
RUN chmod 0555 /tests/test.sh && chmod 0555 /tests && mkdir -p /app /logs/verifier
WORKDIR /app
ENTRYPOINT []
