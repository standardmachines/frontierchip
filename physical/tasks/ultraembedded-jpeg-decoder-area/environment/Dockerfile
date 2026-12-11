FROM ghcr.io/standardmachines/frontierchip-physical-agent:v1.0@sha256:04628df04b47d1af3ca386a959f584cc3b9139554dc23de69a557cf70d3b6850
USER root
RUN test -x /usr/bin/python3
RUN id -u agent || useradd --create-home --user-group --shell /bin/bash agent
RUN useradd --system --user-group --no-create-home --shell /usr/sbin/nologin routed-custodian
RUN install -d -m 0711 -o routed-custodian -g routed-custodian /var/lib/checkpoints
COPY --chmod=0755 submit /usr/local/bin/submit
COPY --chmod=0644 routed-history.py /usr/local/lib/routed-history.py
COPY --chmod=0644 episode.mk episode.py /usr/local/share/frontierchip/
RUN chmod 0755 /usr/local/share/frontierchip
RUN test -x /usr/local/bin/openroad
RUN ln -s /usr/local/bin/openroad /usr/local/bin/episode-tool
COPY --chown=agent:agent workspace/ /workspace/ultraembedded-jpeg-decoder/
WORKDIR /workspace/ultraembedded-jpeg-decoder
RUN chown agent:agent . && install -d -o agent -g agent /home/agent/.local /home/agent/.local/bin /home/agent/.local/share
ENV HOME=/home/agent
ENV PATH=/home/agent/.local/bin:${PATH}
USER agent
RUN /usr/bin/python3 -I /usr/local/share/frontierchip/episode.py --install-makefile
RUN make -n status
RUN git init -q -b main && git config user.name 'Hardware Team' && git config user.email team@local
RUN git add -A && git commit -q -m 'import physical design'
ENTRYPOINT []
