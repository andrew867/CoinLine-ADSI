#!/bin/sh
set -eu
printf '%s\n' 'Automated promotion is disabled pending verified alpha schema-compatible backup, rollback and canary acceptance.' >&2
exit 1
