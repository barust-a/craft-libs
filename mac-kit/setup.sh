#!/bin/bash
# setup.sh <craft-libs clone> <work folder>: our changes on the craft-libs commit each app uses, app clones, test files
set -u; SRC="$1"; WORK="$2"; KIT="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$WORK/in" "$WORK/apps" "$WORK/bin" "$WORK/out"
cd "$SRC"; FORK=https://github.com/barust-a/craft-libs.git; UP=https://github.com/storytold/craft-libs.git
BR="feat/ogg-opus-encode fix/time-drop-frame-carry audio-ac3-probe-errors omf-sample-rate-from-audio omf-gain-fades-timecode prproj-transition-match-name fix/latex-footnotes latex-math-font-switches file-formats-designcraft-json range-rows-round-received-values fix/simple-css-at-rules feat/web-host-chrome"
git fetch -q $UP main:refs/mk/main -f; for b in $BR; do git fetch -q -f $FORK "$b:refs/mk/$b" || echo "NO BRANCH $b"; done
T="$WORK/cl"; [ -d "$T" ] || git worktree add -q --detach "$T" refs/mk/main
pick() { # <app> <rev> <branches...>
  local app=$1 rev=$2 b c; shift 2; git cat-file -e $rev 2>/dev/null || git fetch -q $UP $rev; cd "$T"; git checkout -q --detach $rev
  for b in "$@"; do for c in $(git rev-list --reverse --no-merges --first-parent $(git merge-base refs/mk/main refs/mk/$b)..refs/mk/$b); do
    git cherry-pick -X theirs $c >/dev/null 2>&1 || { git checkout -q --theirs CHANGELOG.md 2>/dev/null; git add CHANGELOG.md; [ -z "$(git diff --name-only --diff-filter=U)" ] && { git -c core.editor=true cherry-pick --continue >/dev/null 2>&1 || git cherry-pick --skip; } || { echo "CONFLICT $app $b $c"; git cherry-pick --abort; }; }
  done; done; git update-ref refs/mk/e2e-$app HEAD; }
snap() { # <app>: the files as one commit without history, in its own repository
  [ -d "$WORK/snap.git" ] || git init -q --bare "$WORK/snap.git"; cd "$SRC"
  local c=$(git commit-tree "refs/mk/e2e-$1^{tree}" -m "$1"); git update-ref refs/mk/s-$1 $c; git push -qf "$WORK/snap.git" refs/mk/s-$1:refs/heads/$1 2>/dev/null; echo $c; }
app() { # <app> <rev> [crate]: clone it and point the pinned revision (or that one crate) at ours
  local d="$WORK/apps/$1" c=$(snap $1); [ -d "$d" ] || git clone -q --depth 1 https://github.com/storytold/$1 "$d"; cd "$d"; git checkout -q .
  local url="file://$(echo "$WORK/snap.git" | sed 's/ /%20/g')"
  grep -rl --include=Cargo.toml "$2" . | while read -r f; do URL="$url" perl -pi -e "if (/$2/ && /^${3:-.*}/) { s#https://github.com/storytold/craft-libs(\\.git)?#\$ENV{URL}#; s/$2/$c/ }" "$f"; done
  echo "$1 $(git log -1 --format=%h) craft-libs $c, $(grep -c snap.git Cargo.toml) lines changed"; }
pin() { grep "^$2 *= *{" "$WORK/apps/$1/Cargo.toml" | grep -o 'rev = "[0-9a-f]*"' | cut -d'"' -f2; }
clone() { [ -d "$WORK/apps/$1" ] || git clone -q --depth 1 https://github.com/storytold/$1 "$WORK/apps/$1"; git -C "$WORK/apps/$1" checkout -q .; }
for a in photocraft wordcraft filmcraft effectcraft soundcraft designcraft; do clone $a; done
r=$(grep '^craft-plist' "$WORK/apps/photocraft/Cargo.toml" | grep -o 'rev = "[0-9a-f]*"' | cut -d'"' -f2); pick photocraft $r range-rows-round-received-values; app photocraft $r
r=$(pin wordcraft craft-latex); pick wordcraft $r fix/latex-footnotes latex-math-font-switches; app wordcraft $r
r=$(pin filmcraft craft-prproj); pick filmcraft $r fix/time-drop-frame-carry audio-ac3-probe-errors prproj-transition-match-name; app filmcraft $r
r=$(pin effectcraft craft-svg); pick effectcraft $r fix/simple-css-at-rules; app effectcraft $r craft-svg
r=$(pin designcraft craft-file-formats); pick designcraft $r file-formats-designcraft-json; app designcraft $r
# the two OMF changes touch the same lines: keep both
r=$(pin soundcraft craft-aaf); pick soundcraft $r feat/ogg-opus-encode fix/time-drop-frame-carry audio-ac3-probe-errors
cd "$T"; git checkout -q --detach refs/mk/omf-sample-rate-from-audio; git merge -q --no-edit refs/mk/omf-gain-fades-timecode >/dev/null 2>&1
python3 - <<'P'
import re
p='crates/aaf/src/omf/read.rs'; s=open(p).read(); j=iter(["        }\n","    }\n\n","}\n\n"])
open(p,'w').write(re.sub(r'<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n',lambda m:m[1]+next(j)+m[2],s,flags=re.S))
P
git add -A; git commit -qm "Merge both OMF changes"; m=$(git rev-parse HEAD); git checkout -q --detach refs/mk/e2e-soundcraft; git checkout -q $m -- crates/aaf; git commit -qm "OMF: both changes"; git update-ref refs/mk/e2e-soundcraft HEAD; app soundcraft $r
sed -i.bak '/^craft-audio = /s/"lossless-encode"/"lossless-encode", "opus-encode"/' "$WORK/apps/soundcraft/Cargo.toml"; rm -f "$WORK/apps/soundcraft/Cargo.toml.bak"
cd "$T"; git checkout -q --detach refs/mk/e2e-soundcraft
# test files
cd "$WORK/in"; cp "$KIT/drop.tex" "$KIT/import.svg" .
ffmpeg -v error -y -f lavfi -i "sine=440:r=48000:d=3" -ac 2 -c:a ac3 -b:a 192k good.ac3
git clone -q --depth 1 https://github.com/cheetah-spottycat/prproj-corpus corpus 2>/dev/null
python3 "$KIT/inputs.py"; for f in "$KIT"/*.xz; do python3 -c "import lzma,sys;sys.stdout.buffer.write(lzma.open(sys.argv[1]).read())" "$f" > "$(basename "$f" .xz)"; done; ls -la
