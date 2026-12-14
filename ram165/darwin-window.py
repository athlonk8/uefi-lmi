"""Give the loader a "darwin" that is a window of the phone's userdata partition.

The port's own device was a partition of its own: a carve at the end of the
userdata partition, with its own GPT entry, written from a phone that had
Android with root. This phone has neither: its userdata partition is not
Android's /data but another system's root image (a SHNGROOT manifest with its
windows at the partition's start), and the partition table is left as it is.

So the port's device becomes a window of that partition: the space behind the
image that is there already. No GPT is written, nothing is carved, and the
image that is there stays. The kernel is handed the window as a partition
named "darwin", so everything downstream (the block service, the kernel's
ufs driver, /dev/ufs_darwin, the writes of the data volume) works as it did.

The window's offset and size are here, in the loader, and in the kernel's
ufs driver, which is told the same two numbers.

Usage: darwin-window.py LOADER_C
"""
import sys
from pathlib import Path

# The constants: the window inside the partition that holds it.
CONSTANTS = '''/*
 * The port's own device on this phone: a window of the userdata partition.
 *
 * The userdata partition here is not Android's /data: it carries another
 * system's root image (a SHNGROOT manifest, with its windows at the
 * partition's start) and has room behind it. No GPT is written and nothing is
 * carved: the port's volumes go into a window of that partition, and the
 * kernel is handed that window as a partition named "darwin".
 *
 * The offset is in the blocks of the partition that holds the window; the
 * window's first block on the unit is that partition's first block plus it.
 */
#define DARWIN_HOST_NAME     "userdata"
#define DARWIN_WINDOW_OFFSET (4ULL * 1024 * 1024)      /* 16 GiB into the partition */
#define DARWIN_WINDOW_BLOCKS (8ULL * 1024 * 1024)      /* 32 GiB */
'''

OLD_CONSTANTS = '''/* first/last LBA of a 64 GiB carve on this phone; the check no longer compares them */
#define BLOCK_DARWIN_FIRST 45398016ULL
#define BLOCK_DARWIN_LAST  62175226ULL
'''

OLD_FUNCTION = '''static int
block_is_darwin(const efi_partition_info *info, const efi_block_io *bio, const struct loader_block_part *bp)
{
\tstatic const efi_guid type = BLOCK_DARWIN_TYPE;
\tstatic const char name[] = "darwin";
\tconst char *why = NULL;

\tfor (unsigned i = 0; i < sizeof(name); i++) {
\t\tif (bp->name[i] != name[i]) {
\t\t\treturn 0;               /* another partition: nothing to say about it */
\t\t}
\t}
\t/* Defence in depth: the port writes iOS into a partition of this type, and
\t * nothing else on the disk has it, so the type is what actually pins the
\t * target down now that the GUID is not compared. */
\tif (memcmp(&info->type_guid, &type, sizeof(type)) != 0) {
\t\twhy = "its type GUID is not an APFS container";
\t} else if (bp->unit != 0) {
\t\twhy = "it is not on the first logical unit";
\t} else if (bp->block_size != 4096) {
\t\twhy = "its block size is not 4096";
\t} else if (bp->blocks < BLOCK_WRITE_FIRST) {
\t\t/* the port's write starts past both cryptexes; a partition too small to
\t\t * hold them cannot be the one it was built against */
\t\twhy = "it is too small to hold the port's volumes";
\t} else if (info->end_lba < BLOCK_WRITE_FIRST) {
\t\twhy = "its last block is before where the port starts writing";
\t} else if (bio->media->read_only) {
\t\twhy = "UEFI gives it out read only";
\t}
\tif (why != NULL) {
\t\tprint("ufs: darwin: no write will be served: %s\\n", why);
\t\treturn 0;
\t}
\tprint("ufs: darwin (LBA %d..%d of unit 0, %d blocks): its blocks from %d on may be written this run\\n",
\t    info->start_lba, info->end_lba, bp->blocks, BLOCK_WRITE_FIRST);
\treturn 1;
}
'''

NEW_FUNCTION = '''/* The partition the port's device is a window of. */
static int
darwin_is_host(const struct loader_block_part *bp)
{
\tstatic const char name[] = DARWIN_HOST_NAME;

\tfor (unsigned i = 0; i < sizeof(name); i++) {
\t\tif (bp->name[i] != name[i]) {
\t\t\treturn 0;               /* another partition: nothing to say about it */
\t\t}
\t}
\treturn bp->block_size == 4096;
}
'''

