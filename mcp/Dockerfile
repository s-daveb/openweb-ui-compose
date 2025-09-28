FROM python:3.11-slim
WORKDIR /app

# Copy in your MCP module code from build context
COPY ./mcp-data /app/mcp-data
RUN pip install ./qdfs 

# Optionally install mcpo
RUN pip install mcpo

# Default entrypoint / CMD: use the same command you specify in “command:” above,
# or you can embed it as default here.
ENTRYPOINT ["/bin/sh"]
