# Build with bpack build -t capillary-blood:0.0.30 container (or docker build -t capillary-blood:0.0.30 container)
FROM ubuntu:24.04
RUN apt-get -o APT::Sandbox::User=root update && apt-get -o APT::Sandbox::User=root install -y --no-install-recommends clang-18 lld-18 llvm-18 ca-certificates git zstd python3 curl gdb libc6-dev libclang-rt-18-dev procps \
 && ln -s /usr/bin/clang-18 /usr/bin/clang && ln -s /usr/bin/ld.lld-18 /usr/bin/ld.lld && ln -s /usr/bin/llvm-symbolizer-18 /usr/bin/llvm-symbolizer && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL --retry 3 https://github.com/anomalyco/blood/releases/download/v0.0.30/blood-0.0.30-linux-x86_64.tar.gz -o /tmp/blood.tar.gz \
 && echo "6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b  /tmp/blood.tar.gz" | sha256sum -c - \
 && mkdir -p /opt/blood && tar -xzf /tmp/blood.tar.gz -C /opt/blood && rm /tmp/blood.tar.gz
ENV PATH=/opt/blood:$PATH BLOOD_TOOLCHAIN_AUTO=0
USER 1000:1000
ENV HOME=/work/.home
WORKDIR /work
