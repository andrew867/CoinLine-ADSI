#!/bin/sh
set -eu
apt-get update
apt-get install -y --no-install-recommends \
    build-essential ca-certificates python3 curl patch pkg-config debhelper \
    bison comerr-dev docbook-to-man libkeyutils-dev libldap2-dev libsasl2-dev \
    libssl-dev ss-dev libverto-dev
