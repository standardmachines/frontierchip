# Docker reuses a file from an earlier build when its path, size and time match, even if it came from another
# task. So the task's files come from a build context named after their hash, and a step below checks each one.
# pd/scripts/update_digests.py writes the list, the name, and the hash in docker-compose.yaml.
FROM scratch AS task-files-0fcf962cb67cea8d
COPY . /

FROM scratch AS task-file-list
COPY <<"LIST" /files.sha256
# zipcpu-fft2048-power, rest of this Dockerfile 4110368fc1d89643b0b8bc26f52603e2c4247a3e594458421458842130d1d020
0ff2667c7c6748455b6fc19631e3d6db222fc74876e7d66376f658c10eb62c9f  blobs.json
2f1c9e117df24423f4e84e1d04b65425f2612201860d4a873aefd22d301f8b49  episode.mk
d384d357a24afe25c03ee59db4f6af7bb827830397801907c3607f9b88f262e3  episode.py
68c39f1a628d7803b7ba55bf2d9f70c2bb3d58596608fac9e4e819b594df4262  fetch_blobs.py
afb5a92fa01ac6e1713614dead1785280753e1fe8092602ec0529917eedd72e0  routed-history.py
8131897816d2cbf32f36fd93130ac2c59cb5d045c08b698ae05ba9b7a693b329  submit
b350f062177090bf2ce942d52e1e9c2fab2f96a0d93b50ae2dc2cac8f9ff4b84  workspace/FAKERAM_LICENSE
16eeb19cde9f54d7892909453dcde0210230d82dea5bd6bf8438259c717d6832  workspace/LGPL-3.0.pdf
12f864cfd472b6aceda3135bf07343f935370fc2fe8b47fb84262332ed44978d  workspace/LGPL-3.0.tex
0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594  workspace/NANGATE_LICENSE
bf5ad9d9e4a993c950f90ef78f772f1f5a62d9e932f8729e26c9e71f7111b432  workspace/closure-geometry.json
4d26bc03d7d05aa0bf16d1da1ac4c1a0fe3ceab5d3a3139a8035d5b763e54367  workspace/constraints.sdc
67ddeff5945cd87c8d032eaac2e3708db1837759aa6ee6bbbff60a07828f2e35  workspace/def-exports.json
81cbae84a29ce7e770bf2bc7b178e50bda0ce8de6067aba661b0bc7b05b562f8  workspace/licenses/GPL-3.0.txt
aaf7f1dc99abcd9215d6f3a2d0af7245777adc510e8c29b8bbfc8e064b1d349c  workspace/licenses/Nangate-LICENSE
e6bf1ab7efb96a846d548c1ac320501cbad7458d489015345df9da76ee830f1a  workspace/licenses/Nangate-NOTICE
0e3c8a8cbe5429552764c6531dc454d64f6aa7c1f7128175b5f06070a3de578d  workspace/licenses/Nangate-ORFS-README
d52f4bdfaeceb39a100add7f17651eee539914114998d18543ba601466b75577  workspace/licenses/Nangate-SOURCES.txt
fae0db7a4c00c3125f037e5818e8cd0c8aa5c67fff2e8c558312068e9f2d1592  workspace/licenses/OpenROAD-flow-scripts-LICENSE
8f8fbff8d8e0dfd232307058f6766973742e36f8f27bd1c717ea001e142cba99  workspace/make_tracks.tcl
1fd156ea2fa0cc734c57a1f02c0fb975a58412a00ef6b02956b4f7d66c26340e  workspace/objective.json
6effb897d5117ca2a96e15d7ad1d1655beeacd04b5a64e5b686790aa1cacbf7a  workspace/pdn.tcl
28d6d65928090e2d4dde6b15466fc08c2fe8113c407f21e58582e179dcabe0a7  workspace/routes/canonicalize.tcl
fc36594350124b2a0f66cd212c8bf54b0d669203f327778e898180e66d2ec0e7  workspace/routes/inputs.tcl
25fcbd88e3d801288d57ead4def2a9d0485fb2c755cb8f0bb5f6ed420687938b  workspace/routes/openroad.sh
473604c1f436b5af7aa827b05f771474b8a6a19fd2817f9fdc18c0d2212e4f53  workspace/routes/openroad.tcl
8450bfd895c06bb1dd6ec0b1f36d96faf675b4a93626dbade44c4fcd6d473436  workspace/routes/participant_clock.py
28f65ac67ca4bdb0076313b22d66d487f7bfcdd48a3444fe9ea4ea5bc02cfa4d  workspace/routes/route.py
20805f966e2b6f310da5d4a8620ab30ac7d9b100537c75fcc30af49fc3a44504  workspace/routes/sdc
436d4ba6ed2a90f268260c7fab9681764ef4cc676fdf31a472a1858d1b4cffaf  workspace/routes/seed
b8d463df67e40c309e69f68acaf638aae7857f89cc5b6b58f0438d2ff4b5b2a8  workspace/routes/timing.json
521df813bf4da9d7400df33e3f680c9a328cc720830dbfca1188083741503fa5  workspace/setRC.tcl
8102b18952b82732f35adaeed18decad82f4b1b7b428972980431df92c3fe2fd  workspace/signoff-rules.md
36ee50afd262133b01bebf4c22f335a3741004cdfb80f2fff3e707bad580a4a7  workspace/sram-semantics.json
ed63997dc12c57c5542e4058338c63e63b13773ded5e0f4b261ac41f769299c0  workspace/tapcell.tcl
LIST

