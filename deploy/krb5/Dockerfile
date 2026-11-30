FROM debian:bookworm-slim@sha256:abd67ffcfa541b485a3dff59865ab629aa048a6c613e639d36e7456b0b229241 AS tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential ca-certificates python3 curl patch pkg-config debhelper \
    bison comerr-dev docbook-to-man libkeyutils-dev libldap2-dev libsasl2-dev \
    libssl-dev ss-dev libverto-dev
COPY deploy/krb5/ /build-input/
COPY tests/kerberos/ /checks/
WORKDIR /work