OLD_CALL = '''\t\tif (block_write_requested && block_is_darwin(info, bio, bp)) {
\t\t\tblock_write_part = (int)block_shared.parts;
\t\t}
'''

NEW_CALL = '''\t\tif (darwin_is_host(bp)) {
\t\t\tdarwin_host = (int)block_shared.parts;
\t\t}
'''

OLD_AFTER_LOOP = '''\t}
\tfor (uint64_t u = 0; u < nunits; u++) {
\t\tstruct loader_block_part *bp = &block_shared.part[block_shared.parts];
\t\tchar *n = bp->name;
'''

NEW_AFTER_LOOP = '''\t}
\t/* The port's own device: a window of the partition that holds it. The
\t * kernel is handed it as a partition named "darwin", so the block service
\t * and everything above it work as they did with a partition of its own. */
\tif (darwin_host >= 0 && block_shared.parts + nunits < BLOCK_MAX_PARTS) {
\t\tstruct loader_block_part *host = &block_shared.part[darwin_host];
\t\tstruct loader_block_part *bp = &block_shared.part[block_shared.parts];

\t\tif (host->unit == 0 && host->blocks > DARWIN_WINDOW_OFFSET + DARWIN_WINDOW_BLOCKS) {
\t\t\tmemset(bp, 0, sizeof(*bp));
\t\t\tmemcpy(bp->name, "darwin", 7);
\t\t\tbp->block_size = 4096;
\t\t\tbp->blocks = DARWIN_WINDOW_BLOCKS;
\t\t\tbp->start_lba = host->start_lba + DARWIN_WINDOW_OFFSET;
\t\t\tbp->unit = host->unit;
\t\t\tbp->lun = host->lun;
\t\t\tbp->flags = 0;
\t\t\tdarwin_offset_blocks = DARWIN_WINDOW_OFFSET;
\t\t\tdarwin_part = (int)block_shared.parts;
\t\t\tblock_bios[block_shared.parts++] = block_bios[darwin_host];
\t\t\tif (block_write_requested) {
\t\t\t\tblock_write_part = darwin_part;
\t\t\t}
\t\t\tprint("ufs: darwin: %s's blocks %d..%d (LBA %d..%d on unit 0): the port's device\\n",
\t\t\t    DARWIN_HOST_NAME, (uint64_t)DARWIN_WINDOW_OFFSET,
\t\t\t    (uint64_t)(DARWIN_WINDOW_OFFSET + DARWIN_WINDOW_BLOCKS - 1),
\t\t\t    bp->start_lba, bp->start_lba + DARWIN_WINDOW_BLOCKS - 1);
\t\t} else {
\t\t\tprint("ufs: darwin: %s cannot hold the port's window\\n", DARWIN_HOST_NAME);
\t\t}
\t} else {
\t\tprint("ufs: darwin: no %s among the partitions: the port has no device\\n", DARWIN_HOST_NAME);
\t}
\tfor (uint64_t u = 0; u < nunits; u++) {
\t\tstruct loader_block_part *bp = &block_shared.part[block_shared.parts];
\t\tchar *n = bp->name;
'''

# The globals: the window's offset in the partition that holds it, the index
# of the window in the list the kernel is given, and the index of the
# partition that holds it.
OLD_GLOBALS = '''static uint8_t block_buffer[BLOCK_BUFFER_SIZE] __attribute__((aligned(0x2000)));
'''

NEW_GLOBALS = '''static uint8_t block_buffer[BLOCK_BUFFER_SIZE] __attribute__((aligned(0x2000)));
/* the port's device: a window of the partition named DARWIN_HOST_NAME */
static uint64_t darwin_offset_blocks;        /* the window's offset in that partition */
static int darwin_part = -1;                 /* the window's index in the list the kernel is given */
static int darwin_host = -1;                 /* the partition that holds it */
'''

# The block service: the kernel's blocks are the window's blocks, and the
# window's blocks are the partition's blocks plus the offset.
OLD_SERVICE = '''\t\tbytes = count * block_shared.part[part].block_size;
'''

