# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-f15070fd6faa0f3e
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# opencores-jpeg-encoder-fmax, rest of this Dockerfile 500efb1faf77e2713fdf5c07dc2dc91166e85f480418a863feac8c6639eaea2d
f76a77eafce7fddd4b7625c8796cc566f004f4bb16e51af9c48da9f53535de21  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
5452e43092d5389a9801ed5a15297314f294e0abfdf9a35f644117d2270b30a9  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
7be285caf9e0a4f2e37a32eac941b8a914d66a4f9a93c851f4559f76518861ce  submit
105ca8547f58226f6baea3e810583029b7ebb084a21fc2323802db156bab6315  workspace/closure-geometry.json
847666f2b8c90ac58a2d9ead90cee71f78b8e679c76f6fd31c9713a437e4d79b  workspace/constraints/1000ps.sdc
4aa423fd5942902181f955cd8562da1f711fdc5a9f7b274f516c7a235d007fdf  workspace/example-routes/openroad.sh
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/example-routes/participant_clock.py
bf386d9f849e2744c1634436c1e8b34f5c33bdd15fa56f63e366fe96dfddd805  workspace/floorplan/init.tcl
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/floorplan/make_tracks.tcl
13f6979391f4e5373b6e0b9e9df6f8f07f69787e970e13e5d170f830b83006db  workspace/floorplan/pdn.tcl
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/floorplan/tapcell.tcl
628b5468499d9dbe5bfbc6271b854a1112461ca308acae42db173d3b10c09331  workspace/licenses/JPEG-LICENSE
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate45-source.txt
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/licenses/Nangate45.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
587acd8f812c41555b0a391669a0e3fedd74e1d837e06d82d72ad9f302d4209b  workspace/objective.json
6e5ff3c16a453e05101729fac70cde3304f9946d1ded595f12a6b40a224447a6  workspace/route.sh
834939285de178c2e11586debe4c708c3f38e60f623d39b1fa5f32569159537b  workspace/seed-def-export.json
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/setRC.tcl
b5a2ffc65e2ac1616d54d4ac56fc25c39d111b9b0017a221b060941338a439c8  workspace/signoff-rules.md
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-f15070fd6faa0f3e,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-f15070fd6faa0f3e --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-f15070fd6faa0f3e --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-f15070fd6faa0f3e --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-f15070fd6faa0f3e --chown=agent:agent workspace/ /workspace/opencores-jpeg-encoder/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-f15070fd6faa0f3e --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-f15070fd6faa0f3e --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/opencores-jpeg-encoder --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/opencores-jpeg-encoder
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
