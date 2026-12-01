FROM debian:bookworm-slim@sha256:abd67ffcfa541b485a3dff59865ab629aa048a6c613e639d36e7456b0b229241 AS kerberos-build
COPY deploy/krb5/dependencies.sh /build-input/
RUN sh /build-input/dependencies.sh
COPY deploy/krb5/ /build-input/
COPY LICENSE /build-input/PROJECT-LICENSE
WORKDIR /work
RUN python3 /build-input/build.py

FROM golang:1.27.3-bookworm@sha256:dc0963f32053e4bc451d24d87e3892d42d01021b61f093e98eb95c0352bb84b0 AS gosu-source
ARG GOSU_COMMIT=6456aaa0f3c854d199d0f037f068eb97515b7513
ARG GOSU_SHA256=33d7537d588ea49458b9509bcf4554bdf5ceacc66da71e5caa1058ea3b689c3b
WORKDIR /src/gosu
RUN curl -fsSLo /src/gosu.tar.gz "https://codeload.github.com/tianon/gosu/tar.gz/${GOSU_COMMIT}" \
    && printf '%s  %s\n' "$GOSU_SHA256" /src/gosu.tar.gz | sha256sum -c \
    && tar xzf /src/gosu.tar.gz --strip-components=1
RUN go mod download && go mod verify && go mod vendor \
    && CGO_ENABLED=0 go test -mod=vendor ./... \
    && CGO_ENABLED=0 go build -mod=vendor -trimpath -buildvcs=false -ldflags='-w' -o /out/gosu . \
    && /out/gosu --version && /out/gosu nobody id \
    && go version -m /out/gosu > /out/build-info.txt \
    && printf 'source_commit=%s\nsource_sha256=%s\n' "$GOSU_COMMIT" "$GOSU_SHA256" >> /out/build-info.txt
RUN mkdir -p /out/notices/gosu /out/notices/go /distribution \
    && cp LICENSE /out/notices/gosu/ \
    && cp /usr/local/go/LICENSE /usr/local/go/PATENTS /out/notices/go/ \
    && find vendor -type f \( -iname 'license*' -o -iname 'notice*' -o -iname 'copying*' \) -exec cp --parents '{}' /out/notices/ \; \
    && tar -czf /distribution/gosu-build-source.tar.gz -C / src/gosu src/gosu.tar.gz \
        -C /usr/local/go src LICENSE PATENTS VERSION

FROM scratch AS source-export
COPY --from=gosu-source /distribution/ /

FROM postgres:17-bookworm@sha256:1eff563f6c868b9b433566e9f3cf6e5c79fbd3b95bf70ec7277d376cdbfc50d7 AS runtime
RUN apt-get update && apt-get upgrade -y \
    && if [ -f /etc/ssl/private/ssl-cert-snakeoil.key ]; then rm /etc/ssl/private/ssl-cert-snakeoil.key; fi \
    && if [ -f /etc/ssl/certs/ssl-cert-snakeoil.pem ]; then rm /etc/ssl/certs/ssl-cert-snakeoil.pem; fi
RUN --mount=type=bind,from=kerberos-build,source=/work/delivery,target=/krb5,readonly sh /krb5/install.sh
COPY --from=kerberos-build /work/delivery/source/ /usr/share/coinline-krb5/source/
COPY --from=kerberos-build /work/delivery/build-info/ /usr/share/coinline-krb5/build-info/
COPY --from=kerberos-build /work/delivery/manifest.json /usr/share/doc/coinline-krb5/build-manifest.json
COPY --from=gosu-source /out/gosu /usr/local/bin/gosu
COPY --from=gosu-source /out/notices/ /usr/share/doc/coinline-gosu/
COPY --from=gosu-source /out/build-info.txt /usr/share/doc/coinline-gosu/build-info.txt
