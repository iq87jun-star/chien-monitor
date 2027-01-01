#!/bin/bash
# 渡した命令を、外につながらない場所(ループバックだけ、プロキシの変数なし)で動かす。root が要る(unshare -n)。使い方: ns.sh <命令> <引数 …>
H=$(cd "$(dirname "$0")" && pwd)
exec env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u all_proxy unshare -n bash -c 'python3 -B "$0/loup.py" && "$@"' "$H" "$@"
