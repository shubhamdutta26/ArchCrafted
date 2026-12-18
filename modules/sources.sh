#!/usr/bin/env bash
# Reviewed source checkout for the pinned LazyVim starter.
read_reviewed_commit() {
    local file=$1 value
    value=$(grep -vE '^(#|[[:space:]]*$)' "$file") || return 1
    [[ $value =~ ^[0-9a-f]{40}$ ]] || return 1
    printf '%s\n' "$value"
}
checkout_reviewed() {
    local url=$1 branch=$2 commit=$3 target=$4
    git clone --no-checkout --single-branch --branch "$branch" -- "$url" "$target" || return 1
    git -C "$target" cat-file -e "$commit^{commit}" || return 1
    git -C "$target" merge-base --is-ancestor "$commit" "origin/$branch" || return 1
    git -C "$target" -c core.hooksPath=/dev/null checkout --detach "$commit" || return 1
    [[ $(git -C "$target" rev-parse HEAD) == "$commit" ]]
}
