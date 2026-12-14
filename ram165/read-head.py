"""Add a command that reads the blocks of a partition to the loader.

The loader already talks to the UFS unit: it finds partitions through the
partition information protocol and reads blocks through the block I/O
protocol. This adds "oem readhead NAME [START COUNT|find XXXX]", which lists
every partition the UEFI can see and then prints the blocks of NAME as hex,
so the host can look at a filesystem's superblock (the f2fs magic is at
offset 1024) without booting Android and without root.

"find XXXX" looks for a four-byte pattern instead of dumping: the bytes of a
name are printed as they are, the pattern is the little-endian number, so the
f2fs magic 0xf2f52010 is written 1020f52f.

The bytes are printed as 32-bit words because the loader's printf has no
width or padding, and it only understands %s, %x and %d.

Usage: read-head.py LOADER_C
"""
import sys
from pathlib import Path

FUNCTION = '''
static uint64_t
lmi_number(char **p)
{
\tuint64_t v = 0;

\twhile (**p >= '0' && **p <= '9') {
\t\tv = v * 10 + (uint64_t)(**p - '0');
\t\t(*p)++;
\t}
\treturn v;
}

static void
lmi_readhead(char *name, uint64_t first, uint64_t count, uint32_t find)
{
\tstatic const efi_guid part_guid = EFI_PARTITION_INFO_GUID;
\tstatic const efi_guid blk_guid = EFI_BLOCK_IO_GUID;
\tefi_handle *handles = NULL;
\tuint64_t handles_count = 0, i;

\tif (EFI_ERROR(BS->locate_handle_buffer(ByProtocol, &part_guid, NULL, &handles_count, &handles))) {
\t\tprint("readhead: no partition information\\n");
\t\treturn;
\t}
\tfor (i = 0; i < handles_count; i++) {
\t\tefi_partition_info *info = NULL;
\t\tefi_block_io *bio = NULL;
\t\tstruct loader_block_part bp;
\t\tuint32_t k = 0;
\t\tint match = 0;

\t\tif (EFI_ERROR(BS->handle_protocol(handles[i], &part_guid, (void **)&info)) || !info ||
\t\t    EFI_ERROR(BS->handle_protocol(handles[i], &blk_guid, (void **)&bio)) || !bio || !bio->media) {
\t\t\tcontinue;
\t\t}
\t\tmemset(&bp, 0, sizeof(bp));
\t\tufs_name(info, bp.name, sizeof(bp.name));
\t\tprint("part %s type %d media %d block %d last %x lba %x..%x\\n", bp.name,
\t\t    (uint64_t)info->type, (uint64_t)bio->media->media_id,
\t\t    (uint64_t)bio->media->block_size, (uint64_t)bio->media->last_block,
\t\t    (uint64_t)info->start_lba, (uint64_t)info->end_lba);
\t\t/* the loader has no libc: the name matches when it is a prefix */
\t\twhile (name[k] && bp.name[k] == name[k]) k++;
\t\tif (!name[k]) match = 1;
\t\tif (!match) continue;
\t\t{
\t\t\tuint32_t mid = bio->media->media_id;
\t\t\tuint32_t bsize = bio->media->block_size;
\t\t\tuint64_t blk;

\t\t\tif (bsize == 0 || bsize > BLOCK_BUFFER_SIZE) {
\t\t\t\tprint("readhead: %s: a block of %d bytes is not usable\\n", bp.name, (uint64_t)bsize);
\t\t\t\tbreak;
\t\t\t}
\t\t\tfor (blk = first; blk < first + count; blk++) {
\t\t\t\tuint32_t off;

\t\t\t\tmemset(block_buffer, 0, bsize);
\t\t\t\tif (EFI_ERROR(bio->read_blocks(bio, mid, blk, bsize, block_buffer))) {
\t\t\t\t\tprint("readhead: %s block %x cannot be read\\n", bp.name, blk);
\t\t\t\t\tcontinue;
\t\t\t\t}
\t\t\t\tif (find) {
\t\t\t\t\tfor (off = 0; off + 4 <= bsize; off++) {
\t\t\t\t\t\tconst uint8_t *p = (const uint8_t *)block_buffer + off;
\t\t\t\t\t\tuint32_t v = (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
\t\t\t\t\t\t    ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);

\t\t\t\t\t\tif (v == find) {
\t\t\t\t\t\t\tprint("readhead: %s block %x offset %x has %x\\n", bp.name, blk,
\t\t\t\t\t\t\t    (uint64_t)off, (uint64_t)find);
\t\t\t\t\t\t}
\t\t\t\t\t}
\t\t\t\t\tcontinue;
\t\t\t\t}
\t\t\t\tprint("readhead: %s block %x\\n", bp.name, blk);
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

COMMAND = '''		} else if (starts_with(cmd, "oem readhead")) {
			char *p = cmd + 13;
			uint64_t first = 0, count = 4;
			uint32_t find = 0;

			if (!cmd[13]) {
				fb_reply("FAIL", "oem readhead NAME [START COUNT|find XXXX]");
				return;
			}
			while (*p && *p != ' ') p++;
			if (*p) {
				*p++ = 0;
				while (*p == ' ') p++;
				if (*p == 'f' || *p == 'F') {
					p++;
					while (*p == ' ') p++;
					while (*p) {
						uint32_t d;

						if (*p >= '0' && *p <= '9') d = (uint32_t)(*p - '0');
						else if (*p >= 'a' && *p <= 'f') d = (uint32_t)(*p - 'a' + 10);
						else if (*p >= 'A' && *p <= 'F') d = (uint32_t)(*p - 'A' + 10);
						else break;
						find = (find << 4) | d;
						p++;
					}
					count = 16;
				} else {
					first = lmi_number(&p);
					while (*p == ' ') p++;
					if (*p) count = lmi_number(&p);
				}
			}
			lmi_readhead(cmd + 13, first, count, find);
			fb_reply("OKAY", "");
'''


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
    text = text.replace(ANCHOR_COMMAND, COMMAND + ANCHOR_COMMAND)
    path.write_text(text)
    print('added the readhead command to the loader')


if __name__ == '__main__':
    main()
