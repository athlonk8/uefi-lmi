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
import sys
from pathlib import Path

TREE = Path(sys.argv[1])
PATH = TREE / 'bsd/dev/hakios.ufs.c'

OLD_CONSTANTS = '''#define UFS_WRITE_FIRST    2042368ULL                  /* darwin's blocks of 4096 */
#define UFS_DARWIN_FIRST   25374720ULL                 /* its first LBA on the unit, as the GPT has it */
#define UFS_DARWIN_BLOCKS  5242875ULL
'''

NEW_CONSTANTS = '''#define UFS_WRITE_FIRST    2042368ULL                  /* darwin's blocks of 4096 */
/*
 * The port's device is a window of the userdata partition: the space behind
 * the root image that partition already carries. The loader hands the kernel
 * that window as a partition named "darwin"; the same two numbers are in
 * xnuloader/loader.c (DARWIN_WINDOW_OFFSET, DARWIN_WINDOW_BLOCKS).
 */
#define DARWIN_HOST_NAME     "userdata"
#define DARWIN_WINDOW_OFFSET (4ULL * 1024 * 1024)      /* 16 GiB into the partition */
#define UFS_DARWIN_BLOCKS    (8ULL * 1024 * 1024)      /* the window's size */
'''

OLD_HELPER = '''static uint32_t
ufs_entry(const char *name)
{
\tfor (uint32_t i = 0; i < ufs_parts; i++) {
\t\tif (strcmp((const char *)ufs_page->part[i].name, name) == 0) {
\t\t\treturn i;
\t\t}
\t}
\treturn BLOCK_MAX_PARTS;
}
'''

NEW_HELPER = OLD_HELPER + '''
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

OLD_CHECK = '''\t\t\t} else if (ufs_page->part[i].start_lba != UFS_DARWIN_FIRST) {
\t\t\t\twhy = "it does not begin where it did";
\t\t\t} else if (ufs_page->part[i].blocks != UFS_DARWIN_BLOCKS) {
\t\t\t\twhy = "it is not the size it was";
'''

NEW_CHECK = '''\t\t\t} else if (ufs_page->part[i].start_lba != ufs_darwin_first()) {
\t\t\t\twhy = "it does not begin where the window begins";
\t\t\t} else if (ufs_page->part[i].blocks != UFS_DARWIN_BLOCKS) {
\t\t\t\twhy = "it is not the size of the window";
'''

REPLACEMENTS = [
    (OLD_CONSTANTS, NEW_CONSTANTS),
    (OLD_HELPER, NEW_HELPER),
    (OLD_CHECK, NEW_CHECK),
]


def main():
    text = PATH.read_text()
    if 'DARWIN_WINDOW_OFFSET' in text:
        print('the ufs driver already knows the window')
        return
    for old, new in REPLACEMENTS:
        if text.count(old) != 1:
            raise SystemExit('Unexpected ufs driver: ' + old.splitlines()[0][:60])
        text = text.replace(old, new)
    PATH.write_text(text)
    print('told the ufs driver about the darwin window')


if __name__ == '__main__':
    main()
