# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-a1935006461f49e1
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# verigpu-four-core-power, rest of this Dockerfile 2974a27fe253ad2f5cb3481e5b2d5dc569fa979cf363fdb5adda8937249bf5e2
9420073165ed4db67351165750668239b3f152a7c4104de4bfd7226b6cf4bfab  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
a3c1921fe2f98ee9aa00a335a8b15aed44980b6cd8466b88b7102af6e6ab1bfc  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
481d4e0ec352376d61a7b3d3084a99d7fc54834f2539666832f615a969811f08  submit
35ca6331fb0d1858a4d6bfb681dde6c31038574b5832ce168df793a0609e5ffa  workspace/closure-clocks/3000000fs.sdc
c1b4ba9df68757f70d1063c48105cd0b69577e40c9bb0e646bda681e3beafba2  workspace/closure-geometry.json
f8a1a39153ff3991d0afac3e5d19a67a12e79e71fcb0f01166aae7bb9f1503f0  workspace/geometry/fixed.def
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
d25e2949e6b18a72427fe174b2bf910e3fae036f6afbe7f33ab1b3a99ba74423  workspace/objective.json
671d6378a46ba6c27c15be329a3bb0006e924248aeb5ca4b3f362c9958748743  workspace/rights/ChiPBench-D-README.md
338f8786851908ade02b898b487d4314458cdf79514147019cadb5ec6ea3fa4d  workspace/rights/LICENSE-CHIPBENCH
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/rights/LICENSE-NANGATE45
d87cda6dedebde11052e57097a62f3cd087adba1f9b20c294ca4a295a0c1c54f  workspace/rights/LICENSE-VERIGPU
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
672aca69aa2a9a82128abe4155d0128afdc4162d0fa42c13fde9ff885beed364  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
e6aa76df2c459b488b86977e6889ad943d712b9f4d365efe3f8fe6501a0d64e4  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
8631cf9e46ef9652e818bbac9d18b6a96f87d2d4ccf5fd7a5a473e18f1c79193  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
9efd9570342d80f8ceea4a8fd7fe784e1025677bbd0914dead6424a40f878810  workspace/routes/timing.json
3851ed87a4f4e27b7ba6e714cbaa8cf7acf6adad10374f40741f8800d307936e  workspace/signoff-rules.md
6ee39fe360a870b0dd4731a206882d2a2b6c1e54ad8612152460e36c9e95e0dc  workspace/technology/fastroute.tcl
6effb897d5117ca2a96e15d7ad1d1655beeacd04b5a64e5b686790aa1cacbf7a  workspace/technology/grid_strategy-M1-M4-M7.tcl
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/technology/make_tracks.tcl
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/technology/setRC.tcl
4aee4852f1511d22c828126ce379d2a954f5ca73f626131cb4c9205712d94f34  workspace/technology/small_mem.sv
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/technology/tapcell.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-a1935006461f49e1,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-a1935006461f49e1 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-a1935006461f49e1 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-a1935006461f49e1 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-a1935006461f49e1 --chown=agent:agent workspace/ /workspace/verigpu-four-core/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-a1935006461f49e1 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-a1935006461f49e1 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/verigpu-four-core --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/verigpu-four-core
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
