#!/bin/bash
set -euo pipefail
repo="$PWD"
mkdir -p "$RUNNER_TEMP/ios165"
cd "$RUNNER_TEMP/ios165"
get() {
    git init -q "$1"
    git -C "$1" fetch -q --depth=1 "https://github.com/$2.git" "$3"
    git -C "$1" checkout -q --detach FETCH_HEAD
    test "$(git -C "$1" rev-parse HEAD)" = "$3"
}
get userland oosexgang/hackios-xnu-userland 906425b75e02b4f99eb5d7bb1ef7c9583472d772
mkdir -p "$repo/sealed"
if [[ "$1" == loader || "$1" == firmware || "$1" == firmware64 ]]; then
    get umi JopangJovan/hackios-xnu-kernel-umi 77fa050f34ec73c9d5dd8ee1025f82c32202a79a
    get port xianshichi/k30pro-hakios-build 4e7e93b267e75a88afb4d63699b6dfc553f9a1d8
    git -C umi apply --whitespace=nowarn ../port/patches/02-loader-lmi-full.patch
    if [[ "$1" == firmware64 ]]; then
        # The port's own loader: it boots iOS from the flash (CP64) and writes
        # into the darwin window, so it is not the RAM one and keeps its write
        # path.
        python3 "$repo/ram165/darwin-window.py" umi/devices/xiaomi-mi-10/loader/loader.c
    else
        python3 "$repo/ram165/ram-only.py" umi/devices/xiaomi-mi-10/loader/loader.c
    fi
python3 "$repo/ram165/read-head.py" umi/devices/xiaomi-mi-10/loader/loader.c
python3 "$repo/ram165/super.py" umi/devices/xiaomi-mi-10/loader/loader.c
    python3 userland/ios165/fetch-from-ipsw.py Firmware/all_flash/DeviceTree.d22ap.im4p dt.im4p
    cd umi
    bash xnuloader/mkidentity.sh ../dt.im4p
    bash devices/xiaomi-mi-10/build-loader.sh
    cd out/xiaomi-mi-10
    file loader.efi | grep -i 'EFI application'
    files=(loader.efi)
    if [[ "$1" == firmware ]]; then source "$repo/ram165/firmware.sh"; fi
    if [[ "$1" == firmware64 ]]; then
        export FIRMWARE_BOOT_NAME=boot-lmi-165-64.img FIRMWARE_LOADER_KIND=modeb
        source "$repo/ram165/firmware.sh"
    fi
elif [[ "$1" == system ]]; then
    get tree oosexgang/hakios-xnu-kernel 8e61187098f2c26c5daee8f9f72b6416aa64b9ab
    get port Fsasdddd/lmi-uefi-touch-gpu cc95b64b59e3e5eed36350bd4afc4841d85e159f
    sed 's/\r$//' port/patches/userland-local-changes.patch | git -C userland apply --whitespace=nowarn -
    (cd userland && tail -n+3 prebuilt/userland/SHA256SUMS | sha256sum -c -)
    cp -a userland/{ios165,userland,tools,prebuilt} tree/
    cd tree
    archiver=$(command -v 7zz || command -v 7z)
    "$archiver" i | sed -n '1,8p'
    "$archiver" i | grep -i APFS
    ln -s "$archiver" ./7z
    PATH="$PWD:$PATH" bash ios165/fetch.sh
    PREBUILT=1 REST=1 bash userland/build.sh
    cd userland
    files=(root.apfs system.apfs)
    for image in "${files[@]}"; do
        test "$(od -j32 -An -N4 -tx1 "$image" | tr -d ' ')" = 4e585342
    done
else exit 1; fi
sha256sum "${files[@]}" > SHA256SUMS
ls -lh "${files[@]}"
openssl rand -hex 48 > ../key
openssl pkeyutl -encrypt -pubin -inkey "$repo/ram165/recipient.pem" -in ../key -out "$repo/sealed/$1.key" -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256
tar -cf - SHA256SUMS "${files[@]}" | zstd -2 -T2 | openssl enc -aes-256-cbc -salt -pbkdf2 -iter 200000 -md sha256 -pass file:../key -out "$repo/sealed/$1.enc"
sha256sum "$repo/sealed/$1.enc"
