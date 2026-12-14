"""Integrate the Apple OSS HFS+ so that /private/var can live on the disk.

The port (k30pro-ios-por) mounts the iOS system from the APFS volume on the
darwin partition and puts /private/var on an HFS+ volume over the same disk.
This script installs the Apple OSS HFS+ sources (hfs-627.100.6), the port's
IOKit glue, and the build wiring for them.

The wiring follows the port's own: the HFS+ sources are built as "optional
hakios_hfs", so the attribute has to be on for the configuration. XNU's config
system reads the "Standard Apple OS Configurations" block of the MASTER files
even though it is written as comments, so the attribute goes into FILESYS_BASE
of the board's file, and the option itself into config/MASTER.

Usage: hfs.py TREE PORT OSS
"""
from pathlib import Path
import hashlib
import re
import sys

TREE, PORT, OSS = map(Path, sys.argv[1:])
HERE = Path(__file__).parent
REF = PORT / 'patches/kernel'

CORE = """BTree.c BTreeAllocate.c BTreeMiscOps.c BTreeNodeOps.c BTreeNodeReserve.c
    BTreeScanner.c BTreeTreeOps.c BTreeWrapper.c CatalogUtilities.c FileExtentMapping.c
    FileIDsServices.c MacOSStubs.c UnicodeWrappers.c VolumeAllocation.c hfs_attrlist.c
    hfs_btreeio.c hfs_catalog.c hfs_chash.c hfs_cnode.c hfs_cprotect.c hfs_endian.c
    hfs_extents.c hfs_fsinfo.c hfs_hotfiles.c hfs_journal.c hfs_link.c hfs_lookup.c
    hfs_notification.c hfs_quota.c hfs_readwrite.c hfs_resize.c hfs_search.c
    hfs_vfsops.c hfs_vfsutils.c hfs_vnops.c hfs_xattr.c rangelist.c""".split()

ENCODINGS = ['hfs_encodinghint.c', 'hfs_encodings.c']

# The port's own glue and the header the sources are compiled against. Both
# live under bsd/hakios_hfs: the sources include "core/hfs.h", and the build
# compiles them with -I bsd/hakios_hfs and -include bsd/hakios_hfs/hakios_hfs_compat.h.
GLUE = {
    'bsd/hakios_hfs/hakios_hfs_iokit.c': '49d96b2838e08fb3e396fea0de76ca29872caddfa9f75965a3e1df4015ff3cb8',
    'bsd/hakios_hfs/hakios_hfs_compat.h': 'b69ca9aa623b3390aac84a721bd07cb642d390013ab7b22654c982b8185f1f3c',
}

# The SDK's TargetConditionals.h: the pinned compatibility header includes it
# and the kernel tree has no SDK. This one is built next to it and found
# through the -I of the HFS+ sources.
TARGET_CONDITIONALS = Path(__file__).with_name('TargetConditionals.h')

MAKEFILE = """# Built-in Apple OSS HFS+
HAKIOS_HFS_ROOT = $(SRCROOT)/bsd/hakios_hfs
HAKIOS_HFS_OBJS = BTree.o BTreeAllocate.o BTreeMiscOps.o BTreeNodeOps.o BTreeNodeReserve.o BTreeScanner.o BTreeTreeOps.o BTreeWrapper.o CatalogUtilities.o FileExtentMapping.o FileIDsServices.o MacOSStubs.o UnicodeWrappers.o VolumeAllocation.o hfs_attrlist.o hfs_btreeio.o hfs_catalog.o hfs_chash.o hfs_cnode.o hfs_cprotect.o hfs_endian.o hfs_extents.o hfs_fsinfo.o hfs_hotfiles.o hfs_journal.o hfs_link.o hfs_lookup.o hfs_notification.o hfs_quota.o hfs_readwrite.o hfs_resize.o hfs_search.o hfs_vfsops.o hfs_vfsutils.o hfs_vnops.o hfs_xattr.o rangelist.o hfs_encodinghint.o hfs_encodings.o hakios_hfs_iokit.o hakios_hfs_extra.o
$(foreach o,$(HAKIOS_HFS_OBJS),$(eval $(o)_CFLAGS_ADD += -include $(HAKIOS_HFS_ROOT)/hakios_hfs_compat.h -include $(HAKIOS_HFS_ROOT)/hakios_hfs_extra.h -I$(HAKIOS_HFS_ROOT) -I$(HAKIOS_HFS_ROOT)/core -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=0 -Wno-unused-parameter -Wno-sign-conversion -Wno-conversion))
hfs_encodings.o_CFLAGS_ADD += -Dhfs_allocated=hfs_encodings_allocated
hfs_encodinghint.o_CFLAGS_ADD += -Dhfs_allocated=hfs_encodings_allocated
"""

# The filesystem is registered with the vfs after the others: the port does it
# in bsd_init, right after vfsinit().
BSD_INIT = """	vfsinit();

#if HAKIOS_HFS
	/* The built-in Apple OSS HFS+: the volume that carries /private/var. */
	extern void hakios_hfs_register(void);
	hakios_hfs_register();
#endif
"""

BSD_INIT_ANCHOR = "\tvfsinit();\n"


