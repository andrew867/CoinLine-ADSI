FROM debian:bookworm-slim@sha256:abd67ffcfa541b485a3dff59865ab629aa048a6c613e639d36e7456b0b229241 AS build
ARG PJPROJECT_VERSION=2.16
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential ca-certificates curl libspandsp-dev=0.0.6+dfsg-2+b1 libssl-dev nlohmann-json3-dev pkg-config
WORKDIR /pjproject
ARG PJPROJECT_SHA256=3af2e481d51aaa095897820fa2ee26c30e530590c6ca56d23e4133bbdad369eb
RUN curl -fsSLo source.tar.gz "https://codeload.github.com/pjsip/pjproject/tar.gz/refs/tags/${PJPROJECT_VERSION}" \
    && printf '%s  %s\n' "$PJPROJECT_SHA256" source.tar.gz | sha256sum -c \
    && tar -xzf source.tar.gz --strip-components=1 \
    && ./configure --disable-video --disable-sound --disable-ffmpeg --disable-v4l2 \
    && make dep && make -j4 && make install
WORKDIR /probe
COPY tests/paid_voice/probe.cpp ./
RUN c++ -std=c++20 -O2 -Wall -Wextra -Werror probe.cpp -o voice-probe \
    $(pkg-config --static --cflags --libs libpjproject)

FROM build AS native-materials
RUN apt-get update && apt-get install -y --no-install-recommends python3
COPY deploy/native_materials.py /native_materials.py
RUN python3 /native_materials.py notices --root pjproject=/pjproject --output /native-notices

FROM debian:bookworm-slim@sha256:abd67ffcfa541b485a3dff59865ab629aa048a6c613e639d36e7456b0b229241
RUN apt-get update && apt-get install -y --no-install-recommends libssl3 libstdc++6 \
    && useradd --system --uid 10003 probe
COPY --from=build /probe/voice-probe /usr/local/bin/voice-probe
COPY --from=build /pjproject/COPYING /usr/share/doc/coinline-pjproject/COPYING
COPY --from=native-materials /native-notices/ /usr/share/doc/coinline-pjproject/native/
COPY LICENSE /usr/share/doc/coinline-adsi/LICENSE
USER probe
ENTRYPOINT ["voice-probe"]
