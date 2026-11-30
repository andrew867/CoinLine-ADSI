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
WORKDIR /terminal
COPY terminal-emu/*.cpp terminal-emu/*.hpp ./
RUN c++ -std=c++20 -O2 -Wall -Wextra -Werror main.cpp terminal.cpp -o terminal-emu \
    $(pkg-config --static --cflags --libs libpjproject spandsp)

FROM build AS source-archive
RUN mkdir -p /distribution && tar -czf /distribution/terminal-build-source.tar.gz \
    --exclude='*.o' --exclude='*.a' --exclude='*.so' --exclude='*.so.*' -C / pjproject terminal

FROM scratch AS source-export
COPY --from=source-archive /distribution/ /

FROM debian:bookworm-slim@sha256:abd67ffcfa541b485a3dff59865ab629aa048a6c613e639d36e7456b0b229241
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends libspandsp2=0.0.6+dfsg-2+b1 libssl3 libstdc++6 \
    && useradd --system --uid 10003 terminal \
    && install -d -o terminal -g terminal /var/lib/terminal
COPY --from=build /terminal/terminal-emu /usr/local/bin/terminal-emu
COPY --from=build /pjproject/COPYING /usr/share/doc/coinline-pjproject/COPYING
COPY LICENSE /usr/share/doc/coinline-adsi/LICENSE
USER terminal
ENTRYPOINT ["terminal-emu"]
