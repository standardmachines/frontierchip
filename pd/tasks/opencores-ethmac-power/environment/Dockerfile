# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-8a7e5d613d62d7de
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# opencores-ethmac-power, rest of this Dockerfile e2ca5268b872dab15e2620cd577540267cf5ef6ad3dfcf376bab80b954e252ba
2970dd5d152475ae41330e237b81ef75934f982637369576039742568228dc17  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
b130bb4ea794df49b6c6461d69d539a09a8a99a5fd9dfc0427f8de28d67b810f  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
ed1b614ad67412eed462f4ef335f4c616e1ce7c96c2a3f2ab2a3f54854b88e2f  submit
c1da0beb653faa23f87be87c8260aa965cb944b0a44bef041fab3b4751caafdc  workspace/closure-geometry.json
7bc7248b1c2b9d496dcb62e1bcacaeadb8334a7a090bfc18810b4df69f506e0d  workspace/config.mk
a2c598f555fc7e91cafec5cdef9beb20001d81b2729b38ef89155c2da49e3031  workspace/constraints/2000ps.sdc
2bd49586731c87c6f062a04b89dc8ba485b565e4fc1fae247819a44a65407dd3  workspace/example-routes/asap7/README.md
89fecce3c8850205ec9255a433031d096464bf9a39aaa6d0c62372d9a998be1f  workspace/example-routes/asap7/asap7_geometry.py
71614b7a1e06d1714d0562ad6b57154ffc91181c1b3445370964b1869d393aca  workspace/example-routes/asap7/asap7_inputs.py
32da06da81ca4d3abe2c9d97038f2b354d18cd59d577f656db3a34f1044deabe  workspace/example-routes/asap7/asap7_macros.py
2976c6b798ca9ccd05a4134822027ab85202214644caefbbccd732647623b0a4  workspace/example-routes/asap7/openroad.sh
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/example-routes/asap7/participant_clock.py
79385444aa3ead5eb4f09d6717d71b9b4f400be99d7feaddbc213d37303c0bcd  workspace/example-routes/asap7/route.py
df0c04b7633a00c037310e9b7ee66d77edeb9c5be23879a3bad449f5bec140f6  workspace/licenses/ASAP7-LICENSE
2d4ccc26693e0109bc7038f6765c3c3b4363ad52904ad31c712bde7a7eb3212c  workspace/licenses/ASAP7-ORFS-README
da7858dcdfb223c126ebe0bc0b31c2e9c23a6742ec7be49f33cd9a39366bb5c4  workspace/licenses/ASAP7-SOURCES.json
20e50fe7aae3e56378ebf0417d9de904f55a0e61e4df315333e632a4d3555d95  workspace/licenses/LGPL-2.1.txt
28cfc93cb2b552192bc316259d2c2a1aa5a980018cda1c5cd9b1143c9151aebb  workspace/licenses/OpenROAD-LICENSE
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
e2c5346fc3dcfd3eb2d2a939eb29cf8c8ad8c8f7b8a2dad9d585683034b52caf  workspace/licenses/ethmac.txt
c7cb50d2f105ea59565c76c8f4b2aa693be508bc3026a7117abc394717d95739  workspace/objective.json
efda58b1b88083636a315b9b43f54bfdf26a441077e99ae80069bd2d0c9a5607  workspace/seed-def-export.json
ce6e29fe23b648839009c53035901066653d5850f9419ba85169c715b2cebd14  workspace/setRC.tcl
11cf3429c5a191f1d1fd2709881a488c78f5aba55dc902f4cca31c74fb6a256d  workspace/signoff-rules.md
54ce7b9f6f5cc963bea56846b6e3784e23df05a625ab7ef4621db785c10083da  workspace/verify_platform_rc.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-8a7e5d613d62d7de,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-8a7e5d613d62d7de --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-8a7e5d613d62d7de --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-8a7e5d613d62d7de --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-8a7e5d613d62d7de --chown=agent:agent workspace/ /workspace/opencores-ethmac/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-8a7e5d613d62d7de --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-8a7e5d613d62d7de --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/opencores-ethmac --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/opencores-ethmac
RUN chown agent:agent . && install -d -o agent -g agent /home/agent/.local /home/agent/.local/bin /home/agent/.local/share
RUN printf '%s\n' '[ "$(id -u)" != "0" ] && export PATH="/home/agent/.local/bin:$PATH"' >> /home/agent/.bashrc \
    && printf '%s\n' '[ "$(id -u)" != "0" ] && export PATH="/home/agent/.local/bin:$PATH"' >> /home/agent/.profile \
    && chown agent:agent /home/agent/.bashrc /home/agent/.profile
ENV HOME=/home/agent
USER agent
RUN /usr/bin/python3 -I /usr/local/share/frontierchip/episode.py --install-makefile
RUN make -n status
RUN git init -q -b main && git config user.name 'Hardware Team' && git config user.email team@local
RUN git add -A && git commit -q -m 'import design'
ENTRYPOINT []
