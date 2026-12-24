# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-5e59a051bbe6e7da
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# ultraembedded-jpeg-decoder-power, rest of this Dockerfile ed9530dce36bd202205e05942472aea29a825140621540782ce95fb4da3a5e46
4a03451ea3eaf4869ff8e0ff6cbbb4780bfac24920e4b8be08848c8bc1692ec2  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
50be368f01b4e7f7133aef2939fdf767f8eead07cde70f2eada0ba14c8a480ce  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
b77eee7605f80668fffe0520e80fc1e6e297eaf85610d3735e21bb549c234193  submit
c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4  workspace/LICENSE
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/NANGATE_LICENSE
a9776116140a85b7e68a6615156a831a3d51f027724636127a68b6c2fd4e9630  workspace/closure-geometry.json
a6b00c83d5a6dc1635d0be88f9aac1be25b557931c00fd3e715abe6682c9bca2  workspace/constraints.sdc
806ac3ab1159c1624d70b6e2292e41d13abcd1d6e69151758353a44d587d5034  workspace/def-exports.json
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/make_tracks.tcl
87d3b64a3dc68297a249a89060e1871f087950fbc27d42218aa89bf11cb57453  workspace/objective.json
13f6979391f4e5373b6e0b9e9df6f8f07f69787e970e13e5d170f830b83006db  workspace/pdn.tcl
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
941bd78a7248566bc6d5f74d197ab45a88ea4448866a593c43a6b7ab66bb119a  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
ed2fd2a251c0a1e8ff48af571df3007df83a18b104f8d40d292d88350e3ed31b  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
20805f966e2b6f310da5d4a8620ab30ac7d9b100537c75fcc30af49fc3a44504  workspace/routes/sdc
436d4ba6ed2a90f268260c7fab9681764ef4cc676fdf31a472a1858d1b4cffaf  workspace/routes/seed
eb6d4dd0deeb312b12fbca4df5e9b28da4035eb2a763b53bcc4e90cb4ed79a30  workspace/routes/timing.json
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/setRC.tcl
bbc6bb5c0ddbe624ac8a526ff92eda362ff51311fea214008cc2026ecb613786  workspace/signoff-rules.md
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/tapcell.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-5e59a051bbe6e7da,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-5e59a051bbe6e7da --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-5e59a051bbe6e7da --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-5e59a051bbe6e7da --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-5e59a051bbe6e7da --chown=agent:agent workspace/ /workspace/ultraembedded-jpeg-decoder/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-5e59a051bbe6e7da --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-5e59a051bbe6e7da --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/ultraembedded-jpeg-decoder --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/ultraembedded-jpeg-decoder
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
