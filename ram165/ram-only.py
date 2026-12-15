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
# The framebuffer driver's own defaults for the RAM boot. The pinned loader sets
# fb_queue=1 and fb_beat=0: one frame may wait for the panel instead of two, and
# the frames are pushed as soon as they are ready instead of on a beat of the
# refresh rate. MiniIOMobileFramebuffer.cpp records 28% of the frames finishing
# inside 16.7 ms with two waiting against 33% with one, and the beat is what
# paces the presentation evenly (the panel's own scan cannot be read here).
def cp61(line):
    m=re.search(r'^#define LMI_CP61_RAM_CMDLINE "([^"]*)"$',line,re.M)
    if not m:
        sys.exit('No CP61 command line')
    args=m.group(1)
    if args.count('fb_queue=1 fb_beat=0')!=1:
        sys.exit('Unexpected framebuffer arguments: '+args)
    args=args.replace('fb_queue=1 fb_beat=0','fb_queue=2 fb_beat=1 touch_lat=1 fbscale=2 gpu=1')
    return line[:m.start(1)]+args+line[m.end(1):]
s=cp61(s)
def between(a,b,body):
    global s
    i=s.index(a)
    j=s.index(b,i)
    s=s[:i]+body+s[j:]
between('    /* This exact board-only diagnostic','int busy = running_live', '''    if (!(starts_with(cmd,"getvar:") || starts_with(cmd,"download:") ||
          str_eq(cmd,"upload") || str_eq(cmd,"oem log") || str_eq(cmd,"oem screenshot") ||
          str_eq(cmd,"oem memmap") || str_eq(cmd,"reboot") || str_eq(cmd,"oem reboot") ||
          str_eq(cmd,"oem stop") || str_eq(cmd,"oem ramdisk") || str_eq(cmd,"oem ramdisk none") ||
          str_eq(cmd,"oem run 61") || starts_with(cmd,"oem readhead"))) {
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
