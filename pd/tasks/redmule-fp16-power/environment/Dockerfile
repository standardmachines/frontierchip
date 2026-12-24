# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-1528ebecace03b9e
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# redmule-fp16-power, rest of this Dockerfile b186b20c1666962818a001295337d00a3260f8e4c14a5f665c6ffd1174a70880
25b2f204fc8c10b3b2136e1a0f4f25e568cdd1b6cb33468feb0d190777b644b3  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
9074c1bc1c9cc5d7aea759eacb004218f6cda031727e581a227829dc4c91d90c  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
6e82780bb1e7ff36d84663006b2ac6275ed27294506f7fb6a5ad2974c37d67ee  submit
07ac437973a6b5cec67aeca9e3679c9ec42c475cb79e0802e057ff855a4a26fc  workspace/closure-geometry.json
151553920b1b978cd407a4d3f40ad648485f73165e7845789be970d345ffcdd8  workspace/constraints.sdc
7d2897b64665a9b90ff8e2fabfcf332b429080fbdf8c4930c84188077437ebae  workspace/def-exports.json
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/licenses/common_cells-LICENSE
c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4  workspace/licenses/fpnew-LICENSE.apache
93b73d82e2a9049adbee0a6c4c3327fdcaa5acdb2217e669e196bb3c60c2b0e1  workspace/licenses/fpnew-LICENSE.solderpad
30aec2d9b238a1d686fe524be82b04b860ee04c7edbf950ca86cc3f7230d1674  workspace/licenses/fpnew-README.license.md
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/licenses/hci-LICENSE
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/licenses/hwpe-stream-LICENSE
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/licenses/nangate45.txt
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/licenses/redmule-LICENSE_HW
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/licenses/tech_cells_generic-LICENSE
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/make_tracks.tcl
f01d1b07e57752ca71a7664c788f9d527341b3763f218f4f3803d49636ba4c44  workspace/objective.json
13f6979391f4e5373b6e0b9e9df6f8f07f69787e970e13e5d170f830b83006db  workspace/pdn.tcl
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
0aa3ccb575b7ab47b7870b4b8b75016eed94783a3d8615e877dbf6e137f56f7c  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
4f7986438a22378da7d94a7d0042bfa00305169744d6e13913e5eb5206042833  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
20805f966e2b6f310da5d4a8620ab30ac7d9b100537c75fcc30af49fc3a44504  workspace/routes/sdc
436d4ba6ed2a90f268260c7fab9681764ef4cc676fdf31a472a1858d1b4cffaf  workspace/routes/seed
ab1d9a1f28d42c2811b16b0ec774838bed6e75ca7f356aa4a68a6224e934e776  workspace/routes/timing.json
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/setRC.tcl
c2a8407652041f97ae53c72aa828662b893fc0de3e9e4068dd7d57a0beaf1a64  workspace/signoff-rules.md
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/tapcell.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-1528ebecace03b9e,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-1528ebecace03b9e --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-1528ebecace03b9e --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-1528ebecace03b9e --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-1528ebecace03b9e --chown=agent:agent workspace/ /workspace/redmule-fp16/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-1528ebecace03b9e --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-1528ebecace03b9e --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/redmule-fp16 --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/redmule-fp16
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
