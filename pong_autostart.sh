#!/bin/bash
# Makes Pong start by itself when the board gets power. Run on each board:
#   bash pong_autostart.sh
# It works out Board 1 (host) or Board 2 (client) from the board's 192.168.10.x address.
# To force it: bash pong_autostart.sh host     To undo it: bash pong_autostart.sh off
[ "$(id -u)" != 0 ] || { echo "Run this without sudo."; exit 1; }
dir="$HOME/pong2"; unit=/etc/systemd/system/pong2.service
if [ "$1" = off ]; then
  sudo systemctl disable --now pong2.service; sync; echo "Auto-start is off."; exit 0
fi
[ -f "$dir/oz64_hw.py" ] || { echo "~/pong2 is missing. Install the game first."; exit 1; }
grep -q 'range(6)' "$dir/oz64_hw.py" || { echo "The OLED fix is missing on this board. Paste the fix first, then run this again."; exit 1; }

role=
case "$1" in host|client) role=$1; shift ;; esac
if [ -z "$role" ]; then
  here=$(ip -4 addr show dev end0)
  case "$here" in
    *192.168.10.1/*192.168.10.2/*|*192.168.10.2/*192.168.10.1/*) ;;
    *192.168.10.1/*) role=host ;;
    *192.168.10.2/*) role=client ;;
  esac
fi
[ -n "$role" ] || { echo "Can't tell which board this is. Add host (Board 1) or client (Board 2)."; exit 1; }

cat > "$dir/autostart.sh" <<'__END__'
#!/bin/bash
# Started at power-on by pong2.service. Usage: autostart.sh host|client [extra options]
cd "$(dirname "$(readlink -f "$0")")" || exit 1
role=$1; shift
if [ "$role" = host ]; then ip=192.168.10.1; other=192.168.10.2
else ip=192.168.10.2; other=192.168.10.1; fi
# With no router, the network setup can wipe our address, so keep putting it back
( while :; do
    ip link set end0 up 2>/dev/null
    ip addr del "$other/24" dev end0 2>/dev/null
    ip -4 addr show dev end0 2>/dev/null | grep -q "$ip/" || ip addr add "$ip/24" dev end0 2>/dev/null
    sleep 2
  done ) &
exec python3 run_pong.py --mode "$role" --display oled --input joystick "$@"
__END__
chmod +x "$dir/autostart.sh"

# Starting the game by hand must stop the automatic copy first
grep -q pong2.service "$dir/start.sh" || \
  sed -i 's/^systemctl disable --now pong.service.*/&\nsystemctl stop pong2.service 2>\/dev\/null/' "$dir/start.sh"

sudo tee "$unit" >/dev/null <<__END__
[Unit]
Description=Two-board Pong ($role)
StartLimitIntervalSec=0

[Service]
ExecStart=/bin/bash $dir/autostart.sh $role $*
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
__END__
sudo systemctl disable --now pong.service 2>/dev/null
sudo pkill -f '[r]un_pong.py'
sudo systemctl daemon-reload
sudo systemctl enable pong2.service && sudo systemctl restart pong2.service
sync
sleep 6
if systemctl is-active --quiet pong2.service && [ "$(systemctl show -p NRestarts --value pong2.service)" = 0 ]; then
  echo "DONE: this board is the $role and now starts Pong by itself."
else
  echo "PROBLEM: the game is not staying up. Send Claude this:"
  sudo journalctl -u pong2.service -n 15 --no-pager -o cat
fi
