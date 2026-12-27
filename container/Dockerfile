# The pinned compiler. Put blood-0.0.23-linux-x86_64.tar.gz from the release of github.com/anomalyco/blood next to this file, check it:
#   22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a
# unpack it as blood-0.0.23, and run: docker build -t capillary-blood:0.0.23 container
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends clang-18 lld-18 llvm-18 ca-certificates git zstd python3 curl gdb libc6-dev libclang-rt-18-dev procps \
 && ln -s /usr/bin/clang-18 /usr/bin/clang && ln -s /usr/bin/ld.lld-18 /usr/bin/ld.lld && ln -s /usr/bin/llvm-symbolizer-18 /usr/bin/llvm-symbolizer && rm -rf /var/lib/apt/lists/*
COPY blood-0.0.23 /opt/blood
ENV PATH=/opt/blood:$PATH BLOOD_TOOLCHAIN_AUTO=0
USER 1000:1000
ENV HOME=/work/.home
WORKDIR /work
