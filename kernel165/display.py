"""Bring the umi display port into the RAM kernel.

The umi tree (JopangJovan/hackios-xnu-kernel-umi) carries a display port that
this tree lacks. bsd/dev/hakios.display.c reads where the panel's scan is, and
MiniIOMobileFramebuffer.cpp copies a composed frame into the panel's memory
only where the scan lets the copy land whole in one refresh -- so no refresh
shows part of one frame and part of the next -- and it does that at the panel's
own rate (120 Hz) instead of on a clock of its own that drifts against it.
The umi tree's framebuffer driver is this tree's file plus exactly that work,
and the board helper names the SoC blocks the port talks to.

The files are pinned by the commit the workflow fetches; the hashes below catch
a different file at the same path.

Usage: display.py TREE UMI
"""
from pathlib import Path
import hashlib
import sys

TREE, UMI = map(Path, sys.argv[1:])
OVERLAY = UMI / 'devices/xiaomi-mi-10/overlays/xnu/files'

FILES = {
    'bsd/dev/hakios.board.c': '064e13aacacab813742c3aadabdf138266267a8df0cb44ddcdcce1663507be11',
    'bsd/dev/hakios.display.c': 'f07ab23b6f5b0e6a5ef364a7552d0fbf5506674c9a7e4373b723009414fbc1a8',
    'bsd/sys/hakios.board.h': '588daa49d8b731b3e3ea0a2089177247722b46df86212cce782090a941f29eed',
    'bsd/sys/hakios.display.h': '39e7dced9f01bff15158a6e84361312fb97d64398e7baa8d9049fcbece1e8029',
    'iokit/Kernel/MiniIOMobileFramebuffer.cpp': 'a641847c8510f9bc637e517df77e05e2a61be89efee1744bcec0a9c69fc5b536',
}

# The two sources are always built: the panel port does nothing without
# fb_scan=1, which the RAM boot passes.
SOURCES = ('bsd/dev/hakios.board.c', 'bsd/dev/hakios.display.c')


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

    conf = TREE / 'bsd/conf/files'
    text = conf.read_text()
    marker = '# end of the HakiOS drivers'
    if text.count(marker) != 1:
        raise SystemExit('Unexpected driver list')
    added = '\n'.join(f'{rel:<40}standard' for rel in SOURCES)
    conf.write_text(text.replace(marker, marker + '\n' + added))
    print('wired ' + ', '.join(SOURCES) + ' into bsd/conf/files')


if __name__ == '__main__':
    main()
