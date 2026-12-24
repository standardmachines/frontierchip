# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-1972e34770f2a394
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# coralnpu-scalar-power, rest of this Dockerfile a60deb1e1390f33f7326bf505e1d71b81c6035429ab3ec0a36af374cc6f688cd
04745e2768a6018a9ab90b189ff7137ee7842d90b882dbd62dce0f9ec003fb45  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
c44347bb8cce39919651f9a732569e9ddb2a181ddbaba63372949253344f30e7  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
9336f8fc25e8417ca293292e0694e1f783b8d88d3f0fd0da36b5b6e2d151c5bb  submit
4cf80e702f8136947672d406805068bdae8794eee79439498d2df4795d45c42f  workspace/closure-geometry.json
48b55ba7a516d3a330489d8f6aa0e2c04d890c996e292a44b6bfb40f130cedb8  workspace/constraints.sdc
df0c04b7633a00c037310e9b7ee66d77edeb9c5be23879a3bad449f5bec140f6  workspace/licenses/ASAP7-LICENSE
2d4ccc26693e0109bc7038f6765c3c3b4363ad52904ad31c712bde7a7eb3212c  workspace/licenses/ASAP7-ORFS-README
e9b9d2a2fe64cf5902740a6e2e9088557e8eba1f02cce8a5ba1d2b22f7119c8d  workspace/licenses/ASAP7-SOURCES.json
28cfc93cb2b552192bc316259d2c2a1aa5a980018cda1c5cd9b1143c9151aebb  workspace/licenses/OpenROAD-LICENSE
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
24c634051b1868b327d26c0d59997f0d89e7eb248541444a46de97fdfda419d9  workspace/objective.json
c03198716397af99dae44f73df9e55f6e910eec9814e0fe2a1d1cde6cf24aca5  workspace/pdn.tcl
30aec2d9b238a1d686fe524be82b04b860ee04c7edbf950ca86cc3f7230d1674  workspace/program/source/FPnew-licensing.txt
58d1e17ffe5109a7ae296caafcadfdbe6a7d176f0bc4ab01e12a689b0499d8bd  workspace/program/source/LICENSE.Apache-2.0
c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4  workspace/program/source/LICENSE.FPnew-Apache-2.0
93b73d82e2a9049adbee0a6c4c3327fdcaa5acdb2217e669e196bb3c60c2b0e1  workspace/program/source/LICENSE.FPnew-SHL-0.51
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/program/source/LICENSE.SHL-0.51
a350e1c9523151c74db3f5dcaaef8c77547f6808711e6430d8d0b6943f440e62  workspace/program/source/NOTICE.txt
5950a5150836f39a18ea8fa0ae6a5dd955213cca36b9215ac4e3f843609f2317  workspace/routes/canonicalize.tcl
add988448e8bed63f26dd5601ec229bf5312d6b65d58ed23b221cfc60d02e224  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
4f7986438a22378da7d94a7d0042bfa00305169744d6e13913e5eb5206042833  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
20805f966e2b6f310da5d4a8620ab30ac7d9b100537c75fcc30af49fc3a44504  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
2bcadb89aa81bb614af8ba93c0a3ae1eaae16899734bdec7566f230fe017552d  workspace/routes/timing.json
1f2bbc195b5232c88db306988e1265dfc276cb6316eff3d4a7e8337408fb812b  workspace/signoff-rules.md
ce6e29fe23b648839009c53035901066653d5850f9419ba85169c715b2cebd14  workspace/technology/setRC.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-1972e34770f2a394,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-1972e34770f2a394 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-1972e34770f2a394 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-1972e34770f2a394 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-1972e34770f2a394 --chown=agent:agent workspace/ /workspace/coralnpu-scalar/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-1972e34770f2a394 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-1972e34770f2a394 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/coralnpu-scalar --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/coralnpu-scalar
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
