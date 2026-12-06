FROM debian:bookworm-slim

RUN apt-get update && \
    apt-get install -y ca-certificates curl tar && \
    rm -rf /var/lib/apt/lists/*

RUN curl -L \
    https://github.com/ElementsProject/elements/releases/download/elements-23.3.4/elements-23.3.4-x86_64-linux-gnu.tar.gz \
    -o /tmp/elements.tar.gz && \
    tar -xzf /tmp/elements.tar.gz -C /tmp && \
    cp /tmp/elements-23.3.4/bin/elementsd /usr/local/bin/ && \
    cp /tmp/elements-23.3.4/bin/elements-cli /usr/local/bin/ && \
    rm -rf /tmp/elements*

ENTRYPOINT ["elementsd"]
