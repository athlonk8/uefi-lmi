"""Bring the umi GPU port into the RAM kernel.

The RAM kernel has no Adreno driver, so the desktop is rendered by the CPU
alone: the frames are scaled in software, the CPUs are busy the whole time,
and the loader's own command interface stops answering after a while.

The umi tree carries the pair that belongs together -- the kernel-side
Adreno driver (bsd/dev/hakios.adreno.c) and the IOKit service that drives it
(iokit/Kernel/hakios.gpu.cpp) -- plus the surface header that service needs.
The files are pinned by the commit the workflow fetches; the hashes below
catch a different file at the same path.

Usage: gpu.py TREE UMI
"""
from pathlib import Path
import hashlib
import sys

TREE, UMI = map(Path, sys.argv[1:])
OVERLAY = UMI / 'devices/xiaomi-mi-10/overlays/xnu/files'

FILES = {
    'bsd/dev/hakios.adreno.c': '4db7953d3f3942289f897bae529757a902f2fc448b5b0e9ae2719f802cd06799',
    'iokit/Kernel/hakios.gpu.cpp': '0f426c080cbd80ab80ed3b538a40c702541485d6673bbdf50f10dd920fedf688',
    'iokit/Kernel/MiniIOSurface.h': '0e0f0cf2f7ab8a0c6059c3cbe49312089747fcbc0bc32797da8926831f078d2b',
}


def install(rel, sha):
    data = (OVERLAY / rel).read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise SystemExit(f'{rel} is not the pinned file')
    dst = TREE / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    print(f'installed {rel} ({len(data)} bytes)')


def main():
    for rel, sha in FILES.items():
        install(rel, sha)

    # The service is part of the iokitcpp build and is only compiled when the
    # Adreno driver is in the configuration's list.
    conf = TREE / 'iokit/conf/files'
    text = conf.read_text()
    line = 'iokit/Kernel/hakios.gpu.cpp\t\toptional hakios_adreno iokitcpp'
    if 'hakios.gpu.cpp' in text:
        print('hakios.gpu.cpp is already listed')
        return
    marker = 'iokit/Kernel/MiniIOMobileFramebuffer.cpp'
    lines = text.splitlines()
    at = [i for i, l in enumerate(lines) if l.startswith(marker)]
    if len(at) != 1:
        raise SystemExit('Unexpected iokit file list')
    lines.insert(at[0] + 1, line)
    conf.write_text('\n'.join(lines) + '\n')
    print('wired iokit/Kernel/hakios.gpu.cpp into iokit/conf/files')


if __name__ == '__main__':
    main()
