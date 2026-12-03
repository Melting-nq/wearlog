#!/bin/sh
cd "$(dirname "$0")" || exit 1
for candidate in python3.12 python3.11 python3.10 python3.9 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
        exec "$candidate" launch.py "$@"
    fi
done
echo "请先安装 Python 3.12，然后重新启动。"
exit 1
