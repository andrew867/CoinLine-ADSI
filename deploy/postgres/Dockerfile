FROM postgres:17-bookworm@sha256:1eff563f6c868b9b433566e9f3cf6e5c79fbd3b95bf70ec7277d376cdbfc50d7
RUN apt-get update && apt-get upgrade -y \
    && if [ -f /etc/ssl/private/ssl-cert-snakeoil.key ]; then rm /etc/ssl/private/ssl-cert-snakeoil.key; fi \
    && if [ -f /etc/ssl/certs/ssl-cert-snakeoil.pem ]; then rm /etc/ssl/certs/ssl-cert-snakeoil.pem; fi
