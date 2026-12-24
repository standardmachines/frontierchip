# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-5feddeac3977e546
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# core-v-hpdcache-power, rest of this Dockerfile 9818a60bba54803b90c5f1767ed58e1b4dfaf7a5dbb99b926797b5dfd9f66485
e884480371987940436a5b40246ce0ebedbdd67f8bd3b335fa6381ae7a45cb1d  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
c5b161a3f88a341fd77c2fe9f7002a865e8563bfb009f912b4144ab9063164f3  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
d6d5b3536157098e6392bba892a1611b8577e7261ccacc3e99ea66a25aad684d  submit
1d68cafdab055a08e37a71019958aa6836e67512afb1399fbd668e6708f8ad72  workspace/HPDcache-LICENSE
8704f953cfea97e7e4a3107d7426892a4e601252452c3ff102a54346966f1762  workspace/closure-geometry.json
407db01b28325448311362048de8c14430c8b6ca20101b0ee5a48f866a368490  workspace/constraints.sdc
9c45cdd4c121940a2f1a30f5b8d6166ffb91919a33dd620ecdf05d2aad921fad  workspace/def-exports.json
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
b350f062177090bf2ce942d52e1e9c2fab2f96a0d93b50ae2dc2cac8f9ff4b84  workspace/licenses/bsg-fakeram.txt
00007aed66be5f55055c7e77e3636508de13ce33cc5c26f4799ed5ede3df3b32  workspace/licenses/cache-sram-source.json
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/make_tracks.tcl
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/nangate45-LICENSE
61b0549878c9584f66a8e843b7c92905c1444c925a882933ae448601318a79c1  workspace/objective.json
6effb897d5117ca2a96e15d7ad1d1655beeacd04b5a64e5b686790aa1cacbf7a  workspace/pdn.tcl
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
df1fe97d800ccc66e2b60ed24721349eb3804d6c05ecfd59d92f3269297cec60  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
675020dc86bc37d13e554509ebc3fc8d63114444b93e32949a03a76cbff9635f  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
20805f966e2b6f310da5d4a8620ab30ac7d9b100537c75fcc30af49fc3a44504  workspace/routes/sdc
436d4ba6ed2a90f268260c7fab9681764ef4cc676fdf31a472a1858d1b4cffaf  workspace/routes/seed
1b7bb733d0cfc43203424f2555a5f3ae30edfe504c2bec38e318b59663f95a8c  workspace/routes/timing.json
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/setRC.tcl
b7c1bf8b061f623e0fe693efc8a37cf640f7e2919abe5477c3d945d0f8fa947c  workspace/signoff-rules.md
aa76331588a771e1a8c480b68a06cdf74a1d4ce6f7208b6938a56fe5a1d03b03  workspace/sram-semantics.json
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/tapcell.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-5feddeac3977e546,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-5feddeac3977e546 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-5feddeac3977e546 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-5feddeac3977e546 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-5feddeac3977e546 --chown=agent:agent workspace/ /workspace/core-v-hpdcache/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-5feddeac3977e546 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-5feddeac3977e546 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/core-v-hpdcache --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/core-v-hpdcache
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
