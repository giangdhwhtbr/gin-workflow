#!/usr/bin/env bash
# Bootstrap a fresh WSL Ubuntu (24.04 or later) for gin team work.
# Usage: gin-team.sh [--repository <path>] [--host github|gitlab|gitea|codecommit] [--yes] [--dry-run]
# Run piped: curl -fsSL <raw url>/scripts/bootstrap/gin-team.sh | bash -s -- --yes
set -euo pipefail

MIN_BD="1.3.4"
MARKETPLACE="gin-workflow-marketplace"
MARKETPLACE_SOURCE="giangdhwhtbr/gin-workflow"
BIN="$HOME/.local/bin"

repository=""
host=""
yes=0
dry=0

die() { echo "$*" >&2; exit 1; }
usage_error() { echo "$*" >&2; exit 2; }

while [ $# -gt 0 ]; do
  case "$1" in
    --repository) [ $# -ge 2 ] || usage_error "--repository needs a path"; repository="$2"; shift 2 ;;
    --host)
      [ $# -ge 2 ] || usage_error "--host needs a value"
      case "$2" in github|gitlab|gitea|codecommit) host="$2" ;; *) usage_error "--host must be github, gitlab, gitea, or codecommit: $2" ;; esac
      shift 2 ;;
    --yes) yes=1; shift ;;
    --dry-run) dry=1; shift ;;
    *) usage_error "unknown option: $1" ;;
  esac
done

# at_least <found> <minimum>: true when found >= minimum (dotted numbers).
at_least() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n 1)" = "$2" ]; }

# --- host and repository -------------------------------------------------
explicit_repo=0
[ -z "$repository" ] || explicit_repo=1
[ -n "$repository" ] || repository="$PWD"
[ -d "$repository" ] || die "repository $repository is not a folder"
repository="$(cd "$repository" && pwd)"
config="$repository/.agent-workflow/config.yaml"
in_repo=0
if [ "$explicit_repo" = 1 ] && [ ! -f "$config" ]; then
  die "$repository has no $config; pass the path of a team repository"
fi
if [ -f "$config" ]; then
  in_repo=1
  # Read line by line with awk: Python may be missing before the install.
  config_host="$(awk '/^team:/{t=1;next} /^[^ \t#]/{t=0} t && /^[ \t]+host:/{sub(/^[ \t]+host:[ \t]*/,""); sub(/#.*/,""); gsub(/["\047 \t\r]/,""); print; exit}' "$config")"
  case "$config_host" in
    "") ;;
    github|gitlab|gitea|codecommit) host="$config_host" ;;
    *) die "team.host in $config is not github, gitlab, gitea, or codecommit: $config_host" ;;
  esac
fi

# --- what is present -----------------------------------------------------
present=()
apt_pkgs=()
installs=()   # lines printed as "install: ..."
bd_needed=0
aws_needed=0
claude_needed=0
plugin_market=0
plugin_install=0

have() { command -v "$1" >/dev/null 2>&1; }
report() { # report <tool> <missing-flag-name>
  if have "$1"; then present+=("$1"); return 0; fi
  return 1
}

if have python3; then
  py="$(python3 -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>/dev/null || true)"
  if [ -n "$py" ] && at_least "$py" 3.11; then
    present+=("python3")
  else
    die "python3 ${py:-unknown} is older than 3.11: use Ubuntu 24.04 or later in WSL"
  fi
else
  apt_pkgs+=(python3); installs+=("python3 (apt package python3)")
fi
if report git; then :; else apt_pkgs+=(git); installs+=("git (apt package git)"); fi
if report curl; then :; else apt_pkgs+=(curl ca-certificates); installs+=("curl (apt package curl)" "ca-certificates (apt package ca-certificates)"); fi

case "$host" in
  github) if report gh; then :; else apt_pkgs+=(gh); installs+=("gh (apt package gh)"); fi ;;
  gitlab) if report glab; then :; else apt_pkgs+=(glab); installs+=("glab (apt package glab)"); fi ;;
  gitea) report gt || true ;;
  codecommit)
    if report unzip; then :; else apt_pkgs+=(unzip); installs+=("unzip (apt package unzip)"); fi
    if report aws; then :; else aws_needed=1; fi ;;
esac

if have bd; then
  bd_found="$(bd --version 2>/dev/null | sed -n 's/.*\([0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*\).*/\1/p' | head -n 1)"
  if [ -n "$bd_found" ] && at_least "$bd_found" "$MIN_BD"; then present+=("bd"); else bd_needed=1; fi
else
  bd_needed=1
fi
if report claude; then :; else claude_needed=1; fi

if [ "$in_repo" = 1 ]; then
  if have claude && (cd "$repository" && claude plugin marketplace list 2>/dev/null </dev/null) | grep -q "$MARKETPLACE"; then
    present+=("plugin marketplace $MARKETPLACE")
  else
    plugin_market=1
  fi
  if have claude && (cd "$repository" && claude plugin list 2>/dev/null </dev/null) | grep -q "gin@$MARKETPLACE"; then
    present+=("plugin gin@$MARKETPLACE")
  else
    plugin_install=1
  fi
fi

# --- architecture (only when a download needs it) -----------------------
bd_arch=""; aws_arch=""
if [ "$bd_needed" = 1 ] || [ "$aws_needed" = 1 ]; then
  machine="$(uname -m)"
  case "$machine" in
    x86_64) bd_arch="amd64"; aws_arch="x86_64" ;;
    aarch64|arm64) bd_arch="arm64"; aws_arch="aarch64" ;;
    *) die "unsupported architecture $machine; download by hand: https://github.com/gastownhall/beads/releases/tag/v$MIN_BD" ;;
  esac
