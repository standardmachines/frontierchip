# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-ee6fe2456a48b734
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# opencores-vga-lcd-power, rest of this Dockerfile 3f5ff713e6346336a713e6fb36c7352b38a86614b9debf52999e427d02ed77af
f70a6b625cbb4be5051cb9798f686eb580c1d9e0b964ecd9e300dfaf2101bb33  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
0125efe726ce04dfdd9f0722a814a7f56d5049a687624530d4c184ed9fbef822  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
2cd3064b72485a81880c7628e4eac1e453bef9e06aa22922560e5045d6aaafa0  submit
20e50fe7aae3e56378ebf0417d9de904f55a0e61e4df315333e632a4d3555d95  workspace/LGPL-2.1.txt
338f8786851908ade02b898b487d4314458cdf79514147019cadb5ec6ea3fa4d  workspace/chipbench/LICENSE
d38dd63fd46f0fe32ba9aca51554435571c68430127bcc0c3f912b6651c1f5d0  workspace/chipbench/flow/designs/nangate45/vga_lcd/macro.v
9854fce7e727d33385c330520d9f39a86c5cea747a0b2c564673813257828802  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/generic_dpram.v
7d109d6739356d896a2e15f2ce157035348725ea1c75cadb7721d1e960754ee8  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/generic_spram.v
8ecd153830822ef5f1dd0b352067f72d8b08bbc3e8d360cc2b38175cd07f8d33  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/timescale.v
aee162bf83938fad43286b1b5a7f7cbf564b6b64612d8d88c0c152338e828be9  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_clkgen.v
1b4e88a5092dd20bb7a67e67e9e3eeec84e5cc6b0fff144cd37b44af12cc1184  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_colproc.v
937f5ec6cc1680aa3dc445eab0f9ba412e49c9ee65b4168450ec85f87d55321f  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_csm_pb.v
29a7682c3b0fde6d6f532a40fb4465234d765d37287fb5486360f68551c8ca90  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_cur_cregs.v
396c5291c683814dd100b724c992560e212bdbb36378845b1af251da0d24cc75  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_curproc.v
dbf4a77dcaf8dec2030afb8b7c54dc3cc9b2913eb421624cd4e17dc252947cee  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_defines.v
8ee94bb7f1a593da2bce8e78c9362aefc4062c70549fe59e04393b8fd8e43d61  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_enh_top.v
6ffe9f2d5095c319cffc502ac6bdb04b9ce4053a591540701b6599eeea570a5b  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_fifo.v
32866f407c2392ab29ab95bdddfc6616d66f3c5b26d670dd0505a41e4a2f80b4  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_fifo_dc.v
f956c2280a4cc2485a8beb6c23c4f8eca2b2fdc75703401d13eb302314237ef9  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_pgen.v
a6c4d3a57a5b49b9968274ff89b4d7db170504de59596989b7797ff0bf92d13b  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_tgen.v
a92cf86176323db4c204ade5f6691165dc650dcc3240bebbda0751220e96b8e3  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_vtim.v
88089e515368ed8a7bf75ee079ec7b03d1156e4fd5141260a25171628f751269  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_wb_master.v
fc162151dc3bf184e20eff63db9834e2c72cedee5a68f273ce8f4422447188d9  workspace/chipbench/flow/designs/nangate45/vga_lcd/rtl/vga_wb_slave.v
51393681c57142a2582015d49b6d24d7a364611d66badc4f28b0c261f3b6507f  workspace/chipbench/flow/platforms/nangate45/fastroute.tcl
eb43f291dfaa783dd07090caa17de51a6d0f0efda0fba31bedd8aa63e7cd1bc0  workspace/chipbench/flow/platforms/nangate45/grid_strategy-M1-M4-M7.tcl
571f73a06074922a6488df73dfb346a86c0d3ee76a953d7d29867df8632941cc  workspace/chipbench/flow/platforms/nangate45/make_tracks.tcl
f28668b2d4d3cb10876eb72c0f410d81ce8b67d9420c237f82c215d2903bbb0e  workspace/chipbench/flow/platforms/nangate45/setRC.tcl
f8f251f48384f992c9225bd144a036b27fc71b37186f27b199dafd3607024c26  workspace/chipbench/flow/platforms/nangate45/tapcell.tcl
2c54336eeb11c502f8d1af3623f87a9d715e68f55881d0899c17d2ab173a5d98  workspace/closure-clocks/2000000fs.sdc
392e514f47819da6185d4af3a20dc469b45f46fe1beca802632ba031f67c9406  workspace/closure-geometry.json
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/data/scripts/routed/nangate45/notices/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/data/scripts/routed/nangate45/notices/Nangate-NOTICE
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/data/scripts/routed/nangate45/notices/OpenROAD-flow-scripts-LICENSE
67584cac5c3f6e69830975faa3cf1ba006e635472c986e22fb6062818d418485  workspace/dataset/data/vga_lcd/constraint.sdc
a5ede3b526a21256c3b792c5588ba2c01793bf1c3e586c706c459cac217f999a  workspace/dataset/data/vga_lcd/def/macro_placed.def
d324d42b8206f6f2e13e06cf38c25a48fb1ed823b52716f061e9a55c872f8b0c  workspace/objective.json
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
0af97a5e68e9e3a272384aa04a6a7b66be63abdaa5221330c2cb5a7508bfcf39  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
3f9e97b0b45cfccb88ddf8a7fa7fc658ed01138742c85b44f2072abbf3ca68fc  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
22f92e54ea467d674dbd8c219bd9a8e723883cb5ad08ebd17d13839284ec8c81  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
675a5acba4d39eae8bd16f5b0fd30ff7ec1a8a2708f509a8c41b5815d4dd2980  workspace/routes/timing.json
3ff17d68abecdc45bfb27eee2ffbf48bd12f376cb82edbe320179182fe969209  workspace/signoff-rules.md
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-ee6fe2456a48b734,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-ee6fe2456a48b734 --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-ee6fe2456a48b734 --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-ee6fe2456a48b734 --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-ee6fe2456a48b734 --chown=agent:agent workspace/ /workspace/opencores-vga-lcd/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-ee6fe2456a48b734 --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-ee6fe2456a48b734 --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/opencores-vga-lcd --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/opencores-vga-lcd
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
