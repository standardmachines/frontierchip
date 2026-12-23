# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-6b44298945f33d93
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# microwatt-fp64-power, rest of this Dockerfile 5438fa98b8892dc94f732a51cf4f82632f880a2012351527e3d731c3d7256e79
1aea89599857e444b99f3edf6cc4f4b667865a53d1ddd7ea49e796157876edcf  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
1f6b59d0f7bfdb40e92b1e50fc60984b2a721f237431e4a0f2ad5d1fa335df3d  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
0457bc2d01dc7710f1fe5e5ddf22a609382f9fdaf05558a8d3f4a544b77ccf4a  submit
22c95328ef3fcad7cea18983623e5c004d1f0d2aebaedbcad2e677f2cd56e8aa  workspace/closure-clocks/15000000fs.sdc
55660cc95c4d36d2e7f70d216ce511d00907286d6b6e468c5eda73063532c91f  workspace/closure-geometry.json
20e50fe7aae3e56378ebf0417d9de904f55a0e61e4df315333e632a4d3555d95  workspace/licenses/LGPL-2.1.txt
f7c359e81befcc467a29c8c53d08d895ef87b6244f146c57ac3e555ba49b990c  workspace/objective.json
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
2f1ab0387c3a6f632832c50981f19e31ad2ecc4c4dbc655ca6d01a57c959c168  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
325bb63e26bc83cbac41e3f1549b1e41723687e92706f34aeaaa7686dfb05743  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
c2508b339e926ae1ed45682224141b5d3f128e3bb1601c009a829f4cc9351a80  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
4de7c2faa4417825ccc037ec7440c5991c7a514788479d5b3306cfc99407729a  workspace/routes/timing.json
05c9b1dc58f4ee642813392be88dbdb44f7a61a349a0b2468d116b7734118d01  workspace/signoff-rules.md
cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  workspace/simulation/sky130_fd_sc_hd/LICENSE
d2244586d860af05157a2555a49602a5dfff178f636a797a7c892e8d395b74a8  workspace/technology/pdn.tcl
6aeade350bf498177ea61506db8849a064a71848b05c18ad6a6e1fc5d62c962a  workspace/technology/setRC.tcl
7f25277b66bcbc7d7cb9f0984d4df759f3f8d7cf59badbb07ce742a265507fcf  workspace/technology/tapcell.tcl
b4b280f0d5f3d52007e2531d2abd74d7f4aa600ceb9fffdf3041c781fe82ad8c  workspace/technology/tracks.tcl
22c95328ef3fcad7cea18983623e5c004d1f0d2aebaedbcad2e677f2cd56e8aa  workspace/timing/15000000fs.sdc
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-6b44298945f33d93,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-6b44298945f33d93 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-6b44298945f33d93 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-6b44298945f33d93 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-6b44298945f33d93 --chown=agent:agent workspace/ /workspace/microwatt-fp64/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-6b44298945f33d93 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-6b44298945f33d93 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/microwatt-fp64 --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/microwatt-fp64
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
