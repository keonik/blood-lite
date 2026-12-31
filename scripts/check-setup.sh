#!/bin/sh
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd)
commit=$(git -C "$repo" rev-parse "${1:-HEAD}^{commit}")
work=$(mktemp -d /tmp/blood-lite-setup.XXXXXX)
trap 'chmod -R u+w "$work"; rm -rf "$work"' EXIT
mkdir -p "$work/home/Library" "$work/tmp" "$work/shim" "$work/start"

git -C "$repo" show "$commit:README.md" | awk '
  /^## / { inside = ($0 == "## Set up") }
  inside && !open && /^```sh$/ { open = 1; next }
  open && /^```$/ { found = 1; exit }
  open { print }
  END { if (!found) exit 1 }
' > "$work/setup.zsh" || { echo "no sh block under '## Set up' in README.md" >&2; exit 1; }

documented=$(sed -n 's/.*--version \([0-9][0-9.]*\)$/\1/p' "$work/setup.zsh")
pinned=$(git -C "$repo" show "$commit:package.blood" | sed -n 's/^ *toolchain: "\(.*\)"$/\1/p')
[ -n "$pinned" ] && [ "$documented" = "$pinned" ] || { echo "README installs Blood '$documented', package.blood pins '$pinned'" >&2; exit 1; }

git init -q --bare "$work/origin.git"
git -C "$repo" push -q "$work/origin.git" "$commit:refs/heads/main"
git -C "$work/origin.git" symbolic-ref HEAD refs/heads/main
printf '[url "file://%s"]\n\tinsteadOf = https://github.com/keonik/blood-lite.git\n' "$work/origin.git" > "$work/home/.gitconfig"

printf '#!/bin/sh\necho "the clang first on PATH is broken on purpose" >&2\nexit 1\n' > "$work/shim/clang"
chmod +x "$work/shim/clang"

cd "$work/start"
env -i HOME="$work/home" TMPDIR="$work/tmp" PATH="$work/shim:/usr/bin:/bin:/usr/sbin:/sbin" /bin/zsh -f -e -x "$work/setup.zsh"
test -x blood-lite/blood-lite
[ "$(git -C blood-lite rev-parse HEAD)" = "$commit" ]
[ -z "$(git -C blood-lite status --porcelain)" ] || { echo "the setup changed tracked files" >&2; exit 1; }
echo "ok: the documented setup works from clean at $commit"
