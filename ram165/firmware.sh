# Sourced after building the ARM64 loader in the same ephemeral workspace.
# FIRMWARE_BOOT_NAME: the boot image's name. FIRMWARE_LOADER_KIND: which
# loader is in it (ram or modeb), checked before it is put in.
: "${FIRMWARE_BOOT_NAME:=boot-lmi-165-ram.img}"
: "${FIRMWARE_LOADER_KIND:=ram}"
cd "$RUNNER_TEMP/ios165"
get hakios oosexgang/hakios-uefi 687fa6c6a5a70f43184de92980e0a76eea5f2c4b
get mu Project-Silicium/Mu-Silicium e51cd877e31c8fbb322032dc4cb6715e83d25ad3
cd mu
git submodule update --init --recursive --depth=1 Mu_Basecore Common/Mu Common/Mu_OEM_Sample Silicium-ACPI
git apply --whitespace=nowarn ../hakios/hakios.patch
cp -a ../hakios/files/. .
python3 ../hakios/branding/banner.py Silicon/Silicium/SiliciumPkg/Include/Resources
mkdir -p Platforms/Xiaomi Resources/DTBs Binaries/lmi
cp -a ../port/uefi-src/lmiPkg Platforms/Xiaomi/
cp "$repo/DeviceTree/lmi.dtb" Resources/DTBs/
unzip -q "$repo/Binaries-lmi.zip" -d Binaries/lmi
bm=Silicon/Silicium/SiliciumPkg/Library/BootManagerLib
cp "$repo/ram165/XnuLoader.c" "$bm/"
python3 "$repo/ram165/check-loader.py" ../umi/out/xiaomi-mi-10/loader.efi "$FIRMWARE_LOADER_KIND"
python3 - > "$bm/RamLoader.h" <<'PY'
from pathlib import Path
b=Path('../umi/out/xiaomi-mi-10/loader.efi').read_bytes()
assert b.startswith(b'MZ')
print('STATIC UINT8 RamLoader[] = {')
for i in range(0,len(b),16):
    print(','.join(str(x) for x in b[i:i+16])+',')
print('};')
PY
python3 -m venv ../env
source ../env/bin/activate
pip install -q -r pip-requirements.txt
dep=Mu_Basecore/BaseTools/Bin/mu_nasm_extdep
mkdir -p "$dep/Linux-x86-64"
printf 'version: 20016.1.1\n' > "$dep/extdep_state.yaml"
for cmd in nasm ndisasm; do ln -sf "$(command -v "$cmd")" "$dep/Linux-x86-64/$cmd"; done
builder=Platforms/Xiaomi/lmiPkg/DeviceBuild.py
python "$builder" --setup -t RELEASE 2>&1 | tail -25
python "$builder" --update -t RELEASE 2>&1 | tail -25
python "$builder" TARGET=RELEASE ENABLE_SECUREBOOT=0 FD_BASE=0x9fc00000 FD_SIZE=0x300000 FD_BLOCKS=0x300 DEVICE_MODEL=0 2>&1 | tail -80
fd=$(find Build/lmiPkg -name SILICIUM_UEFI.fd -print -quit)
test "$(stat -c %s "$fd")" = 3145728
clang -target aarch64-linux-gnu -DFD_BASE=0x9fc00000 -DFD_SIZE=0x300000 -DREQUIRES_KERNEL_HEADER=1 -c "$repo/BootShim/BootShim.S" -o shim.o
llvm-objcopy -O binary shim.o shim.bin
cat shim.bin "$fd" | gzip -n -6 > kernel.gz
cat "$repo/DeviceTree/lmi.dtb" >> kernel.gz
touch empty
python Resources/Scripts/mkbootimg.py --kernel kernel.gz --ramdisk empty --base 0 --kernel_offset 0x8000 --tags_offset 0x100 --pagesize 4096 --header_version 1 --ramdisk_offset 0x1000000 -o "$FIRMWARE_BOOT_NAME"
cp ../umi/out/xiaomi-mi-10/loader.efi .
files=("$FIRMWARE_BOOT_NAME" loader.efi)