fi
bd_archive="beads_${MIN_BD}_linux_${bd_arch}.tar.gz"
bd_base="https://github.com/gastownhall/beads/releases/download/v$MIN_BD"
aws_zip="awscli-exe-linux-${aws_arch}.zip"

[ "$bd_needed" = 0 ] || installs+=("bd $MIN_BD ($bd_archive, checked against checksums.txt)")
[ "$aws_needed" = 0 ] || installs+=("aws ($aws_zip)")
[ "$claude_needed" = 0 ] || installs+=("claude (curl -fsSL https://claude.ai/install.sh | bash)")
[ "$plugin_market" = 0 ] || installs+=("plugin marketplace $MARKETPLACE (claude plugin marketplace add $MARKETPLACE_SOURCE)")
[ "$plugin_install" = 0 ] || installs+=("plugin gin@$MARKETPLACE (claude plugin install gin@$MARKETPLACE --scope project)")

if [ "${#apt_pkgs[@]}" -gt 0 ] && ! have apt-get; then
  die "this script needs apt-get (WSL Ubuntu); install by hand: ${apt_pkgs[*]}"
fi

# --- report --------------------------------------------------------------
for t in "${present[@]+"${present[@]}"}"; do echo "present: $t"; done
for i in "${installs[@]+"${installs[@]}"}"; do echo "install: $i"; done
if [ -z "$host" ]; then
  if [ "$in_repo" = 1 ]; then
    echo "no host CLI: team.host is not set in $config and --host was not given"
  else
    echo "no host CLI: not in a team repository and --host was not given"
  fi
fi

# the PATH rule: a new terminal only when ~/.local/bin was not on PATH and something goes into it
path_changed=0
case ":$PATH:" in *":$BIN:"*) ;; *)
  if [ "$bd_needed" = 1 ] || [ "$aws_needed" = 1 ] || [ "$claude_needed" = 1 ]; then path_changed=1; fi ;;
esac

# --- install -------------------------------------------------------------
if [ "$dry" = 0 ] && [ "${#installs[@]}" -gt 0 ]; then
  if [ "$yes" = 0 ]; then
    if { : </dev/tty; } 2>/dev/null; then
      printf 'Install the above? [y/N] ' >/dev/tty
      read -r answer </dev/tty || answer=""
      case "$answer" in y|Y|yes|YES) ;; *) die "stopped: nothing was installed" ;; esac
    else
      die "rerun with --yes to install: ${installs[*]}"
    fi
  fi

  mkdir -p "$BIN"
  export PATH="$BIN:$PATH"

  if [ "${#apt_pkgs[@]}" -gt 0 ]; then
    manual="sudo apt-get install -y ${apt_pkgs[*]}"
    if [ "$(id -u)" = 0 ]; then sudo_cmd=(); elif have sudo; then sudo_cmd=(sudo); else die "sudo is missing; run: $manual"; fi
    "${sudo_cmd[@]+"${sudo_cmd[@]}"}" apt-get update </dev/null || die "apt-get update failed; run: $manual"
    "${sudo_cmd[@]+"${sudo_cmd[@]}"}" apt-get install -y "${apt_pkgs[@]}" </dev/null || die "apt-get install failed; run: $manual"
  fi

  work="$(mktemp -d)"
  trap 'rm -rf "$work"' EXIT
  if [ "$bd_needed" = 1 ]; then
    ( cd "$work" && curl -fsSL -O "$bd_base/$bd_archive" -O "$bd_base/checksums.txt" \
        && grep " $bd_archive\$" checksums.txt | sha256sum -c - \
        && tar -xzf "$bd_archive" -C "$BIN" bd ) || die "bd install failed; download by hand: $bd_base/$bd_archive"
  fi
  if [ "$aws_needed" = 1 ]; then
    ( cd "$work" && curl -fsSL -o "$aws_zip" "https://awscli.amazonaws.com/$aws_zip" && unzip -q "$aws_zip" \
        && ./aws/install -i "$HOME/.local/aws-cli" -b "$BIN" --update </dev/null ) || die "aws install failed; see https://awscli.amazonaws.com/$aws_zip"
  fi
  if [ "$claude_needed" = 1 ]; then
    curl -fsSL https://claude.ai/install.sh | bash || die "Claude Code install failed; run: curl -fsSL https://claude.ai/install.sh | bash"
  fi
  if [ "$plugin_market" = 1 ]; then (cd "$repository" && claude plugin marketplace add "$MARKETPLACE_SOURCE" </dev/null) || die "plugin step failed: claude plugin marketplace add $MARKETPLACE_SOURCE"; fi
  if [ "$plugin_install" = 1 ]; then (cd "$repository" && claude plugin install "gin@$MARKETPLACE" --scope project </dev/null) || die "plugin step failed: claude plugin install gin@$MARKETPLACE --scope project"; fi
fi

# --- person steps --------------------------------------------------------
echo ""
echo "Steps left for you:"
n=0
step() { n=$((n + 1)); echo "  $n. $*"; }
[ "$path_changed" = 0 ] || step "open a new terminal, so the new PATH applies"
case "$host" in
  github) step "log in to github: gh auth login" ;;
  gitlab) step "log in to gitlab: glab auth login" ;;
  gitea)
    have gt || step "install gt, Gitea's CLI (Gitea 28 or later)"
    step "log in to gitea: gt auth login --host <instance URL>" ;;
  codecommit) step "log in to codecommit: aws configure" ;;
esac

[ "$in_repo" = 1 ] || step "clone your team repository, then run this script again inside it"
step "in Claude Code, run /gin:team-setup"
exit 0