FROM ghcr.io/standardmachines/frontierchip-pd-agent:v1.0.0@sha256:ba54423ce715579cdfb21199cd8bafb8d2b385900f4c45e2b6143b7e29512de7
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
ARG FC_FILES_SHA256=""
RUN --mount=type=bind,from=task-files-0fcf962cb67cea8d,target=/task-files --mount=type=bind,from=task-file-list,target=/task-file-list \
    list=$(sha256sum < /task-file-list/files.sha256 | cut -c1-64); cd /task-files; \
    { [ "${FC_FILES_SHA256:-$list}" = "$list" ] || echo "Dockerfile and docker-compose.yaml: from different tasks or releases"; \
      sha256sum --check --quiet --strict /task-file-list/files.sha256; } >/tmp/wrong 2>&1; \
    if [ -s /tmp/wrong ]; then cat /tmp/wrong; \
      echo "ERROR: the files above are not the ones this task was released with, so the build was stopped."; \
      echo "Docker may have reused another task's files. Run: docker builder prune --force --filter type=source.local"; \
      echo "Then build again. If that fails too, a file was changed or damaged: download the task again, run the command again, and build."; \
      exit 1; fi; rm /tmp/wrong
COPY --from=task-files-0fcf962cb67cea8d --chmod=0755 submit /usr/local/bin/submit
COPY --from=task-files-0fcf962cb67cea8d --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --from=task-files-0fcf962cb67cea8d --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --from=task-files-0fcf962cb67cea8d --chown=agent:agent workspace/ /workspace/zipcpu-fft2048/
ARG FC_BLOB_BASE_URL=""
COPY --from=task-files-0fcf962cb67cea8d --chmod=0644 blobs.json /tmp/fc-blobs.json
COPY --from=task-files-0fcf962cb67cea8d --chmod=0755 fetch_blobs.py /tmp/fc-fetch-blobs.py
RUN FC_BLOB_BASE_URL="${FC_BLOB_BASE_URL}" /usr/bin/python3 -I /tmp/fc-fetch-blobs.py --manifest /tmp/fc-blobs.json --workspace /workspace/zipcpu-fft2048 --owner agent:agent && rm -f /tmp/fc-blobs.json /tmp/fc-fetch-blobs.py
WORKDIR /workspace/zipcpu-fft2048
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
