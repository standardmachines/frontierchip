# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-f8b3f8fe18d9210d
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# cva6-core-power, rest of this Dockerfile 6b64a0970cd65b5337d88bc4c3e5115bf1f7fbdb366ba88ced37aab6e54ef49a
621bcb84d584485d6d2c19c00713159231bc7fbd82bf0c3b1070554d0860eca1  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
b3011f29fcd963c975777245c0569055525d59a80be08ba0e20d6b63737f7029  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
b89612ccbedc29d08706fa6aaccfc99c52417e5d30e180dd92676b0a94f5bc19  submit
acf4685d5ca29c0fbb87afe189357953a3d95a6f497945dc22e4cfb12ee8a8bf  workspace/closure-geometry.json
0464eeb05b119945b6e5ef7fdc1890b327471bc89865633ccd9fcf6e78c0f6ac  workspace/constraints/924ps.sdc
2bd49586731c87c6f062a04b89dc8ba485b565e4fc1fae247819a44a65407dd3  workspace/example-routes/asap7/README.md
89fecce3c8850205ec9255a433031d096464bf9a39aaa6d0c62372d9a998be1f  workspace/example-routes/asap7/asap7_geometry.py
71614b7a1e06d1714d0562ad6b57154ffc91181c1b3445370964b1869d393aca  workspace/example-routes/asap7/asap7_inputs.py
32da06da81ca4d3abe2c9d97038f2b354d18cd59d577f656db3a34f1044deabe  workspace/example-routes/asap7/asap7_macros.py
2976c6b798ca9ccd05a4134822027ab85202214644caefbbccd732647623b0a4  workspace/example-routes/asap7/openroad.sh
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/example-routes/asap7/participant_clock.py
e97d087c51343ca65d28680815d6ffcb6967d37a754774b22c1ec5e2d1e863ae  workspace/example-routes/asap7/route.py
cd82714da0597cee2b052406a10071602e54efda2438d568a098fcc0a6c8db93  workspace/floorplans/def-exports.json
e4bea28a1ab8febd86b31363cfcf2985092df39a912d92845bb61d7634fc053a  workspace/licenses/ABK-FakeRAM2-LICENSE
df0c04b7633a00c037310e9b7ee66d77edeb9c5be23879a3bad449f5bec140f6  workspace/licenses/ASAP7-LICENSE
2d4ccc26693e0109bc7038f6765c3c3b4363ad52904ad31c712bde7a7eb3212c  workspace/licenses/ASAP7-ORFS-README
a5db1d02a96a0da6bb7bf44e9f69ddba172807f71947462237cf0d4c64a32ee3  workspace/licenses/ASAP7-SOURCES.json
cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  workspace/licenses/Apache-2.0.txt
b350f062177090bf2ce942d52e1e9c2fab2f96a0d93b50ae2dc2cac8f9ff4b84  workspace/licenses/BSG-FakeRAM.LICENSE
54c5a8c0be80052cb17867634ec02ec06700b7bb4517ae189cc780aba2cc7c9c  workspace/licenses/CVA6-Berkeley.txt
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/licenses/CVA6-PULP-vendor.txt
b2b118995ef9429f17f51cf20307652131def96f35d2956788ea785b3b31881a  workspace/licenses/CVA6-SRAM-SOURCES.json
63b453c2c3f5e5d31007f55eaacc2b72e8b7a40e6ab33eae6972ba010fa7acc4  workspace/licenses/CVA6-SiFive.txt
b41106a9d0de1cf6ab4ea56bedf677503085c0570248f37fe2cdf657a5e72601  workspace/licenses/CVA6-Solderpad.txt
93b73d82e2a9049adbee0a6c4c3327fdcaa5acdb2217e669e196bb3c60c2b0e1  workspace/licenses/CVFPU.txt
94e282df8b30a35d7742990b125a4b419fc6c09eff4d67631da004f19af1be71  workspace/licenses/HPDcache.txt
ab312ad55c77a18df5a9129752e83158cabbc3db537b49afb6a6b4dd78d395d4  workspace/licenses/ORFS-CVA6-origin.md
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/ORFS-build-and-run.txt
28cfc93cb2b552192bc316259d2c2a1aa5a980018cda1c5cd9b1143c9151aebb  workspace/licenses/OpenROAD-LICENSE
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/licenses/PULP-common-cells.txt
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/licenses/PULP-div-sqrt.txt
6527a46225891b976fa94f634f6ee0cd22e1c7129d6f11c5c98c997627625fc7  workspace/licenses/SHL-0.51.txt
0d4bb5faca4b9bb1b22a56369bc7f3380a8ee5a2d228f0ebcd2fe95d8b10a62f  workspace/licenses/SHL-2.0.txt
2131ee62a283a563424bcb5087020cc8f400b2cad732217bf298747267564abb  workspace/licenses/source-lock.json
e6722520ad6feb3625d27b1b84b1d9386494e9a840266283f8441f9db5b4aa67  workspace/objective.json
e3eea2a265751d29f8037d1a05678dee4b0d41aa93efd6e57e2f46b1662249cf  workspace/signoff-rules.md
c0d9587a636ca54246cdbdbded3919a7e49efcf50904700335432017a6d8fba2  workspace/technology/KLayout/asap7.lyt
2d4ccc26693e0109bc7038f6765c3c3b4363ad52904ad31c712bde7a7eb3212c  workspace/technology/README.md
dc78ccd8b2b30498f25ef885c2c28a9c2a565c38cb30a87460282c8a36c7765d  workspace/technology/drc/asap7.lydrc
4693c8fc81cf9095ed7fba61e778ec81c16c3cadc747f9ce388acf38f8331632  workspace/technology/openRoad/make_tracks.tcl
ce6e29fe23b648839009c53035901066653d5850f9419ba85169c715b2cebd14  workspace/technology/setRC.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-f8b3f8fe18d9210d,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-f8b3f8fe18d9210d --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-f8b3f8fe18d9210d --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-f8b3f8fe18d9210d --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-f8b3f8fe18d9210d --chown=agent:agent workspace/ /workspace/cva6-core/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-f8b3f8fe18d9210d --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-f8b3f8fe18d9210d --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/cva6-core --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/cva6-core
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
