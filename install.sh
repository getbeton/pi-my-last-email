#!/usr/bin/env bash
# pi-my-last-email installer for a Linux server (x86_64 or arm64; Debian/Ubuntu, Fedora/RHEL, Alpine, Arch, openSUSE).
#
#   curl -fsSL https://raw.githubusercontent.com/getbeton/pi-my-last-email/main/install.sh | sudo bash
#   curl -fsSL https://raw.githubusercontent.com/getbeton/pi-my-last-email/main/install.sh | bash      # no root
#
# As root: system packages, Node.js, a login-less user "agent" (no sudo) with systemd linger, swap on small hosts;
#          then the user part as that user.
# As a user: Node.js (into ~/.local when missing), Pi, a Python venv with dkimpy, this tool in
#          ~/.local/share/pi-my-last-email/app, the CLI in ~/.local/bin; then the setup wizard when a terminal is there.
# Options (or env): --user NAME (PMLE_USER, default agent), --ref REF (PMLE_REF, default main),
#          --repo URL (PMLE_REPO), --no-setup (PMLE_NO_SETUP=1), --pi-version V (PMLE_PI_VERSION, default latest).
# Idempotent: run it again to repair or update.
set -euo pipefail
REPO=${PMLE_REPO:-https://github.com/getbeton/pi-my-last-email.git}
REF=${PMLE_REF:-main}
AGENT_USER=${PMLE_USER:-agent}
NO_SETUP=${PMLE_NO_SETUP:-}
PI_VERSION=${PMLE_PI_VERSION:-latest}
NODE_MAJOR=24
STAGE=root
while [ $# -gt 0 ]; do
  case "$1" in
    --user) AGENT_USER=$2; shift ;; --ref) REF=$2; shift ;; --repo) REPO=$2; shift ;;
    --pi-version) PI_VERSION=$2; shift ;; --no-setup) NO_SETUP=1 ;; --stage) STAGE=$2; shift ;;
    *) echo "unknown option $1" >&2; exit 1 ;;
  esac; shift
done
say() { printf '\033[1m==>\033[0m %s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }
[ "$(uname -s)" = Linux ] || die "this installer is for a Linux server. On your own machine use 'pi-my-last-email export' (README)."

node_ok() { command -v node >/dev/null && node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit(a>22||(a===22&&b>=19)?0:1)'; }

install_node_tarball() { # $1 = install root (/usr/local or ~/.local)
  local arch root=$1 ver tmp
  case "$(uname -m)" in x86_64) arch=x64 ;; aarch64|arm64) arch=arm64 ;; *) die "no Node.js build for $(uname -m); install Node 22.19+ by hand" ;; esac
  ldd --version 2>&1 | grep -qi musl && die "musl libc: install nodejs and npm (22.19+) with your package manager, then run again"
  tmp=$(mktemp -d)
  curl -fsSL "https://nodejs.org/dist/latest-v$NODE_MAJOR.x/SHASUMS256.txt" -o "$tmp/SHASUMS256.txt"
  ver=$(grep -o "node-v[0-9.]*-linux-$arch.tar.xz" "$tmp/SHASUMS256.txt" | head -1)
  say "Node.js: $ver -> $root"
  curl -fsSL "https://nodejs.org/dist/latest-v$NODE_MAJOR.x/$ver" -o "$tmp/$ver"
  ( cd "$tmp" && grep " $ver\$" SHASUMS256.txt | sha256sum -c - >/dev/null ) || die "Node.js checksum mismatch"
  mkdir -p "$root/lib/nodejs" "$root/bin"
  rm -rf "$root/lib/nodejs/${ver%.tar.xz}"
  tar -xJf "$tmp/$ver" -C "$root/lib/nodejs"
  for b in node npm npx; do ln -sf "$root/lib/nodejs/${ver%.tar.xz}/bin/$b" "$root/bin/$b"; done
  rm -rf "$tmp"
}