def install(rel, data, sha=None):
    if sha and hashlib.sha256(data).hexdigest() != sha:
        raise SystemExit(f'{rel} is not the pinned file')
    dst = TREE / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    print(f'installed {rel} ({len(data)} bytes)')


def add_after(path, anchor, addition, what):
    """`addition` after the one line of `path` that holds `anchor`."""
    lines = path.read_text().splitlines(True)
    at = [i for i, l in enumerate(lines) if anchor in l]
    if len(at) != 1:
        raise SystemExit(f'Unexpected {what} in {path}')
    lines.insert(at[0] + 1, addition)
    path.write_text(''.join(lines))
    print(f'added {what} to {path}')


def main():
    # The sources and the headers they include: the OSS tree keeps the headers
    # beside the sources, so the whole of core/ and hfs_encodings/ goes in.
    # The IOKit glue of the OSS tree is for a kext and is not used: the port's
    # own is.
    for sub, skip in (('core', ('hfs_iokit.cpp',)), ('hfs_encodings', ())):
        for src in sorted((OSS / sub).iterdir()):
            if not src.is_file() or src.name in skip or src.suffix not in ('.c', '.h'):
                continue
            install(f'bsd/hakios_hfs/{sub}/{src.name}', src.read_bytes())
    for name in CORE:
        if not (TREE / f'bsd/hakios_hfs/core/{name}').is_file():
            raise SystemExit(f'the HFS+ source {name} is missing')
    for name in ENCODINGS:
        if not (TREE / f'bsd/hakios_hfs/hfs_encodings/{name}').is_file():
            raise SystemExit(f'the HFS+ source {name} is missing')
    for rel, sha in GLUE.items():
        install(rel, (REF / Path(rel).name).read_bytes(), sha)
    install('bsd/hakios_hfs/TargetConditionals.h', TARGET_CONDITIONALS.read_bytes())
    install('bsd/hakios_hfs/AppleKeyStore/AppleKeyStoreFSServices.h', (HERE / 'AppleKeyStoreFSServices.h').read_bytes())
    install('bsd/hakios_hfs/hakios_hfs_extra.h', (HERE / 'hakios_hfs_extra.h').read_bytes())
    install('bsd/hakios_hfs/hakios_hfs_extra.c', (HERE / 'hakios_hfs_extra.c').read_bytes())

    # The build wiring.
    files = TREE / 'bsd/conf/files'
    text = files.read_text()
    entries = [f'bsd/hakios_hfs/core/{n}                  optional hakios_hfs' for n in CORE]
    entries += [f'bsd/hakios_hfs/hfs_encodings/{n} optional hakios_hfs' for n in ENCODINGS]
    entries.append('bsd/hakios_hfs/hakios_hfs_iokit.c            optional hakios_hfs')
    entries.append('bsd/hakios_hfs/hakios_hfs_extra.c             optional hakios_hfs')
    files.write_text(text.rstrip('\n') + '\n' + '\n'.join(entries) + '\n')
    print('wired the HFS+ sources into bsd/conf/files')

    mk = TREE / 'bsd/conf/Makefile.template'
    text = mk.read_text()
    anchor = 'do_build_all:: do_all\n'
    if text.count(anchor) != 1:
        raise SystemExit('Unexpected Makefile.template')
    mk.write_text(text.replace(anchor, anchor + '\n' + MAKEFILE))
    print('wired the HFS+ objects into bsd/conf/Makefile.template')

    # The option, in the machine-independent file with the other filesystems.
    master = TREE / 'config/MASTER'
    text = master.read_text()
    if 'HAKIOS_HFS' not in text:
        add_after(master, 'options\t\tMOCKFS', 'options\t\tHAKIOS_HFS\t# Built-in Apple OSS HFS+\t# <hakios_hfs>\n',
                  'the HAKIOS_HFS option')
    else:
        print('config/MASTER already has the HAKIOS_HFS option')

    # The attribute, in the board's file: the configuration takes it from
    # FILESYS_BASE, so the option above is selected and the "optional
    # hakios_hfs" files are built.
    board = TREE / 'config/MASTER.arm64.bcm2837'
    lines = board.read_text().splitlines(True)
    # The definition of FILESYS_BASE, not the lines that use it.
    at = [i for i, l in enumerate(lines) if re.search(r'^\s*#\s*FILESYS_BASE\s*=\s*\[', l)]
    if len(at) != 1:
        raise SystemExit('Unexpected FILESYS_BASE')
    line = lines[at[0]]
    if 'hakios_hfs' not in line:
        lines[at[0]] = line.replace(']', ' hakios_hfs ]', 1)
        board.write_text(''.join(lines))
    print('added hakios_hfs to FILESYS_BASE')

    # The registration with the vfs.
    bsd_init = TREE / 'bsd/kern/bsd_init.c'
    text = bsd_init.read_text()
    if 'hakios_hfs_register' not in text:
        if text.count(BSD_INIT_ANCHOR) != 1:
            raise SystemExit('Unexpected bsd_init')
        bsd_init.write_text(text.replace(BSD_INIT_ANCHOR, BSD_INIT))
    print('wired the HFS+ registration into bsd/kern/bsd_init.c')


if __name__ == '__main__':
    main()
