# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-9068a1f409800406
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# mempool-tile-power, rest of this Dockerfile 81426e68448c2ade132b4c125b40da5a955571e5454dc7fa37529547bf9327aa
a7010adeec43d5fac0d2b52be8de54a03fb178c7295b0db5df1cefdd25f0f50d  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
1528cf5ced9486f640661a72a240690ed5a6ad26a90ca7268cc5faf2df3fd04c  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
ff195bce92b3fda35c95f8113e837834a1b26cf7eb00c7f390c37b872af0de06  submit
b486b947db4ab2d8cd7ea1f1360600818ccdc48234f534f3135082b4cdd6475e  workspace/closure-geometry.json
a4cb0c3e1fbb0ef6d0ac8bbf29954ce025e486230fb538a424094ba1e5d1794a  workspace/constraints.sdc
13f6979391f4e5373b6e0b9e9df6f8f07f69787e970e13e5d170f830b83006db  workspace/grid_strategy-M1-M4-M7.tcl
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/licenses/Apache-2.0.txt
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/ORFS.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
b41106a9d0de1cf6ab4ea56bedf677503085c0570248f37fe2cdf657a5e72601  workspace/licenses/SHL-0.51.txt
11b0749eec2ca592740c5486ce87ba633f647de324126a005df2105094979695  workspace/licenses/upstream-notice.sv
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/make_tracks.tcl
0b03b57a3bfa1219cefc24ec003b618ae781858f3ce9a0d649d132b6623acad0  workspace/objective.json
0ce02f197fcbf3c49b1f2a9465c03aea304e960c75370d681386177c7c7aeb56  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
0622e04877ca22fd573fc9b5b0e629588c98dc9efcd0b24efc01a7dbe404bd57  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
20805f966e2b6f310da5d4a8620ab30ac7d9b100537c75fcc30af49fc3a44504  workspace/routes/sdc
436d4ba6ed2a90f268260c7fab9681764ef4cc676fdf31a472a1858d1b4cffaf  workspace/routes/seed
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/setRC.tcl
8029be7d3002d97ac46b96e1c67b0918d3a30c068192c00c2ba6453fbb1790fc  workspace/signoff-rules.md
a4620aed518938a6a86b709dcd5ea63bd828ac6f7c5dc15d4edf8d945bc0064e  workspace/sram-semantics.json
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/tapcell.tcl
b350f062177090bf2ce942d52e1e9c2fab2f96a0d93b50ae2dc2cac8f9ff4b84  workspace/technology/sram-models/LICENSE
c1935772750466fc73ac0a10e98c268fec9eb406ea78185bd9b7df866f069b7a  workspace/technology/sram-models/functional/fakeram45_256x32.v
e966d9f325555633958cb743bc4f0b3b35433cb378c20dd627abc13edba8784e  workspace/technology/sram-models/functional/fakeram45_64x64.v
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-9068a1f409800406,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-9068a1f409800406 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-9068a1f409800406 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-9068a1f409800406 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-9068a1f409800406 --chown=agent:agent workspace/ /workspace/mempool-tile/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-9068a1f409800406 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-9068a1f409800406 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/mempool-tile --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/mempool-tile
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
