from pathlib import Path
import sys
p=Path(sys.argv[1])
s=p.read_text()
if 'RAM only, cp61' not in s: raise SystemExit('requires RAM whitelist')
a=s.index('static int\nrun_kernel(int have_checkpoint')
s=s[:a]+r"""
static int
lmi_super_read(uint64_t first, uint64_t count)
{
    static const efi_guid pg = EFI_PARTITION_INFO_GUID;
    static const efi_guid bg = EFI_BLOCK_IO_GUID;
    efi_handle *h = NULL;
    uint64_t n = 0;
    int ok = 0;
    staged_len = 0;
    if (!count || count > BLOCK_BUFFER_SIZE / 4096 || first > 0xffffff ||
        EFI_ERROR(BS->locate_handle_buffer(ByProtocol, &pg, NULL, &n, &h))) return 0;
    for (uint64_t i=0; i<n; i++) {
        efi_partition_info *info = NULL;
        efi_block_io *bio = NULL;
        struct loader_block_part bp;
        if (EFI_ERROR(BS->handle_protocol(h[i], &pg, (void **)&info)) || !info ||
            EFI_ERROR(BS->handle_protocol(h[i], &bg, (void **)&bio)) || !bio || !bio->media) continue;
        memset(&bp, 0, sizeof(bp));
        ufs_name(info, bp.name, sizeof(bp.name));
        if (!str_eq(bp.name,"super") || bio->media->block_size != 4096 ||
            first + count - 1 > bio->media->last_block) continue;
        if (!EFI_ERROR(bio->read_blocks(bio,bio->media->media_id,first,count*4096,block_buffer))) {
            staged_data = (const char *)block_buffer;
            staged_len = count*4096;
            ok = 1;
        }
        break;
    }
    BS->free_pool(h);
    return ok;
}
""" +s[a:]
a=s.index('} else if (starts_with(cmd, "oem readhead"))')
b=s.index('} else if (starts_with(cmd, "oem memmap"))',a)
s=s[:a]+r"""} else if (starts_with(cmd, "oem super ")) {
            char *p = cmd+10;
            uint64_t first = lmi_number(&p);
            if (busy || *p!=' ') { fb_reply("FAIL","invalid request"); return; }
            p++;
            uint64_t len = lmi_number(&p);
            if (*p || !lmi_super_read(first,len)) { fb_reply("FAIL","super read failed"); return; }
            fb_reply("OKAY","");
        """+s[b:]
s=s.replace('starts_with(cmd,"oem readhead")','starts_with(cmd,"oem super ")')
a=s.index('static void\nlmi_readhead(')
b=s.index('static int\nlmi_super_read',a)
s=s[:a]+s[b:]
assert 'oem readhead' not in s and 'block_write_requested = 0;' in s and '->write_blocks(' not in s and 'oem super ' in s
p.write_text(s)
