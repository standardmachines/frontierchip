# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-a46a291bb05d49a0
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# udp-ipv4-64-power, rest of this Dockerfile d0a8db4a2e671f4b5e32a48b0487f7ff3237bfdacff6400f0d29c4d7b031d74c
07c2eab9c3f43c7ad8307483f1afba1cc31ef7452ea265c7b5e2dc41d9b3cb8f  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
a1ea4a9795964e8d8ae81cbff6242205b4e70be52aaedd4a5b7e98e8d7d014a1  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
c2e74e75ebddcc85bfc27382c095d23e19be79b893b7e1c393bc8b1c2ed1a3ef  submit
498dfb05b9382ea729dd9ba0cab85b46b2550a2198db1e1b1f947d6607e9f67c  workspace/closure-geometry.json
7b4be35964db760cf97caae77a9b9ab4d5811a928a284452916cc3ef741bd331  workspace/constraints.sdc
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
8ea57f95365e9b16a5b516f422b71269183a1ae53bab5878ae6d69039e58fe77  workspace/licenses/axis.txt
8ea57f95365e9b16a5b516f422b71269183a1ae53bab5878ae6d69039e58fe77  workspace/licenses/ethernet.txt
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/licenses/nangate45.txt
8ea57f95365e9b16a5b516f422b71269183a1ae53bab5878ae6d69039e58fe77  workspace/licenses/upstream-notice
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/make_tracks.tcl
f073ffadb74bbcc564bc5efcd4b779d5c299b7508c3abc4affe5e52a7c04a3d2  workspace/objective.json
13f6979391f4e5373b6e0b9e9df6f8f07f69787e970e13e5d170f830b83006db  workspace/pdn.tcl
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
7185785e36f972c1c70883ee4a8528184ba9efc1b4cde54c2ea8f8b13e9a0e1c  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
4f7986438a22378da7d94a7d0042bfa00305169744d6e13913e5eb5206042833  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
20805f966e2b6f310da5d4a8620ab30ac7d9b100537c75fcc30af49fc3a44504  workspace/routes/sdc
436d4ba6ed2a90f268260c7fab9681764ef4cc676fdf31a472a1858d1b4cffaf  workspace/routes/seed
d9c383d334a23178fe1fd19d3ca17cbbda2eec93db7ac5f15cec6430320fad2b  workspace/routes/timing.json
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/setRC.tcl
00d866639b48cc41575d95b2ae13b96ffada55b5bcc4847a7b793bf871731770  workspace/signoff-rules.md
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/tapcell.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-a46a291bb05d49a0,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-a46a291bb05d49a0 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-a46a291bb05d49a0 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-a46a291bb05d49a0 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-a46a291bb05d49a0 --chown=agent:agent workspace/ /workspace/udp-ipv4-64/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-a46a291bb05d49a0 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-a46a291bb05d49a0 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/udp-ipv4-64 --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/udp-ipv4-64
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
