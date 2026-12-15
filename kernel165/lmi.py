"""Bring the lmi-specific drivers of the k30pro-ios-por port into the kernel.

These are whole files: the port's versions of the battery, the buttons, the
speaker amplifier, the storage, the radio and the backlight, each adapted to
this handset (PM8150B fuel gauge, the volume-up key on pm8150 gpio6, the
SD0/gpio139 audio data line, the lmi UFS host controller, QCA6390). The tree
ships the generic versions, so each file replaces its counterpart.

The files are pinned by the commit the workflow fetches; the hashes below
catch a different file at the same path.

Usage: lmi.py TREE PORT
"""
from pathlib import Path
import hashlib
import sys

TREE, PORT = map(Path, sys.argv[1:3])
SRC = PORT / 'patches/kernel'

FILES = {
    'bsd/dev/hakios.battery.c': '959955b78cc017663a9ee53c8f6ce624316eaf5936535de91d197964c69e590c',
    'bsd/dev/hakios.buttons.c': 'bdb938b46c289a5e5924ddcbf86fbd1bed7ca07fc935838ce483c8bc1dab9190',
    'bsd/dev/hakios.tfa.c': 'e327883fb1a904c6349e1bda52f1508afd6bb593932cc352e067862d0cc8e34e',
    'bsd/dev/hakios.ufs.c': '9c10c375c05bac7c7eafcd9dcb78b6ad5ba7ec864dcbf24a7a68fd5465277467',
    'bsd/dev/hakios.ufshc.c': 'e77524f0f51f2373dcea3b245c9bd811cd281e700a49fb21461953f3c05e3ae6',
    'bsd/dev/hakios.ufshc.h': '967e9ae2a37225f6b95adf94aaf4a1dd9cb7f6e08d9bb7c517d76f41dad94ca6',
    'bsd/dev/hakios.umi_wifi.c': '2c33a699333b9a7507d602ded1427c85dfa263ae8c78564312e17cc23f432226',
    'bsd/dev/hakios.umi_bluetooth.c': 'f15f617ac560f9b561f0265a9963ceb6fc60abd12fe24531a19e75f46c5f0330',
    'bsd/dev/lmi_firmware.c': 'a53508afcdb6ae83e5ddad0b6e5af46f12dc9a54e28696037064f931d103045e',
    'bsd/dev/hakios_hfs_iokit.c': '49d96b2838e08fb3e396fea0de76ca29872caddfa9f75965a3e1df4015ff3cb8',
    'bsd/sys/hakios_hfs_compat.h': 'b69ca9aa623b3390aac84a721bd07cb642d390013ab7b22654c982b8185f1f3c',
    # the port names them differently; the tree wants them here
    'iokit/Kernel/hakios.backlight.cpp': '32f78ee720a2199e75c4912fe9a5fe2b5addcc9892db33bee44b166582df9d7e',
}

# The camera's probe, preview and frame code, and the platform rails.
EXTRA_DIRS = {
    'camera-imx686': 'bsd/dev',
    'lmi-platform': 'bsd/dev',
}


def install(rel, sha):
    # The port keeps each of these files directly under patches/kernel; the
    # path here is where it belongs in the tree.
    src = SRC / Path(rel).name
    data = src.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise SystemExit(f'{rel} is not the pinned file')
    dst = TREE / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    print(f'installed {rel} ({len(data)} bytes)')


def main():
    if sys.argv[3:] == ['--battery-only']:
        rel = 'bsd/dev/hakios.battery.c'
        install(rel, FILES[rel])
        return
    if sys.argv[3:]:
        raise SystemExit('unexpected driver selection')
    for rel, sha in FILES.items():
        install(rel, sha)
    for name, target in EXTRA_DIRS.items():
        for src in sorted((SRC / name).iterdir()):
            if not src.is_file():
                continue
            rel = f'{target}/{src.name}'
            data = src.read_bytes()
            dst = TREE / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            print(f'installed {rel} ({len(data)} bytes)')


if __name__ == '__main__':
    main()
