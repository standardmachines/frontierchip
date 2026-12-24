# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-b380dbcf1d68aa65
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# trainable-neural-network-power, rest of this Dockerfile f90c89c7479c316d246c5fe2304a1c6fa206c1e7b0f2b4ec8257b8d6754e843b
e64b04c4c1cce9b8e49098224974bed1efb263a4e7f968050692c7313f27ea0b  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
d5419d2050267e8acbf432916e4c023d696810009290f2a65ce67169c2f04618  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
5c9c95a5947879ea3743f7cf8fad0823c14fcc38ee406875b7511141ba136a6a  submit
df27491db477b54f58d7ab44eb34b1ddb00373e0cc2d94f5edee4d79bb934e4c  workspace/closure-geometry.json
ce298b2d272baa50ba69258208791a758073b9c3143c616b700177f742182342  workspace/licenses/NN-MIT
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/ORFS-LICENSE
cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  workspace/licenses/PDK-LICENSE
72f0d0f293dfc49eff6d0922405f4db1623fb7cc98689c70a593da5153751868  workspace/objective.json
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
21cb9ca43133235b62287fa572272448d17d457bf046f3d99362b869c9cfb048  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
8b267b8b1ccc8a0ee30831e86f0f7334cf49bb5fe96fffb616b8754df9d49f50  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
b2b3fb9135b0b49586fe63958f7ca6f1882ced86e7f322064aa6c008c35a192b  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
3346461f1fcaea1640fd639548d7e2850d1dd5ab70fe3fd180e83a59e6e08319  workspace/routes/timing.json
462e4bfcd0f97fa6e3934f85a52a894c9336b11a167e45e3514f7557a8b503b6  workspace/signoff-rules.md
a84110f70e0ff1540f4cfed6730d56b3011c6c06a6c897a4bd600522bb175dd3  workspace/technology/fastroute.tcl
b4b280f0d5f3d52007e2531d2abd74d7f4aa600ceb9fffdf3041c781fe82ad8c  workspace/technology/make_tracks.tcl
d2244586d860af05157a2555a49602a5dfff178f636a797a7c892e8d395b74a8  workspace/technology/pdn.tcl
6aeade350bf498177ea61506db8849a064a71848b05c18ad6a6e1fc5d62c962a  workspace/technology/setRC.tcl
8e99b4e8b016db0713029ebcae6b2cc2aedd9c2c49682e2f23521dd0b1a2085e  workspace/technology/sky130_fd_sc_hd.tlef
7f25277b66bcbc7d7cb9f0984d4df759f3f8d7cf59badbb07ce742a265507fcf  workspace/technology/tapcell.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-b380dbcf1d68aa65,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-b380dbcf1d68aa65 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-b380dbcf1d68aa65 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-b380dbcf1d68aa65 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-b380dbcf1d68aa65 --chown=agent:agent workspace/ /workspace/trainable-neural-network/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-b380dbcf1d68aa65 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-b380dbcf1d68aa65 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/trainable-neural-network --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/trainable-neural-network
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
