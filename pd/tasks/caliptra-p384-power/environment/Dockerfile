# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-be5e5356c9c50848
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# caliptra-p384-power, rest of this Dockerfile 7536d496db086927f1a3a2701e4ebd09899fe0a0c696f6e83124fdc07cfb86b9
bcbb4ce4e2a7ae2734057ccf93c0bb396afe25eabe741807593d428e1cd67c87  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
cb8a56d0e6acd6adc6728744cc7a1d5c0a414be2917cf2e4f17699ee8af55e55  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
48b6b2ec4e949961bc6c24972395af6073ee4f9111636a29674843d0f1bb7f68  submit
620f0e7c0e138f90a1a2344bf1d6cfabd5da66e322adf724ec514493291b413a  workspace/closure-geometry.json
27b5b0de7777019e12f6cd13ad330d942de65bfdf7cf73ff5abdb5265b456b48  workspace/constraints.sdc
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/make_tracks.tcl
9127599f1a95902524bdc06086bc6756330b6dd24ad9d69b0db077f19a326eea  workspace/objective.json
13f6979391f4e5373b6e0b9e9df6f8f07f69787e970e13e5d170f830b83006db  workspace/pdn.tcl
6c368db25aac986ed155b5040e0c5ecec8df32bd89e499f167001b265df12609  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
b7c69a438e2817c58e703d461495dbe8564e04ed09ee3217ff96a2e4e2f379e1  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
20805f966e2b6f310da5d4a8620ab30ac7d9b100537c75fcc30af49fc3a44504  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/setRC.tcl
c74e426bcfa02af94d6d8bb48e8e3e7c0fa9b782aa2cda8a94d160ec2f3ac003  workspace/signoff-rules.md
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-be5e5356c9c50848,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-be5e5356c9c50848 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-be5e5356c9c50848 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-be5e5356c9c50848 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-be5e5356c9c50848 --chown=agent:agent workspace/ /workspace/caliptra-p384/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-be5e5356c9c50848 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-be5e5356c9c50848 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/caliptra-p384 --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/caliptra-p384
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
