# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-ba78fd6bffb78f16
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# opentitan-otbn-power, rest of this Dockerfile 6b1e41b0a2788850548db35f3e5c3c1ecfa1fb0fe3f4e2db584bd29f062825b9
f9ed98a1d16ce1ab4b6a7608391705f2807df60a2e906e258058cdd2eafb7f3c  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
900c3542a76f9008e5aeaaf978c96f8f7b237a3b424929902ae60bc1d3b683e4  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
299bfdfd8d95b517d078b247da64f6d4690cba9d300293b1b1e9f3466b99fe04  submit
625201a118fd2ea1c5727c72afac023ad12751408430050d757a23ed563c1e4d  workspace/closure-geometry.json
4fa9978a079fbf827fc74528efa129359d4c88abb9535b927dd98f8fdbc4b417  workspace/constraints.sdc
47bcc2074b6866ee2f701fe1f4f565d85abe0bd418bca758c7d63e91835f8a1a  workspace/def-exports.json
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
b350f062177090bf2ce942d52e1e9c2fab2f96a0d93b50ae2dc2cac8f9ff4b84  workspace/licenses/bsg-fakeram.txt
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/licenses/nangate45.txt
cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  workspace/licenses/opentitan.txt
63b453c2c3f5e5d31007f55eaacc2b72e8b7a40e6ab33eae6972ba010fa7acc4  workspace/licenses/pulp-riscv-dbg-sifive.txt
93b73d82e2a9049adbee0a6c4c3327fdcaa5acdb2217e669e196bb3c60c2b0e1  workspace/licenses/pulp-riscv-dbg.txt
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/make_tracks.tcl
3bcaa19cac7ed12585920e67cc9189834199755ef326f2bfb90bce1e82253e75  workspace/objective.json
13f6979391f4e5373b6e0b9e9df6f8f07f69787e970e13e5d170f830b83006db  workspace/pdn.tcl
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
347f31a6cdf648d8b63eedf327b4cd69b4b53f36d00ca6ce1633de758716a43e  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
e027009878623072e60960a47df70df88562a9dcb786edc07b2eea9be6b9c7fd  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
20805f966e2b6f310da5d4a8620ab30ac7d9b100537c75fcc30af49fc3a44504  workspace/routes/sdc
436d4ba6ed2a90f268260c7fab9681764ef4cc676fdf31a472a1858d1b4cffaf  workspace/routes/seed
6fcf6c8d5610e9272f6a72c7a3a25bb1f6064c4ee26b69220e12276d8fec2746  workspace/routes/timing.json
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/setRC.tcl
edf7fda6937f54e30988651d56a2e2ca6b1baa88f25acfd67beb8f5580d9878b  workspace/signoff-rules.md
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/tapcell.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-ba78fd6bffb78f16,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-ba78fd6bffb78f16 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-ba78fd6bffb78f16 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-ba78fd6bffb78f16 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-ba78fd6bffb78f16 --chown=agent:agent workspace/ /workspace/opentitan-otbn/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-ba78fd6bffb78f16 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-ba78fd6bffb78f16 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/opentitan-otbn --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/opentitan-otbn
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
