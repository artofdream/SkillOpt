# Generic SkillOpt v0.2.0 image for local Ollama via the num_ctx shim.
# Build from the repository root:
#   docker build -f contrib/ollama/Dockerfile -t skillopt-ollama:0.2.0 --build-arg UID=$(id -u) .
# Custom benchmark code, data and outputs are mounted at run time, not copied in.
FROM python:3.12-slim
ARG UID=1000
RUN useradd -m -u $UID trial
COPY . /opt/SkillOpt
COPY contrib/ollama/proxy.py contrib/ollama/entry.sh /opt/skillopt-ollama/
RUN pip install --no-cache-dir -e /opt/SkillOpt "json_repair>=0.61.0"  && chmod +x /opt/skillopt-ollama/entry.sh && chown -R trial /opt/SkillOpt
USER trial
WORKDIR /opt/SkillOpt
ENTRYPOINT ["/opt/skillopt-ollama/entry.sh"]