NEW_SERVICE = '''\t\tbytes = count * block_shared.part[part].block_size;
\t\t/* the window's blocks are the partition's blocks plus the offset */
\t\tphys_lba = (part == (uint32_t)darwin_part) ? lba + darwin_offset_blocks : lba;
'''

OLD_SERVICE_DECL = '''\tuint64_t lba, count, bytes, started;
'''

NEW_SERVICE_DECL = '''\tuint64_t lba, count, bytes, started, phys_lba;
'''

# The writes the loader does itself: the payload slot and the image the
# computer stages, both in the window.
OLD_WRITE = '''\t\tws = bio->write_blocks(bio, bio->media->media_id, lba_start + (done >> 12), aligned, block_buffer);
'''

NEW_WRITE = '''\t\tws = bio->write_blocks(bio, bio->media->media_id, lba_start + (done >> 12) + darwin_offset_blocks,
\t\t    aligned, block_buffer);
'''

OLD_READBACK = '''\t\tws = bio->read_blocks(bio, bio->media->media_id, lba_start + (done >> 12), aligned, block_buffer);
'''

NEW_READBACK = '''\t\tws = bio->read_blocks(bio, bio->media->media_id, lba_start + (done >> 12) + darwin_offset_blocks,
\t\t    aligned, block_buffer);
'''

OLD_STAGE_WRITE = '''\t\t\t\tefi_status ws = bio->write_blocks(bio, bio->media->media_id, done >> 12, chunk, (void *)(src + done));
'''

NEW_STAGE_WRITE = '''\t\t\t\tefi_status ws = bio->write_blocks(bio, bio->media->media_id,
\t\t\t\t    (done >> 12) + darwin_offset_blocks, chunk, (void *)(src + done));
'''

OLD_STAGE_BYTES = '''\t\t\tuint64_t darwin_bytes = (BLOCK_DARWIN_LAST - BLOCK_DARWIN_FIRST + 1) * 4096ULL;
'''

NEW_STAGE_BYTES = '''\t\t\tuint64_t darwin_bytes = DARWIN_WINDOW_BLOCKS * 4096ULL;
'''

# The lookup of the partition the port's device lives in.
OLD_FIND = '''\t\t\t\tif (block_is_darwin(info, b, &bp)) {
\t\t\t\t\tbio = b;
\t\t\t\t\tbreak;
\t\t\t\t}
'''

NEW_FIND = '''\t\t\t\tif (darwin_is_host(&bp)) {
\t\t\t\t\tbio = b;
\t\t\t\t\tdarwin_offset_blocks = DARWIN_WINDOW_OFFSET;
\t\t\t\t\tbreak;
\t\t\t\t}
'''

# A write of one piece of the image, at a block of the window: the image is
# larger than the memory the loader can keep, so it comes in pieces.
OLD_WRITE_AT = '''\t\t} else if (starts_with(cmd, "oem write-darwin")) {
'''

NEW_WRITE_AT = '''\t\t} else if (starts_with(cmd, "oem write-darwin-at ")) {
\t\t\tefi_block_io *bio = find_darwin_bio();
\t\t\tconst uint8_t *src = (const uint8_t *)(uintptr_t)(win_base + RESIDENT_RD_OFFSET);
\t\t\tuint64_t lba = parse_number(cmd + 21, 16);
\t\t\tuint64_t done = 0;

\t\t\tif (!resident_rd_size || (resident_rd_size & 4095) != 0) {
\t\t\t\tfb_reply("FAIL", "bad staged image size");
\t\t\t\treturn;
\t\t\t}
\t\t\tif (bio == NULL) {
\t\t\t\tfb_reply("FAIL", "darwin partition check failed");
\t\t\t\treturn;
\t\t\t}
\t\t\tif (lba + ((resident_rd_size + 4095) >> 12) > DARWIN_WINDOW_BLOCKS) {
\t\t\t\tfb_reply("FAIL", "the piece does not fit in the window");
\t\t\t\treturn;
\t\t\t}
\t\t\twhile (done < resident_rd_size) {
\t\t\t\tuint64_t chunk = resident_rd_size - done;
\t\t\t\tuint32_t want;
\t\t\t\tefi_status ws;

\t\t\t\tif (chunk > BLOCK_BUFFER_SIZE) {
\t\t\t\t\tchunk = BLOCK_BUFFER_SIZE;
\t\t\t\t}
\t\t\t\twant = ufs_crc32(src + done, chunk);
\t\t\t\tws = bio->write_blocks(bio, bio->media->media_id,
\t\t\t\t    lba + (done >> 12) + darwin_offset_blocks, chunk, (void *)(src + done));
\t\t\t\tif (EFI_ERROR(ws)) {
\t\t\t\t\tfb_reply("FAIL", "write_blocks error");
\t\t\t\t\treturn;
\t\t\t\t}
\t\t\t\tbio->flush_blocks(bio);
\t\t\t\tws = bio->read_blocks(bio, bio->media->media_id,
\t\t\t\t    lba + (done >> 12) + darwin_offset_blocks, chunk, block_buffer);
\t\t\t\tflush_dcache((uint64_t)(uintptr_t)block_buffer, (uint64_t)(uintptr_t)block_buffer + chunk);
\t\t\t\tif (EFI_ERROR(ws) || ufs_crc32(block_buffer, chunk) != want) {
\t\t\t\t\tfb_reply("FAIL", "readback verify mismatch");
\t\t\t\t\treturn;
\t\t\t\t}
\t\t\t\tdone += chunk;
\t\t\t\twdt_pet();
\t\t\t}
\t\t\tresident_rd_size = 0;
\t\t\tfb_reply("OKAY", "darwin piece written");
\t\t} else if (starts_with(cmd, "oem write-darwin")) {
'''

