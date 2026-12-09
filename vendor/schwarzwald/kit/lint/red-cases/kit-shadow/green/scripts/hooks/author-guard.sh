#!/usr/bin/env bash
exec "$(cd "$(dirname "$0")/../.." && pwd)/vendor/schwarzwald/kit/hooks/author-guard.sh" "$@"
