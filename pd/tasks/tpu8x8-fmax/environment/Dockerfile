# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-df81acfa0d5f939e
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# tpu8x8-fmax, rest of this Dockerfile e2d2961be800c1064e8885f846c57ea3479052a124c6a7b43e4040b7912fe8ff
f10fc746c41a9b0f31e25c024f622040aadb1c88c1b7dbfc1d1db3abb9349ed3  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
1c383e0dfe6f798cbdabb0ecea07948219baf5a5e8ab016262b8c224383bef18  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
3d71705fb2f6807605168b7a08771c04c40fbd8a75f6b47b89514f16f5420c52  submit
14fe51fc81689bfabd84afded450fcda72ccc247f8b90b6572fa260e9404b4e9  workspace/closure-geometry.json
35e672ad95686b06798660c716a10327f08750165a26020249a5e4c403f6225d  workspace/constraints.sdc
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/orfs.txt
c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4  workspace/licenses/pdk.txt
682b78603f27100578be2110963fdccd66cc390802a41ceb19d56e202ed598a6  workspace/licenses/tpu-notice.txt
68f44d41c1ef919cc52c2be74073dce2474b37d5e491eca3946efca278a5894a  workspace/licenses/tpu.txt
f852dae2a104ee97fe1045e11c560329336cd8256a2440599856d28c8cc53b9b  workspace/objective.json
b6660f0fd05b297ca294f466e2246f4ea8236fcc547e4410f91d615d61100aab  workspace/recipe/openroad.sh
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/recipe/participant_clock.py
733658a19929795d6a4bba13498278ee127de021bb690646f47799b15330316a  workspace/recipe/pdn.tcl
e67155d2e2a93b2fbbfd3c59b72e657a04d7bcbcdc331c3a065cfdfa3c348fd7  workspace/recipe/route.tcl
0a75a2648109b8e9c283c92f510d696882d3b757a04a84344872073b23145676  workspace/seed-def-export.json
b2ace636eda96e7a18acec9c22b34c93c21ce05b20012113a2730eb07b6ca1d7  workspace/signoff-rules.md
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-df81acfa0d5f939e,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-df81acfa0d5f939e --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-df81acfa0d5f939e --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-df81acfa0d5f939e --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-df81acfa0d5f939e --chown=agent:agent workspace/ /workspace/tpu8x8/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-df81acfa0d5f939e --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-df81acfa0d5f939e --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/tpu8x8 --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/tpu8x8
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
