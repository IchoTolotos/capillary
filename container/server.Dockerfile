# The finished server, without a compiler. Built by build-image.sh (using bpack by default).
FROM ubuntu@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09
COPY capillary-server serve.sh /app/
COPY licenses/ /usr/share/doc/capillary/
USER 10001:10001
ENV SERVER=/app/capillary-server STATE_DIR=/state MALLOC_MMAP_THRESHOLD_=131072 MALLOC_TRIM_THRESHOLD_=131072
ENTRYPOINT ["/app/serve.sh"]
