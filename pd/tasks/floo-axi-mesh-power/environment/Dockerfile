# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-56aaf88f938b0f8e
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# floo-axi-mesh-power, rest of this Dockerfile 8fd5340770a89fd9d2e46b21114f06a43cf61545d5d8f536f70ccf0f46c8461e
dc25ad5731d029b2a87cc2cd84255737f7622ce89342d5e05c19b70b15f45732  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
b14e9e09fa8e47fd662fab772e87e4ef67dd10ab80e1487527252d379f0cf0e4  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
38f4742124473a805a8c9e719620239f022fc30e6b84af4b58a48bb4aab50ac8  submit
877de0b340376702e8f970c8600a29d28f36504da528e536f1a9f5ce658e9017  workspace/closure-clocks/2000000fs.sdc
b76c38e66716144c310295952fce1d046c3cc22497344bc720fee4e20a4dfda2  workspace/closure-geometry.json
5b49a5a19afc89e9b216cd9817dba25c1a68300e3d75f1d22c9161da03347779  workspace/objective.json
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
f4faa1817ca1cbd20c31e224f48147aacab70e748547ca039dd0c1051e0dac99  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
94614a3e2da39441defb2d2dae8443dbc5fcbda1219bc91ca57243d0f2529f39  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
22f92e54ea467d674dbd8c219bd9a8e723883cb5ad08ebd17d13839284ec8c81  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
f10fbe4355a14d95529e8bb25485dac0e635669234a9afb38a55c351264b93d8  workspace/routes/timing.json
65edc66f26647dc1dd56c5032a3b336a046dbfe3f8094d1230662a91899b1e9b  workspace/signoff-rules.md
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/technology/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/technology/licenses/Nangate-NOTICE
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/technology/licenses/OpenROAD-flow-scripts-LICENSE
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/technology/licenses/nangate45.txt
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/technology/make_tracks.tcl
13f6979391f4e5373b6e0b9e9df6f8f07f69787e970e13e5d170f830b83006db  workspace/technology/pdn.tcl
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/technology/setRC.tcl
877de0b340376702e8f970c8600a29d28f36504da528e536f1a9f5ce658e9017  workspace/timing/mesh.sdc
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-56aaf88f938b0f8e,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-56aaf88f938b0f8e --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-56aaf88f938b0f8e --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-56aaf88f938b0f8e --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-56aaf88f938b0f8e --chown=agent:agent workspace/ /workspace/floo-axi-mesh/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-56aaf88f938b0f8e --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-56aaf88f938b0f8e --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/floo-axi-mesh --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/floo-axi-mesh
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
