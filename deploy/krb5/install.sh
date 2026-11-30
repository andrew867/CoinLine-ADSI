#!/bin/sh
set -eu
directory=/krb5
IFS= read -r baseline < "$directory/baseline-version"
IFS= read -r target < "$directory/backport-version"
(cd "$directory/packages" && sha256sum -c SHA256SUMS)
for package in libkrb5-3 libk5crypto3 libkrb5support0 libgssapi-krb5-2; do
    observed=$(dpkg-query -W -f='${source:Version}' "$package")
    if [ "$observed" != "$baseline" ]; then
        printf 'Refusing Kerberos replacement: %s source version differs from the recorded baseline.\n' "$package" >&2
        exit 1
    fi
    set -- "$directory/packages/${package}"_*.deb
    test "$#" -eq 1
    if [ "$(dpkg-deb -f "$1" Package)" != "$package" ] || [ "$(dpkg-deb -f "$1" Version)" != "$target" ]; then
        printf 'Refusing Kerberos replacement: built package identity/version differs.\n' >&2
        exit 1
    fi
done
set -- "$directory/packages/"*.deb
test "$#" -eq 4
dpkg -i "$@"
for package in libkrb5-3 libk5crypto3 libkrb5support0 libgssapi-krb5-2; do
    test "$(dpkg-query -W -f='${Version}' "$package")" = "$target"
    test "$(dpkg-query -W -f='${source:Version}' "$package")" = "$target"
done
