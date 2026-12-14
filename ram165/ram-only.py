"""Limit the pinned LMI loader to volatile boot and diagnostics."""
from pathlib import Path
import re,sys
f=Path(sys.argv[1])
s=f.read_text()
# Keep loader output over USB while leaving the iOS framebuffer to SpringBoard.
old='#define LMI_CP61_RAM_CMDLINE "-v systrace=0 applog=1 cpus=8 '
if s.count(old)!=1:
    sys.exit('Unexpected LMI arguments')
s=s.replace(old,'#define LMI_CP61_RAM_CMDLINE "systrace=0 applog=1 cpus=8 touchscreen=1 lmi_touch=6 ')
def between(a,b,body):
    global s
    i=s.index(a)
    j=s.index(b,i)
    s=s[:i]+body+s[j:]
between('    /* This exact board-only diagnostic','int busy = running_live', '''    if (!(starts_with(cmd,"getvar:") || starts_with(cmd,"download:") ||
          str_eq(cmd,"upload") || str_eq(cmd,"oem log") || str_eq(cmd,"oem screenshot") ||
          str_eq(cmd,"oem memmap") || str_eq(cmd,"reboot") || str_eq(cmd,"oem reboot") ||
          str_eq(cmd,"oem stop") || str_eq(cmd,"oem ramdisk") || str_eq(cmd,"oem ramdisk none") ||
          str_eq(cmd,"oem run 61"))) {
        fb_reply("FAIL","RAM only, cp61"); return;
    }
    ''')
between('    if (!have_checkpoint || !(checkpoint==999', '    pi.forced_base=0;', '''    if (!have_checkpoint || checkpoint != 61) return 0;
    pi.cmdline = LMI_CP61_RAM_CMDLINE;
    screen_quiet = 1;
''')
between('} else if (starts_with(cmd, "oem write-darwin")) {','} else if (starts_with(cmd, "oem ramdisk")) {','')
between('block_write_requested |= starts_with(c, "ufs_write=1")', 'hc_requested |=', 'block_write_requested = 0;\n        ')
s,n=re.subn(r'bio->write_blocks\([^;\n]*?\)(?=\)*[; {])',r'((efi_status)(1ULL<<63 | 8))',s)
s,m=re.subn(r'bio->flush_blocks\(bio\);',r'(void)0;',s)
if (n,m)!=(3,3) or re.search(r'->(write_blocks|flush_blocks|erase_blocks|write_disk)\s*\(',s):
    sys.exit(f'Unexpected I/O sites: {n} {m}')
f.write_text('#ifdef LOADER_OFFLINE_AUTO\n#error RAM only\n#endif\n'+s)
