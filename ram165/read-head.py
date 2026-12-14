"""Add a command that reads the first blocks of a partition to the loader.

The loader already talks to the UFS unit: it finds partitions through the
partition information protocol and reads blocks through the block I/O
protocol. This adds "oem readhead NAME", which reads the first four
blocks of that partition and prints them as hex, so the host can look at
a filesystem's superblock (the f2fs magic is at offset 1024) without
booting Android and without root.

The bytes are printed as 32-bit words because the loader's printf has no
width or padding.

Usage: read-head.py LOADER_C
"""
import sys
from pathlib import Path

FUNCTION = '''
static void
lmi_readhead(char *name)
{
\tstatic const efi_guid part_guid = EFI_PARTITION_INFO_GUID;
\tstatic const efi_guid blk_guid = EFI_BLOCK_IO_GUID;
\tefi_handle *handles = NULL;
\tuint64_t count = 0, i;

\tif (EFI_ERROR(BS->locate_handle_buffer(ByProtocol, &part_guid, NULL, &count, &handles))) {
\t\tprint("readhead: no partition information\\n");
\t\treturn;
\t}
\tfor (i = 0; i < count; i++) {
\t\tefi_partition_info *info = NULL;
\t\tefi_block_io *bio = NULL;
\t\tstruct loader_block_part bp;

\t\tif (EFI_ERROR(BS->handle_protocol(handles[i], &part_guid, (void **)&info)) || info->type != 2 ||
\t\t    EFI_ERROR(BS->handle_protocol(handles[i], &blk_guid, (void **)&bio)) || !bio->media) {
\t\t\tcontinue;
\t\t}
\t\tmemset(&bp, 0, sizeof(bp));
\t\tufs_name(info, bp.name, sizeof(bp.name));
\t\t{
\t\t\t/* the loader has no libc: the name matches when it is a prefix */
\t\t\tuint32_t k = 0;

\t\t\twhile (name[k] && bp.name[k] == name[k]) k++;
\t\t\tif (name[k]) continue;
\t\t}
\t\t{
\t\t\tuint32_t mid = bio->media->media_id;
\t\t\tuint32_t bsize = bio->media->block_size;
\t\t\tuint32_t blk;

\t\t\tprint("readhead: %s media=%u block_size=%u last_block=%x\\n",
\t\t\t    bp.name, (uint64_t)mid, (uint64_t)bsize, (uint64_t)bio->media->last_block);
\t\t\tfor (blk = 0; blk < 4; blk++) {
\t\t\t\tuint32_t off;

\t\t\t\tmemset(block_buffer, 0, bsize);
\t\t\t\tif (EFI_ERROR(bio->read_blocks(bio, mid, blk, bsize, block_buffer))) {
\t\t\t\t\tprint("readhead: %s block %x cannot be read\\n", bp.name, (uint64_t)blk);
\t\t\t\t\tcontinue;
\t\t\t\t}
\t\t\t\tprint("readhead: %s block %x\\n", bp.name, (uint64_t)blk);
\t\t\t\tfor (off = 0; off + 32 <= bsize; off += 32) {
\t\t\t\t\tconst uint8_t *p = (const uint8_t *)block_buffer + off;
\t\t\t\t\tint nonzero = 0;
\t\t\t\t\tuint32_t k;

\t\t\t\t\tfor (k = 0; k < 32; k++) {
\t\t\t\t\t\tif (p[k]) nonzero = 1;
\t\t\t\t\t}
\t\t\t\t\tif (!nonzero) continue;
\t\t\t\t\tprint("  %x:", (uint64_t)off);
\t\t\t\t\tfor (k = 0; k < 32; k += 4) {
\t\t\t\t\t\tuint32_t v = (uint32_t)p[k] | ((uint32_t)p[k + 1] << 8) |
\t\t\t\t\t\t    ((uint32_t)p[k + 2] << 16) | ((uint32_t)p[k + 3] << 24);
\t\t\t\t\t\tprint(" %x", (uint64_t)v);
\t\t\t\t\t}
\t\t\t\t\tprint("\\n");
\t\t\t\t}
\t\t\t}
\t\t}
\t\tbreak;
\t}
\tBS->free_pool(handles);
}
'''

ANCHOR_FUNCTION = 'static int\nrun_kernel(int have_checkpoint, uint64_t checkpoint)\n{\n'
ANCHOR_COMMAND = '''		} else if (starts_with(cmd, "oem memmap")) {'''


def main():
    path = Path(sys.argv[1])
    text = path.read_text()
    if 'lmi_readhead' in text:
        print('the readhead command is already there')
        return
    if text.count(ANCHOR_FUNCTION) != 1:
        raise SystemExit('Unexpected run_kernel')
    if text.count(ANCHOR_COMMAND) != 1:
        raise SystemExit('Unexpected command list')
    text = text.replace(ANCHOR_FUNCTION, FUNCTION + '\n' + ANCHOR_FUNCTION)
    text = text.replace(ANCHOR_COMMAND,
                        '''		} else if (starts_with(cmd, "oem readhead")) {
			lmi_readhead(cmd + 14);
			fb_reply("OKAY", "");
''' + ANCHOR_COMMAND)
    path.write_text(text)
    print('added the readhead command to the loader')


if __name__ == '__main__':
    main()
