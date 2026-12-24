# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-f28a23e58ab97eed
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# quadrocket-cluster-power, rest of this Dockerfile dad6e6fea59b3c256af95b885c0081b21618f47ca80bc8fa184f83dd85906bee
6a96a82ce4d8785c647b2847126c9e9a45abfe9eb3897a6d07a5b90be11aeaf7  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
f5babfefaa9314837c4cef4e732baddba55ca54432eff0c49a145296fd76c2f8  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
c9d8363a80f2186c4d5ed6b2f139477b12e1c7a24394ee5160d95464e0ae4934  submit
a2b6bd2289949f9f12b52c090ef46020c82e97ce80fa7f44050b7153eff9bb9d  workspace/closure-clocks/10000000fs.sdc
47572ff4d9ed7e6d5c40612de2c1db4ec7395769f688e61f65f9810a0beef87b  workspace/closure-geometry.json
e85e3035b602bc7eae6949da2aadf8cebcd0d61cca29f2764ab2ee298efe36c6  workspace/geometry/read_fixed_seed.tcl
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
0dff9c3cc0950c7ae66a0d88eec0cee96a978d0bb3525a9cddc309fcd860b004  workspace/licenses/chipyard/boom-LICENSE
c36c8dd92ba95a48aaed1b89de09a636d5a4e1dd2e726428d0c0b3644a267cd5  workspace/licenses/chipyard/chipyard-LICENSE
63b453c2c3f5e5d31007f55eaacc2b72e8b7a40e6ab33eae6972ba010fa7acc4  workspace/licenses/chipyard/chipyard-LICENSE.SiFive
a750f7f60edf8ed0479e399ae319301131bf926875c794a517f3a83306b071ea  workspace/licenses/chipyard/chisel-6.7.0-LICENSE
c41aaa8016faefb6d266f5cfbbaeefc32b5ae0ff3c67670be2b1b0cf291ef6e0  workspace/licenses/chipyard/gemmini-LICENSE
c3b204bde93ad5054b0797fdbbb23a36e68d25672dc2d5ed39c3f69299457fac  workspace/licenses/chipyard/gemmini-rocc-tests-LICENSE
8e0236c9027ba0a243febb71f0e3dce559b50658f8d14fab31a626c9f214fdf3  workspace/licenses/chipyard/hardfloat-LICENSE
b40930bbcf80744c86c46a12bc9da056641d722716c378f5659b9e555ef833e1  workspace/licenses/chipyard/rocc-software-LICENSE
54349a017a8a0876fcc5ef281fc37aedbf5a008158395eaad0f589ade7f019cc  workspace/licenses/chipyard/rocket-chip-LICENSE.Berkeley
8d0cdcf66ae00aefe3b2f4d48798bca923651cb1ad297ff007b16cfab122ec00  workspace/licenses/chipyard/rocket-chip-LICENSE.jtag
dc7e40dac5108db5c7b8f782fa7b3aab54b70e5a8d7129301bb735b049618ea6  workspace/licenses/chipyard/rocket-chip-blocks-LICENSE
4ac4fd9919f4337d3f7e474f018dbeb4a62751d8f792c5b10f0ac236e1d051e0  workspace/licenses/chipyard/rocket-chip-inclusive-cache-LICENSE
907d2b6eb83b0fc38fbf7edc96c1d15eda47e7c8bb0e3850750e1cbffbfe1d32  workspace/licenses/chipyard/sources.json
eba57d4e1ea3d0129496fe9651e426b949e82523cedf18415319962c67c7c760  workspace/licenses/chipyard/testchipip-LICENSE
dcdbde64dd3efd425dc81be020b39d2c33ddabbb362ee864e797451e161e9d4c  workspace/objective.json
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
1fe9f47b53fb6183a35220eb809e03429a455e2fbcde4a7e2c81919548424c04  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
e0bdfe0aa55a609825ffb05f8dde1850fe17d7a682b2bde0581ed705c4e4b55e  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
ad9cf508842067e03575b3dd16d6d6666b37058c0397bf3182bd390a85c75646  workspace/routes/pdn.tcl
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
272f5d1be1c0e1952fd7e675aac02f445f29e98bd9b33afce9699bd26544406f  workspace/routes/sdc
97e32d036694f98abb668a334775bda6f6c6178593845cc7fe72dbcd9e6614ef  workspace/routes/seed
0d383c627600f8449e7fa99b89fbf4d73f92b2b1d6df268b2c372dd12dc1e88e  workspace/routes/timing.json
c48c06cd8be851446942e8e290a216dd014c0814f3ba3c71e8ca5b467d20ee87  workspace/signoff-rules.md
6ee39fe360a870b0dd4731a206882d2a2b6c1e54ad8612152460e36c9e95e0dc  workspace/technology/fastroute.tcl
13f6979391f4e5373b6e0b9e9df6f8f07f69787e970e13e5d170f830b83006db  workspace/technology/grid_strategy-M1-M4-M7.tcl
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/technology/make_tracks.tcl
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/technology/setRC.tcl
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/technology/tapcell.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-f28a23e58ab97eed,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-f28a23e58ab97eed --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-f28a23e58ab97eed --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-f28a23e58ab97eed --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-f28a23e58ab97eed --chown=agent:agent workspace/ /workspace/quadrocket-cluster/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-f28a23e58ab97eed --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-f28a23e58ab97eed --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/quadrocket-cluster --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/quadrocket-cluster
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
