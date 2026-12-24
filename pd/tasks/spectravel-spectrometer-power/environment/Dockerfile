# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-fa6d2f24e35f9ce7
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# spectravel-spectrometer-power, rest of this Dockerfile 0076dfe6543413568f690a15ef2c8818f748e3a7a5a7f0b92be5366b13a0daa3
c3501d16f5acf6e01900c31cb46736cc5778b112e7e02a315b942a1c0ae81fcf  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
8c1a65eef27245f8fb757b24fb7a150133e3e443038ecd46e4dfeb6e865aa9f3  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
369fdbb679a85209389014d83adf8cf2d84ea6ef23cfea9daf8c2b017859d777  submit
db4ac0945f15d1f147c005bd464fcc94c678db24112407524479374d929343f7  workspace/closure-clocks/50000000fs.sdc
5fbba89b84fd26f47aa79545286060ae761c060650262f2e8888b36181d68437  workspace/closure-geometry.json
cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  workspace/licenses/CARAVEL-LICENSE
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/ORFS-LICENSE
cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  workspace/licenses/SKY130-LICENSE
46d594a08fedf917adc1f92743129c5aaf5bdf34a0e96a13f402ab1bfe17f22e  workspace/licenses/SPECTROMETER-LICENSE
473c146730b25b102b5f0d81c8fdfe9b7ac32d4609f8e4bc0cc326a66e506b3e  workspace/objective.json
7a23e9700a62f73dc972b5a0337a28b54ecb027fd7ee284f490c6bed452f0814  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
787f38b7d1baff4bd54e92941e8806f9809e9b36bd104042b0483006f7cecbdb  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
16f0655eec8b0b40bba0715832ffa7addaccb55800805e79e1b147b9037a5a14  workspace/routes/pdn.tcl
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
6811f7cafe5f707d697d0614f9623331f40df085a5ac4ac1a3be3142e1b3b45c  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
2f1d6a4b607a0920d5ae41c9417f44debab74e283ca4eee028319e64f9f001fb  workspace/routes/setRC.tcl
db0f8ca861b86021c260985869b3d769eb6a58c0cdb5a56acc0309dbcc90b2c3  workspace/signoff-rules.md
8e99b4e8b016db0713029ebcae6b2cc2aedd9c2c49682e2f23521dd0b1a2085e  workspace/technology/sky130_fd_sc_hd.tlef
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-fa6d2f24e35f9ce7,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-fa6d2f24e35f9ce7 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-fa6d2f24e35f9ce7 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-fa6d2f24e35f9ce7 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-fa6d2f24e35f9ce7 --chown=agent:agent workspace/ /workspace/spectravel-spectrometer/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-fa6d2f24e35f9ce7 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-fa6d2f24e35f9ce7 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/spectravel-spectrometer --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/spectravel-spectrometer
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
