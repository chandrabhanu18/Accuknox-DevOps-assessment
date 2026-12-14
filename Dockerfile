FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PATH="/usr/games:${PATH}"

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        bash \
        fortune-mod \
        fortunes-min \
        cowsay \
        netcat-openbsd && \
    rm -rf /var/lib/apt/lists/* && \
    useradd --uid 10001 --create-home --shell /bin/bash wisecow

WORKDIR /app

COPY wisecow.sh /app/wisecow.sh
RUN sed -i 's/\r$//' /app/wisecow.sh && \
    chmod +x /app/wisecow.sh && \
    chown -R 10001:10001 /app

USER 10001

EXPOSE 4499

CMD ["./wisecow.sh"]
