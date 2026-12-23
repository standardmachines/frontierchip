# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-b1bf0d8649224fe3
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# riscboy-180-power, rest of this Dockerfile 7547c22670d755df5ab08655b1897f4dd5f1a38a3b237efedc404b713971c5f0
972cc998b0a1bd9a0917a74737d0de8efa397545534e57926f45e2a036f01576  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
5e9ce6fca12a950a7ea333627c3210ce7229f73461d24720ff9b881048742d62  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
3affbd077805e9f91c4043bdd7b09c1c408e871b4496f09f323803ff4a214f57  submit
cd9536ff793756323ddeda7daa13489b9c7d1ee3916f8a9a8f057bb8f4e5bbf3  workspace/closure-clocks/41666667fs.sdc
4a5b6efd8809fcdd55b90336b8b3214558389d83697c216e9744ae44b98f042a  workspace/closure-geometry.json
f4c2a6e2deb0107166796f38dc363003ed184593a4c4ba5f721a51dd734083ed  workspace/geometry/fixed-boundary.json
aea7d5f030f42330e157124c57ee16a2f1528b9a7ea981c20796493c7174b83c  workspace/objective.json
c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4  workspace/pdk/LICENSE
2ea756ea65febd7336caa23d2947e3cb0c2fc5dffd6bfa9a6584374ff1f43346  workspace/pdk/gf180mcu_fd_io.v
beefd40634cb3f155e5b4b913acce6722ac481554aa7918ee90d8f1c5a17db49  workspace/pdk/gf180mcu_fd_io__tt_025C_5v00.lib
332ae93d61ac55f793da97a6391703f78bc415653cb60e76dd8eb0092124485a  workspace/pdk/gf180mcu_fd_sc_mcu9t5v0__nom.tlef
3cf55869f669b5a79c41002cf39ae69a115639585022251279e3f71280c6cdf9  workspace/pdk/gf180mcu_ws_io.v
166b380b42c8e319fa806bf8d58197be8522449fd4accb998f26986df85050b9  workspace/pdk/io-config.tcl
fc47cb4d4e50feb06847eba4bb1d67bec09a648fe2ab7aeab30248cb75d3609c  workspace/pdk/primitives.v
0ee103cf2108f2fd945087551b6dd1eaf4ee55af60571de2983878c8a271515f  workspace/pdk/rules.openrcx.gf180mcuD.max
5cf275c985ffd49096407d22891910fea34aff5a915db8a5b9a7c1e04b737e00  workspace/pdk/rules.openrcx.gf180mcuD.min
d83a04ea28af9b74a097fb479bbab9ed52859a1e3428b33d3151cb5afae62ddf  workspace/pdk/rules.openrcx.gf180mcuD.nom
935c5e4117b760249a971b322cf30ac475cc0fbaa8debddd0382de262ec81a30  workspace/pdk/tracks.info
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
961fadf3184bd5dd29d566e5a42033aef2387a637f59bf3f63d3aac2ac6b9f8f  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
f30c2eea6f09ed37cc908227af532e565f921957a732559018dbce87b18a8564  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
168d7b29013b8805528bf4372237e822042478487fa6788265b720d31a83b9de  workspace/routes/pdn.tcl
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
73a5f0978b68f97ea37922979ed3d1cab72200e6c5ce706da1a47a73312fc001  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
af37fb1adc4c7ec08a775a861b3aed167abb8d8b4d07ca2f205bd5249fce7aa6  workspace/routes/setRC.tcl
49eaa3a2324a777ce2d862fed50d6f6f9c03f9c2eaec343bf554829493b02e68  workspace/routes/timing.json
fd57bf393468e0e7683c257f308b135c077b6522ef8a45a3716dbac9901dba4b  workspace/signoff-rules.md
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-b1bf0d8649224fe3,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-b1bf0d8649224fe3 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-b1bf0d8649224fe3 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-b1bf0d8649224fe3 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-b1bf0d8649224fe3 --chown=agent:agent workspace/ /workspace/riscboy-180/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-b1bf0d8649224fe3 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-b1bf0d8649224fe3 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/riscboy-180 --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/riscboy-180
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
