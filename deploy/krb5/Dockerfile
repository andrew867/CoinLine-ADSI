FROM debian:bookworm-slim@sha256:abd67ffcfa541b485a3dff59865ab629aa048a6c613e639d36e7456b0b229241 AS tools
COPY deploy/krb5/dependencies.sh /build-input/
RUN sh /build-input/dependencies.sh
COPY deploy/krb5/ /build-input/
COPY LICENSE /build-input/PROJECT-LICENSE
COPY tests/kerberos/ /checks/
WORKDIR /work

FROM tools AS packages
RUN python3 /build-input/build.py

FROM packages AS source-archive
COPY deploy/native_materials.py /native_materials.py
RUN mkdir -p /distribution \
    && python3 /native_materials.py source --root krb5=/work/delivery/source \
        --root build-input=/build-input --root build-info=/work/delivery/build-info \
        --root build-manifest.json=/work/delivery/manifest.json \
        --output /distribution/kerberos-build-source.tar.gz

FROM scratch AS source-export
COPY --from=source-archive /distribution/ /
