# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-5b591464fb0dbbfd
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# xgcd-1024-edap, rest of this Dockerfile eb67d5eaf141a7fd08248655e02916edcf83af751f0cf94db464f1ce847c2527
94a9bdf3ab236b8f06200074eb276844f096ac766e0119007ed7bf933573a83c  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
e672a1f26622f15e0627757f878862ad05d022168c8d735c38be3940d467f3e8  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
020277cd3c664c44bf132e944c423b3ba2b5c5ac1d56da94d1a585f877e89925  submit
b1af5520757d33f5f6ea7170bd581a413733dc05ae897a2938aa2bff213dfb64  workspace/closure-clocks/nominal.sdc
f4f5d485e4fe8aea453667b7da25f15c0af04f7507e2a8942fb5b3af0dde96b5  workspace/closure-geometry.json
b34f98445dc8990b606b30e6f4fbe5cb33f4136f931baa7fb21656177d9f53d1  workspace/licenses/GENERATOR-LICENSE
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/ORFS-LICENSE
cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  workspace/licenses/SKY130-LICENSE
c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4  workspace/licenses/TAPEOUT-LICENSE
a77d225970ac959477c5865e23b1a808ae4f121acb9d942e0438125281eb5ad7  workspace/objective.json
e5e27bab2e3cf223511fa0985adbbb1532d8cbe7fd7e95ff72a13ea85b97d88c  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
c13304b7b3eb35988570de35a52651cb534bc8f335ee6dc1532ee4765f477257  workspace/routes/openroad.tcl
c0450008b45ef9ee486c83bf5810fc26c78d7fcb57e1be4c380c48af6f5221c1  workspace/routes/participant_clock.py
4cc3e5462d04d44126cddb75db1d17b894541f60fd84bacfadd86f4bd97f55bf  workspace/routes/pdn.tcl
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
1638422fc698d0a98e1f284eacd2debd22f1b9059a92cfda1f203fc9d2d3e8f2  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
2f1d6a4b607a0920d5ae41c9417f44debab74e283ca4eee028319e64f9f001fb  workspace/routes/setRC.tcl
9d2417bb2597db6d98711f96e3bf01b7cf31f8728a8c779256c27988ff05688b  workspace/signoff-rules.md
8e99b4e8b016db0713029ebcae6b2cc2aedd9c2c49682e2f23521dd0b1a2085e  workspace/technology/sky130_fd_sc_hd.tlef
b1af5520757d33f5f6ea7170bd581a413733dc05ae897a2938aa2bff213dfb64  workspace/timing/fmax.sdc
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-5b591464fb0dbbfd,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-5b591464fb0dbbfd --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-5b591464fb0dbbfd --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-5b591464fb0dbbfd --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-5b591464fb0dbbfd --chown=agent:agent workspace/ /workspace/xgcd-1024/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-5b591464fb0dbbfd --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-5b591464fb0dbbfd --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/xgcd-1024 --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/xgcd-1024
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