# ---------------- root part ----------------
if [ "$STAGE" = root ] && [ "$(id -u)" = 0 ]; then
  say "System packages"
  PKGS="git curl ca-certificates python3 rsync jq tar xz-utils"
  if command -v apt-get >/dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq && apt-get install -y -qq $PKGS python3-venv >/dev/null
    apt-get install -y -qq gitleaks >/dev/null 2>&1 || true   # optional: secret scan before each git sync commit
  elif command -v dnf >/dev/null; then dnf install -y -q --allowerasing git curl ca-certificates python3 rsync jq tar xz >/dev/null
  elif command -v yum >/dev/null; then yum install -y -q git curl ca-certificates python3 rsync jq tar xz >/dev/null
  elif command -v apk >/dev/null; then apk add -q git curl ca-certificates python3 py3-pip rsync jq tar xz bash sudo; apk add -q nodejs-current npm 2>/dev/null || apk add -q nodejs npm
  elif command -v pacman >/dev/null; then pacman -Sy --noconfirm --needed git curl ca-certificates python rsync jq tar xz nodejs npm >/dev/null
  elif command -v zypper >/dev/null; then zypper -q -n install git curl ca-certificates python3 rsync jq tar xz >/dev/null
  else die "unknown package manager: install git curl python3 rsync jq by hand, then run again"
  fi
  node_ok || install_node_tarball /usr/local
  node_ok || die "Node.js 22.19+ is required"

  if ! id "$AGENT_USER" >/dev/null 2>&1; then
    say "User $AGENT_USER (no sudo, no password: reach it with 'sudo -iu $AGENT_USER')"
    useradd --create-home --shell /bin/bash "$AGENT_USER" 2>/dev/null || adduser -D -s /bin/bash "$AGENT_USER"
  fi
  command -v loginctl >/dev/null && loginctl enable-linger "$AGENT_USER" || say "no loginctl: the service will need 'pi-my-last-email run' (no systemd)"
  # Small hosts: Claude Code and npm builds need memory. 4 GB swap when RAM < 3 GB and no swap.
  if [ "$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)" -lt 3000 ] && [ -z "$(swapon --show 2>/dev/null)" ] && [ ! -e /swapfile ]; then
    say "Swap 4 GB (/swapfile)"
    { fallocate -l 4G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=4096 status=none; } && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile \
      && { grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab; } || say "warning: no swap"
  fi
  H=$(getent passwd "$AGENT_USER" | cut -d: -f6)
  SRC=$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)
  if [ -n "$SRC" ] && [ -f "$SRC/bridge/bridge.py" ]; then   # run from a checkout: install that checkout
    su - "$AGENT_USER" -c "mkdir -p ~/.local/share/pi-my-last-email"
    [ -f "$H/.local/share/pi-my-last-email/app/bridge/bridge.py" ] || { cp -a "$SRC" "$H/.local/share/pi-my-last-email/app"; chown -R "$AGENT_USER:" "$H/.local/share/pi-my-last-email"; }
  fi
  ARGS="--stage user --ref '$REF' --repo '$REPO' --pi-version '$PI_VERSION'"; [ -n "$NO_SETUP" ] && ARGS="$ARGS --no-setup"
  su - "$AGENT_USER" -c "[ -f ~/.local/share/pi-my-last-email/app/bridge/bridge.py ] || git clone -q --branch '$REF' '$REPO' ~/.local/share/pi-my-last-email/app"
  exec su - "$AGENT_USER" -c "bash ~/.local/share/pi-my-last-email/app/install.sh $ARGS"
fi

# ---------------- user part ----------------
[ "$(id -u)" != 0 ] || die "do not run the user part as root"
APP=$HOME/.local/share/pi-my-last-email/app
DATA=$HOME/.local/share/pi-my-last-email
export PATH="$HOME/.local/bin:$PATH"
mkdir -p "$HOME/.local/bin" "$DATA"
for f in .profile .bashrc; do grep -qs 'HOME/.local/bin' "$HOME/$f" || echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/$f"; done

for t in git curl python3; do command -v $t >/dev/null || die "$t is missing: run this installer as root once, or install $t"; done
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "Python 3.10+ is required (found $(python3 -V 2>&1)). Install a newer python3 (for example python3.11 on RHEL 8 / openSUSE 15), then run again"
node_ok || install_node_tarball "$HOME/.local"
node_ok || die "Node.js 22.19+ is required"

SRC=$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)
[ -d "$APP/.git" ] && { git -C "$APP" pull -q --ff-only || say "warning: could not update $APP (local changes?)"; }
if [ ! -f "$APP/bridge/bridge.py" ]; then
  if [ -n "$SRC" ] && [ -f "$SRC/bridge/bridge.py" ] && [ "$SRC" != "$APP" ]; then git clone -q "$SRC" "$APP"
  else git clone -q --branch "$REF" "$REPO" "$APP"; fi
fi

say "Pi ($PI_VERSION)"
if ! command -v pi >/dev/null || [ "$PI_VERSION" != latest ]; then
  NPM_CONFIG_PREFIX=$HOME/.local npm install -g --ignore-scripts --silent "@earendil-works/pi-coding-agent@$PI_VERSION"
fi
say "pi $(pi --version 2>/dev/null)"

say "Python venv (dkimpy, dnspython)"
if ! "$DATA/venv/bin/python" -m pip --version >/dev/null 2>&1; then
  rm -rf "$DATA/venv"
  if ! python3 -m venv "$DATA/venv" >/dev/null 2>&1; then
    # Debian/Ubuntu without python3-venv (no root here): a venv without pip, then pip from bootstrap.pypa.io
    rm -rf "$DATA/venv"; python3 -m venv --without-pip "$DATA/venv" || die "python3 -m venv failed"
    curl -fsSL https://bootstrap.pypa.io/get-pip.py | "$DATA/venv/bin/python" - -q || die "pip bootstrap failed: install python3-venv as root"
  fi
fi
"$DATA/venv/bin/python" -m pip install -q --upgrade -r "$APP/bridge/requirements.txt"

ln -sf "$APP/bin/pi-my-last-email" "$HOME/.local/bin/pi-my-last-email"
say "Installed: $(git -C "$APP" rev-parse --short HEAD 2>/dev/null || echo 'no git') in $APP"

if [ -z "$NO_SETUP" ] && ( : <>/dev/tty ) 2>/dev/null; then
  exec "$APP/bin/pi-my-last-email" setup
fi
say "Next: pi-my-last-email setup   (non-interactive: set PMLE_* values, see AGENTS.md)"
