#!/bin/bash
# Starts Pong on this board.
#   sudo ./start.sh host      Board 1 (left paddle)
#   sudo ./start.sh client    Board 2 (right paddle)
#   sudo ./start.sh solo      one board against the computer
# Extra options are passed on, for example: --display oled --input joystick
cd "$(dirname "$(readlink -f "$0")")" || exit 1
mode=$1; shift
case "$mode" in
  host)   ip=192.168.10.1; other=192.168.10.2; args="--mode host" ;;
  client) ip=192.168.10.2; other=192.168.10.1; args="--mode client" ;;
  solo)   args="--mode host --solo" ;;
  *) sed -n '2,6p' "$0"; exit 1 ;;
esac
[ "$(id -u)" = 0 ] || { echo "Run it with sudo."; exit 1; }

systemctl disable --now pong.service 2>/dev/null   # the old broken auto-start
systemctl stop pong2.service 2>/dev/null
pkill -f '[r]un_pong.py' && sleep 1

if [ "$mode" != solo ]; then
  ip link set end0 up
  if ip -4 addr show dev end0 | grep -q "$other/"; then
    echo "This board is using $other, which belongs to the other board."
    echo "Remove it:  sudo ip addr del $other/24 dev end0"
    echo "then run this again. (Or you are on the wrong board.)"
    exit 1
  fi
  ip -4 addr show dev end0 | grep -q "$ip/" || ip addr add "$ip/24" dev end0
  if ping -c 1 -W 2 "$other" >/dev/null; then echo "Other board found at $other"
  else echo "Can't reach $other yet. Check the cable, and start the other board."; fi
  sleep 1
fi
exec python3 run_pong.py $args "$@"
