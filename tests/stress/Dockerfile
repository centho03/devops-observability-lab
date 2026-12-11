# Image for the container memory alert test: plain ubuntu has no stress-ng.
FROM ubuntu:24.04
RUN apt-get update \
    && apt-get install -y --no-install-recommends stress-ng \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /tmp
USER nobody
ENTRYPOINT ["stress-ng"]
