FROM python:3.11-slim

EXPOSE 800

VOLUME /app/mcp-data
VOLUME /app/user-data

RUN pip install mcpo

RUN apt-get update && \
    apt-get install -y procps net-tools

WORKDIR /app

ENTRYPOINT ["/bin/sh", "-c"]
