#!/usr/bin/env bash
# Download and authenticate one explicit release for maintainer review only.
# No installation, sudo, downloaded program execution or settings export.
set -Eeuo pipefail
umask 077
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck source=modules/common.sh
source "$ROOT/modules/common.sh"
# shellcheck source=modules/strata.sh
source "$ROOT/modules/strata.sh"
usage() {
    printf '%s\n' 'Usage: bash scripts/strata-review.sh vX.Y.Z OUTPUT.zip' \
        'Verify one stable release using the existing key; export small public review evidence.' \
        'Downloads the release into a temporary directory; never installs or executes it.'
}
if [[ $# == 1 && ( $1 == --help || $1 == -h ) ]]; then usage; exit 0; fi
[[ $# == 2 ]] || { usage >&2; exit 2; }
(( EUID != 0 )) || die 'Run as your normal user, not sudo.'
tag=$1 output=$2
[[ $tag =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]] || die 'Specify an explicit stable release tag.'
[[ $output == *.zip && ! -e $output && ! -L $output ]] || die 'Choose a new output ZIP path.'
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
strata_fetch_metadata "$work" "$tag" || die 'Release metadata download failed.'
python3 -I "$ROOT/modules/strata_verify.py" candidate "$work" "$tag" > "$work/candidate-lock.json"
metadata=$(python3 -I "$ROOT/modules/strata_verify.py" asset "$work" --lock "$work/candidate-lock.json")
read -r name size <<< "$metadata"
strata_fetch_archive "$work" "$tag" "$name" "$size" || die 'Release download failed.'
python3 -I "$ROOT/modules/strata_verify.py" extract "$work" --lock "$work/candidate-lock.json"
commit=$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["source_commit"])' "$work/candidate-lock.json")
[[ $commit =~ ^[0-9a-f]{40}$ ]] || die 'Unexpected signed source commit.'
# Public corroboration only. This file is NEVER loaded as a trust anchor.
strata_fetch 8192 120 "https://raw.githubusercontent.com/lgse/strata/$commit/data/update-keys.json" "$work/upstream-update-keys.json" || die 'Could not retrieve the signed source revision key list for review.'
python3 -I - "$work" "$output" "$HOME/.local/bin/strata" <<'PY'
import hashlib
import json
from pathlib import Path
import sys
import zipfile

work, output, local = map(Path, sys.argv[1:])
lock = json.loads((work / "candidate-lock.json").read_text())
def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

release_hash = digest(work / "files/strata")
installed_hash = None
if not local.is_symlink() and local.is_file() and local.stat().st_size <= 128 * 1024 * 1024:
    installed_hash = digest(local)
match = None if installed_hash is None else installed_hash == release_hash
evidence = {"tag": lock["tag"], "archive_verified": True,
            "release_binary_sha256": release_hash, "installed_binary_sha256": installed_hash,
            "installed_binary_matches": match}
with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
    for name in ("manifest.json", "signatures.json", "candidate-lock.json", "upstream-update-keys.json"):
        archive.write(work / name, name)
    archive.writestr("review.json", json.dumps(evidence, indent=2, sort_keys=True) + "\n")
print("Verified signature, exact archive size/hash and SOURCE_COMMIT.")
print("Installed executable matches the reviewed archive:", match)
print("Review ZIP created; contains public metadata and executable hashes only.")
print("No candidate approved, settings changed or program executed.")
PY
