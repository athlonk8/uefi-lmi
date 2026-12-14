"""Tell the kernel's ufs driver about the darwin window.

The port's device is a window of the phone's userdata partition: the space
behind the root image that partition already carries. The loader hands the
kernel that window as a partition named "darwin", so the driver looks for it
by name -- but it also checked that it begins and ends where a partition of
its own did, and that is now the window.

The two numbers are the loader's (DARWIN_WINDOW_OFFSET, DARWIN_WINDOW_BLOCKS
in xnuloader/loader.c); the first LBA is worked out at run time from the
partition that holds the window, so it does not depend on this phone's
partition table.

Usage: darwin-window.py TREE
"""
import re
import sys
from pathlib import Path

TREE = Path(sys.argv[1])
PATH = TREE / 'bsd/dev/hakios.ufs.c'

WINDOW = '''/*
 * The port's device is a window of the userdata partition: the space behind
 * the root image that partition already carries. The loader hands the kernel
 * that window as a partition named "darwin"; the same two numbers are in
 * xnuloader/loader.c (DARWIN_WINDOW_OFFSET, DARWIN_WINDOW_BLOCKS).
 */
#define DARWIN_HOST_NAME     "userdata"
#define DARWIN_WINDOW_OFFSET (4ULL * 1024 * 1024)      /* 16 GiB into the partition */
'''

HELPER = '''
/* The window's first LBA on the unit: the partition that holds it, plus the offset. */
static uint64_t
ufs_darwin_first(void)
{
\tuint32_t host = ufs_entry(DARWIN_HOST_NAME);

\tif (host >= ufs_parts) {
\t\treturn 0;
\t}
\treturn ufs_page->part[host].start_lba + DARWIN_WINDOW_OFFSET;
}
'''

ANCHOR_HELPER = '''\treturn BLOCK_MAX_PARTS;
}
'''


def main():
    text = PATH.read_text()
    if 'DARWIN_WINDOW_OFFSET' in text:
        print('the ufs driver already knows the window')
        return

    # the two numbers, wherever they stand in this copy of the driver
    text, n = re.subn(r'#define UFS_DARWIN_FIRST[^\n]*\n', '', text)
    if n != 1:
        raise SystemExit('Unexpected ufs driver: no UFS_DARWIN_FIRST')
    text, n = re.subn(r'#define UFS_DARWIN_BLOCKS[^\n]*\n',
                      '#define UFS_DARWIN_BLOCKS    (8ULL * 1024 * 1024)      /* the window\'s size */\n', text)
    if n != 1:
        raise SystemExit('Unexpected ufs driver: no UFS_DARWIN_BLOCKS')

    # the window's numbers, next to them
    text, n = re.subn(r'(#define UFS_WRITE_FIRST[^\n]*\n)', r'\1' + WINDOW, text)
    if n != 1:
        raise SystemExit('Unexpected ufs driver: no UFS_WRITE_FIRST')

    # the check: the window's first LBA, worked out at run time
    text, n = re.subn(r'ufs_page->part\[i\]\.start_lba != UFS_DARWIN_FIRST',
                      'ufs_page->part[i].start_lba != ufs_darwin_first()', text)
    if n != 1:
        raise SystemExit('Unexpected ufs driver: no check of the first LBA')
    text = text.replace('"it does not begin where it did"', '"it does not begin where the window begins"')
    text = text.replace('"it is not the size it was"', '"it is not the size of the window"')

    # the rest of the uses: the data volume's own window on the disk
    text, n = re.subn(r'\bUFS_DARWIN_FIRST\b', 'ufs_darwin_first()', text)
    if n == 0:
        raise SystemExit('Unexpected ufs driver: no other use of the first LBA')

    # the helper
    if text.count(ANCHOR_HELPER) != 1:
        raise SystemExit('Unexpected ufs driver: no ufs_entry')
    text = text.replace(ANCHOR_HELPER, ANCHOR_HELPER + HELPER)

    PATH.write_text(text)
    print('told the ufs driver about the darwin window')


if __name__ == '__main__':
    main()
