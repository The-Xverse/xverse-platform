#!/usr/bin/env bash
# Provision the published reference toolchain on Linux x86-64.
set -euo pipefail

if [[ $# != 1 || "$(uname -s):$(uname -m)" != Linux:x86_64 ]]; then
    printf 'Usage on Linux x86-64: %s NEW_TOOLCHAIN_DIRECTORY\n' "$0" >&2
    exit 64
fi

tools=$(realpath -m -- "$1")
if [[ ! "$tools" =~ ^/[a-zA-Z0-9._/+\-]+$ ]]; then
    printf 'The reference tools require a plain ASCII path.\n' >&2
    exit 64
fi
mkdir -m 0700 -- "$tools"
mkdir -- "$tools/downloads" "$tools/renode" "$tools/arm" "$tools/cmake" "$tools/verilator-src"

fetch() {
    local url=$1 digest=$2 archive=$3
    curl --fail --silent --show-error --location --retry 3 --connect-timeout 20 --max-time 1500 \
        --proto '=https' --proto-redir '=https' "$url" --output "$tools/downloads/$archive"
    (cd "$tools/downloads" && printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --strict)
}

renode_archive=renode-1.17.0.linux-portable.tar.gz
arm_archive=arm-gnu-toolchain-14.2.rel1-x86_64-arm-none-eabi.tar.xz
cmake_archive=cmake-3.31.6-linux-x86_64.tar.gz
verilator_archive=verilator-5.032.tar.gz
fetch "https://github.com/renode/renode/releases/download/v1.17.0/$renode_archive" \
    4ba7c68b59e2447f188ef4b4b112fcccd2802582c460beedceb63b84e5605a5f "$renode_archive"
fetch "https://developer.arm.com/-/media/Files/downloads/gnu/14.2.rel1/binrel/$arm_archive" \
    62a63b981fe391a9cbad7ef51b17e49aeaa3e7b0d029b36ca1e9c3b2a9b78823 "$arm_archive"
fetch "https://github.com/Kitware/CMake/releases/download/v3.31.6/$cmake_archive" \
    5a1133ff103c71eb5120e2cc3de922733e7d8a26a98ae716397e8676adb367bf "$cmake_archive"
fetch https://github.com/verilator/verilator/archive/refs/tags/v5.032.tar.gz \
    5a262564b10be8bdb31ff4fb67d77bcf5f52fc1b4e6c88d5ca3264fb481f1e41 "$verilator_archive"

extract() {
    tar --extract --file "$tools/downloads/$1" --directory "$tools/$2" --strip-components=1 --no-same-owner
}
extract "$renode_archive" renode
extract "$arm_archive" arm
extract "$cmake_archive" cmake
extract "$verilator_archive" verilator-src

git init --quiet "$tools/rvi"
git -C "$tools/rvi" fetch --quiet --depth=1 --no-tags https://github.com/antmicro/renode-verilator-integration.git \
    c9692ca32c8c160e0c268bd0f5207359cee1626d
git -C "$tools/rvi" checkout --quiet --detach FETCH_HEAD
test "$(git -C "$tools/rvi" rev-parse HEAD)" = c9692ca32c8c160e0c268bd0f5207359cee1626d

(
    cd "$tools/verilator-src"
    autoconf
    ./configure --prefix="$tools/verilator"
    make -j 4
    make install
) > "$tools/verilator-build.log" 2>&1 || { tail -n 60 "$tools/verilator-build.log" >&2; exit 1; }

cat > "$tools/test-environment" <<ENV
RENODE_ROOT=$tools/renode
RVI_ROOT=$tools/rvi
VERILATOR_SRC=$tools/verilator-src
ENV
printf '%s\n' "$tools/arm/bin" "$tools/cmake/bin" "$tools/verilator/bin" > "$tools/tool-paths"
