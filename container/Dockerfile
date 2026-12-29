# Build with docker build -t capillary-blood:0.0.23 container
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends clang-18 lld-18 llvm-18 ca-certificates git zstd python3 curl gdb libc6-dev libclang-rt-18-dev procps \
 && ln -s /usr/bin/clang-18 /usr/bin/clang && ln -s /usr/bin/ld.lld-18 /usr/bin/ld.lld && ln -s /usr/bin/llvm-symbolizer-18 /usr/bin/llvm-symbolizer && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL --retry 3 https://github.com/anomalyco/blood/releases/download/v0.0.23/blood-0.0.23-linux-x86_64.tar.gz -o /tmp/blood.tar.gz \
 && echo "22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a  /tmp/blood.tar.gz" | sha256sum -c - \
 && mkdir -p /opt/blood && tar -xzf /tmp/blood.tar.gz -C /opt/blood && rm /tmp/blood.tar.gz
ENV PATH=/opt/blood:$PATH BLOOD_TOOLCHAIN_AUTO=0
USER 1000:1000
ENV HOME=/work/.home
WORKDIR /work