# The command has to be one the loader lets through.
OLD_WHITELIST = '''str_eq(cmd,"oem write-darwin") ||'''

NEW_WHITELIST = '''str_eq(cmd,"oem write-darwin") || starts_with(cmd,"oem write-darwin-at ") ||'''

# The block service's own reads and writes of the window's blocks.
OLD_IO = '''\t\t\t\ts = bio->write_blocks(bio, bio->media->media_id, lba, bytes, block_buffer);
\t\t\t\tif (!EFI_ERROR(s)) {
\t\t\t\t\tbio->flush_blocks(bio);
\t\t\t\t\ts = bio->read_blocks(bio, bio->media->media_id, lba, bytes, block_buffer);
'''

NEW_IO = '''\t\t\t\ts = bio->write_blocks(bio, bio->media->media_id, phys_lba, bytes, block_buffer);
\t\t\t\tif (!EFI_ERROR(s)) {
\t\t\t\t\tbio->flush_blocks(bio);
\t\t\t\t\ts = bio->read_blocks(bio, bio->media->media_id, phys_lba, bytes, block_buffer);
'''

OLD_READ = '''\t\t} else if (op == BLOCK_OP_READ) {
\t\t\ts = bio->read_blocks(bio, bio->media->media_id, lba, bytes, block_buffer);
'''

NEW_READ = '''\t\t} else if (op == BLOCK_OP_READ) {
\t\t\ts = bio->read_blocks(bio, bio->media->media_id, phys_lba, bytes, block_buffer);
'''

REPLACEMENTS = [
    (OLD_CONSTANTS, CONSTANTS),
    (OLD_GLOBALS, NEW_GLOBALS),
    (OLD_FUNCTION, NEW_FUNCTION),
    (OLD_CALL, NEW_CALL),
    (OLD_AFTER_LOOP, NEW_AFTER_LOOP),
    (OLD_SERVICE_DECL, NEW_SERVICE_DECL),
    (OLD_SERVICE, NEW_SERVICE),    (OLD_IO, NEW_IO),
    (OLD_READ, NEW_READ),
    (OLD_WRITE, NEW_WRITE),
    (OLD_READBACK, NEW_READBACK),
    (OLD_STAGE_WRITE, NEW_STAGE_WRITE),
    (OLD_STAGE_BYTES, NEW_STAGE_BYTES),
    (OLD_FIND, NEW_FIND),
    (OLD_WRITE_AT, NEW_WRITE_AT),
    (OLD_WHITELIST, NEW_WHITELIST),
]


def main():
    path = Path(sys.argv[1])
    text = path.read_text()
    if 'DARWIN_WINDOW_OFFSET' in text:
        print('the loader already has the window')
        return
    for old, new in REPLACEMENTS:
        if text.count(old) != 1:
            raise SystemExit('Unexpected loader source: ' + old.splitlines()[0][:60])
        text = text.replace(old, new)
    path.write_text(text)
    print('gave the loader a darwin window')


if __name__ == '__main__':
    main()
