# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-73802eb481bbe1ba
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# swerv-eh1-power, rest of this Dockerfile 9b72f05eeff7f7cd376a39ac5f6394f3655c8a0065ded19b516613779bbb58cd
e0c26b8e5efa222fbac1deea0f73100e6f57b58696366c0bad2bf73b558f87c8  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
d7930120f418ae2d6a1d44a40f707abb51ff80dac3e518bd3001632fe5c998f4  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
a2fcd4c9a4caccda58943a2081fbdeb20291b17c1da8f8567f3fad8d0da0bd38  submit
b350f062177090bf2ce942d52e1e9c2fab2f96a0d93b50ae2dc2cac8f9ff4b84  workspace/bsg/LICENSE
338f8786851908ade02b898b487d4314458cdf79514147019cadb5ec6ea3fa4d  workspace/chipbench/LICENSE
5ed69109485d91a411ce23734f60468658f7a681e78de0261829cb450400e0d1  workspace/chipbench/flow/designs/nangate45/swerv_wrapper/fastroute.tcl
c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4  workspace/chipbench/flow/designs/src/swerv/LICENSE
51393681c57142a2582015d49b6d24d7a364611d66badc4f28b0c261f3b6507f  workspace/chipbench/flow/platforms/nangate45/fastroute.tcl
1e2fecddf922b65bc9cfde655f50850b3a98a40862df5c8d146263f38443ae05  workspace/chipbench/flow/platforms/nangate45/grid_strategy-M1-M4-M7.tcl
571f73a06074922a6488df73dfb346a86c0d3ee76a953d7d29867df8632941cc  workspace/chipbench/flow/platforms/nangate45/make_tracks.tcl
f28668b2d4d3cb10876eb72c0f410d81ce8b67d9420c237f82c215d2903bbb0e  workspace/chipbench/flow/platforms/nangate45/setRC.tcl
f8f251f48384f992c9225bd144a036b27fc71b37186f27b199dafd3607024c26  workspace/chipbench/flow/platforms/nangate45/tapcell.tcl
78618ebe1a2ba90b1b13f655b5185a79ddc53c6df94cf0ca841926f52e2322e1  workspace/closure-clocks/2000000fs.sdc
6f8e2323d90e41595739db395d002628ef1da6076ed9ebe31b20aa9988efc39a  workspace/closure-geometry.json
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/data/scripts/routed/nangate45/notices/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/data/scripts/routed/nangate45/notices/Nangate-NOTICE
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/data/scripts/routed/nangate45/notices/OpenROAD-flow-scripts-LICENSE
7a2e1f430322608b0043e9414345b19a0191e41fd940749226e5ab34ca09fbd4  workspace/objective.json
32100d831bebca195aca89dd58d1d376824071298894b03457c15f05ba3cf549  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
a481156db06a0469113321e85945b03bd69858f4c7a33ad4bab802b70ac5ebd8  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
22f92e54ea467d674dbd8c219bd9a8e723883cb5ad08ebd17d13839284ec8c81  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
eddec5b78f4689e5535adc03317204c200a4b134b221d21d4d76e565c49360b8  workspace/signoff-rules.md
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-73802eb481bbe1ba,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-73802eb481bbe1ba --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-73802eb481bbe1ba --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-73802eb481bbe1ba --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-73802eb481bbe1ba --chown=agent:agent workspace/ /workspace/swerv-eh1/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-73802eb481bbe1ba --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-73802eb481bbe1ba --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/swerv-eh1 --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/swerv-eh1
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
