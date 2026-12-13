#!/usr/bin/env bash
# Double-click trên Mac để chạy. Tự chọn chế độ theo .env (xem run.sh).
cd "$(dirname "$0")"
exec ./run.sh "$@"
