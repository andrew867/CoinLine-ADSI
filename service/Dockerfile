FROM debian:bookworm-slim@sha256:abd67ffcfa541b485a3dff59865ab629aa048a6c613e639d36e7456b0b229241 AS kerberos-build
COPY deploy/krb5/dependencies.sh /build-input/
RUN sh /build-input/dependencies.sh
COPY deploy/krb5/ /build-input/
COPY LICENSE /build-input/PROJECT-LICENSE
WORKDIR /work
RUN python3 /build-input/build.py

FROM node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb AS web
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
COPY deploy/collect-web-notices.mjs ./
RUN npm run build && node collect-web-notices.mjs

FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends espeak-ng libpq5 \
    && useradd --system --uid 10002 --home-dir /opt/coinline coinline \
    && install -d -o coinline -g coinline /var/lib/coinline/providers
RUN --mount=type=bind,from=kerberos-build,source=/work/delivery,target=/krb5,readonly sh /krb5/install.sh
COPY --from=kerberos-build /work/delivery/source/ /usr/share/coinline-krb5/source/
COPY --from=kerberos-build /work/delivery/build-info/ /usr/share/coinline-krb5/build-info/
COPY --from=kerberos-build /work/delivery/manifest.json /usr/share/doc/coinline-krb5/build-manifest.json
WORKDIR /opt/coinline
COPY service/requirements.txt service/requirements.lock ./
RUN pip install --no-cache-dir --upgrade pip==26.3 setuptools==84.2.1 \
    && sed '/^psycopg-binary==/d' requirements.lock > runtime.requirements.lock \
    && pip install --no-cache-dir -r runtime.requirements.lock && pip check \
    && python -c "from psycopg import pq; assert pq.__impl__ == 'python'; assert pq.version() >= 150000"
COPY service/coinline_adsi ./coinline_adsi
COPY fixtures ./fixtures
COPY docs/spec/graph.schema.json ./graph.schema.json
COPY --from=web /web/dist ./web
COPY --from=web /web/third-party-notices.txt /usr/share/doc/coinline-adsi/web-notices.txt
COPY LICENSE /usr/share/doc/coinline-adsi/LICENSE
USER coinline
CMD ["uvicorn", "coinline_adsi.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
