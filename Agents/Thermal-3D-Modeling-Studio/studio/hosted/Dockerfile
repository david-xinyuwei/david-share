# The studio's code on top of the data image. One image, two roles (hosted/start.py reads STUDIO_ROLE):
#   Foundry hosted agent (STUDIO_ROLE unset)        agent_main.py   listens on 8088
#   web front on Azure Container Apps (front)       front_main.py   listens on 8080
ARG DATA
FROM ${DATA}
WORKDIR /app
# The build context holds only what belongs in /app: *.py, cad_examples/, cad_examples_en/, assets/, hosted/ (and this
# file). One COPY, one layer: a clean-clone build already has cad_examples/ in the data image, so separate COPYs of those
# folders change nothing, and two such empty layers in a row break the export ("failed to get layer ... does not exist").
COPY . /app/
# STEP jobs are written at run time, by whichever user the platform runs the container as.
ENV PYTHONPATH=/app:/app/hosted
# The import check fails the build if a module of either role does not load in this image.
RUN mkdir -p /app/cad_out && chmod a+rwx /app /app/cad_out /app/cache \
 && STUDIO_AGENT_DIRECT=http://127.0.0.1:8088/invocations python -c "import studio_boot, gateway, agent_main; print('IMPORT_OK studio', len(studio_boot.app.routes), 'routes')"
EXPOSE 8088 8080
CMD ["python", "/app/hosted/start.py"]
