"""Integrate the Apple OSS HFS+ so that /private/var can live on the disk.

The port (k30pro-ios-por) mounts the iOS system from the APFS volume on the
darwin partition and puts /private/var on an HFS+ volume over the same disk.
This script installs the Apple OSS HFS+ sources (hfs-627.100.6), the port's
IOKit glue, and the build wiring for them.

Usage: hfs.py TREE PORT OSS
"""
from pathlib import Path
import hashlib
import sys

TREE, PORT, OSS = map(Path, sys.argv[1:])
REF = PORT / 'patches/kernel'

CORE = """BTree.c BTreeAllocate.c BTreeMiscOps.c BTreeNodeOps.c BTreeNodeReserve.c
BTreeScanner.c BTreeTreeOps.c BTreeWrapper.c CatalogUtilities.c FileExtentMapping.c
FileIDsServices.c MacOSStubs.c UnicodeWrappers.c VolumeAllocation.c hfs_attrlist.c
hfs_btreeio.c hfs_catalog.c hfs_chash.c hfs_cnode.c hfs_cprotect.c hfs_endian.c
hfs_extents.c hfs_fsinfo.c hfs_hotfiles.c hfs_journal.c hfs_link.c hfs_lookup.c
hfs_notification.c hfs_quota.c hfs_readwrite.c hfs_resize.c hfs_search.c
hfs_vfsops.c hfs_vfsutils.c hfs_vnops.c hfs_xattr.c rangelist.c""".split()

ENCODINGS = ['hfs_encodinghint.c', 'hfs_encodings.c']

# The port's own glue and the header the sources are compiled against.
GLUE = {
    'bsd/dev/hakios_hfs_iokit.c': '49d96b2838e08fb3e396fea0de76ca29872caddfa9f75965a3e1df4015ff3cb8',
    'bsd/sys/hakios_hfs_compat.h': 'b69ca9aa623b3390aac84a721bd07cb642d390013ab7b22654c982b8185f1f3c',
}

MAKEFILE = """# Built-in Apple OSS HFS+
HAKIOS_HFS_ROOT = $(SRCROOT)/bsd/hakios_hfs
HAKIOS_HFS_OBJS = BTree.o BTreeAllocate.o BTreeMiscOps.o BTreeNodeOps.o BTreeNodeReserve.o BTreeScanner.o BTreeTreeOps.o BTreeWrapper.o CatalogUtilities.o FileExtentMapping.o FileIDsServices.o MacOSStubs.o UnicodeWrappers.o VolumeAllocation.o hfs_attrlist.o hfs_btreeio.o hfs_catalog.o hfs_chash.o hfs_cnode.o hfs_cprotect.o hfs_endian.o hfs_extents.o hfs_fsinfo.o hfs_hotfiles.o hfs_journal.o hfs_link.o hfs_lookup.o hfs_notification.o hfs_quota.o hfs_readwrite.o hfs_resize.o hfs_search.o hfs_vfsops.o hfs_vfsutils.o hfs_vnops.o hfs_xattr.o rangelist.o hfs_encodinghint.o hfs_encodings.o hakios_hfs_iokit.o
$(foreach o,$(HAKIOS_HFS_OBJS),$(eval $(o)_CFLAGS_ADD += -include $(HAKIOS_HFS_ROOT)/hakios_hfs_compat.h -I$(HAKIOS_HFS_ROOT) -I$(HAKIOS_HFS_ROOT)/core -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=0 -Wno-unused-parameter -Wno-sign-conversion -Wno-conversion))
hfs_encodings.o_CFLAGS_ADD += -Dhfs_allocated=hfs_encodings_allocated
hfs_encodinghint.o_CFLAGS_ADD += -Dhfs_allocated=hfs_encodings_allocated
"""


def install(rel, data, sha=None):
    if sha and hashlib.sha256(data).hexdigest() != sha:
        raise SystemExit(f'{rel} is not the pinned file')
    dst = TREE / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    print(f'installed {rel} ({len(data)} bytes)')


def main():
    for name in CORE:
        src = OSS / 'core' / name
        if not src.is_file():
            raise SystemExit(f'the HFS+ source {src} is missing')
        install(f'bsd/hakios_hfs/core/{name}', src.read_bytes())
    for name in ENCODINGS:
        src = OSS / 'hfs_encodings' / name
        if not src.is_file():
            raise SystemExit(f'the HFS+ source {src} is missing')
        install(f'bsd/hakios_hfs/hfs_encodings/{name}', src.read_bytes())
    for rel, sha in GLUE.items():
        install(rel, (REF / Path(rel).name).read_bytes(), sha)

    # The build wiring.
    files = TREE / 'bsd/conf/files'
    text = files.read_text()
    entries = [f'bsd/hakios_hfs/core/{n}                  optional hakios_hfs' for n in CORE]
    entries += [f'bsd/hakios_hfs/hfs_encodings/{n} optional hakios_hfs' for n in ENCODINGS]
    entries.append('bsd/hakios_hfs/hakios_hfs_iokit.c            optional hakios_hfs')
    files.write_text(text.rstrip('\n') + '\n' + '\n'.join(entries) + '\n')
    print('wired the HFS+ sources into bsd/conf/files')

    mk = TREE / 'bsd/conf/Makefile.template'
    text = mk.read_text()
    anchor = 'do_build_all:: do_all\n'
    if text.count(anchor) != 1:
        raise SystemExit('Unexpected Makefile.template')
    mk.write_text(text.replace(anchor, anchor + '\n' + MAKEFILE))
    print('wired the HFS+ objects into bsd/conf/Makefile.template')

    master = TREE / 'config/MASTER.hakios'
    text = master.read_text()
    lines = text.splitlines(True)
    at = [i for i, l in enumerate(lines) if 'FILESYS_BASE' in l and ']' in l]
    if len(at) != 1:
        raise SystemExit('Unexpected FILESYS_BASE')
    line = lines[at[0]]
    if 'hakios_hfs' not in line:
        lines[at[0]] = line.replace(']', ' hakios_hfs ]', 1)
    master.write_text(''.join(lines))
    print('added hakios_hfs to FILESYS_BASE')

    board = TREE / 'config/MASTER.arm64.bcm2837'
    text = board.read_text()
    option = 'options\t\tHAKIOS_HFS\t# Built-in Apple OSS HFS+\t# <hakios_hfs>\n'
    if 'HAKIOS_HFS' not in text:
        board.write_text(text + option)
    print('added the HAKIOS_HFS option to config/MASTER.arm64.bcm2837')


if __name__ == '__main__':
    main()
