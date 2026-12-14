"""Connect the pinned lmi FT3518 driver to the Darwin 22 input queue."""
from pathlib import Path
import sys,hashlib
src,tree,port=map(Path,sys.argv[1:])
port=port/'patches/kernel/touch-ft3518'
dev=tree/'bsd/dev'
def checked(path,sha):
    b=path.read_bytes()
    if hashlib.sha256(b).hexdigest()!=sha: raise ValueError(path)
    return b.decode()
def replace(s,a,b):
    if s.count(a)!=1: raise ValueError(a)
    return s.replace(a,b)
def remove(s,a,b):
    i=s.index(a)
    j=s.index(b,i)
    return s[:i]+s[j:]
d=checked(port/'lmi-touch.c','8a37d27448a5dbe3adc0371331227eb6442030639a7b8934c6229e4b499be36e')
# Keep the driver's ID, power, timing and report checks. Exclude diagnostic drawing,
# user-register snapshots and RAM scratch-page logging from the production path.
d=remove(d,'/* Called only by the two bounded ustacks','static void fence(void)')
d=remove(d,'#ifdef LMI_TOUCH_SMP\n            smp_touch_poll','\n#ifndef LMI_TOUCH_COMPACT_LOG')
d=d.replace('hakios_console_force_line(line);','log_line(line); log_line("\\n");')
d=d.replace('loader_return_now();','loader_return();')
d=replace(d,'if(i==3 || (i>=2 && mode<3))continue;', 'if(i!=3 && i>=2 && mode<3)continue;')
d=replace(d,'if(mode<1 || mode>6)', 'if(mode!=6)')
d=replace(d,'#include "lmi-touch-timing.h"',(port/'lmi-touch-timing.h').read_text())
d=replace(d,'if(reports++<12)', 'if(!reports) log_line("LMI_FIRST_CONTACT\\n");\n                    if(reports++<12)')
if 'a && c && id==0x54 && id2==0x52' not in d: raise ValueError('controller check')
(dev/'lmi_panel.c').write_text(d)
conf=tree/'bsd/conf/files'
s=conf.read_text()
marker='# end of the HakiOS drivers'
conf.write_text(replace(s,marker,marker+'\nbsd/dev/lmi_panel.c                     standard'))
q=src/'drivers/input/hakios.input.c'
s=checked(q,'e61325b1004031143cceabd05495e3ffe9d2557c6b81a629847a1f87e2b73423')
s=replace(s,'#include <kern/clock.h>', '''#include <kern/clock.h>
#include <kern/thread.h>
#include <machine/machine_routines.h>
extern vm_offset_t ml_io_map(vm_offset_t, vm_size_t);
extern vm_offset_t ml_io_map_unmappable(vm_offset_t, vm_size_t, uint32_t);
extern kern_return_t thread_terminate(thread_t);
extern void lmi_touch_thread(void *, int);''')
i=s.index('\tif (major < 0 || devfs_make_node')
j=s.index('\thakios_cpufreq_init();',i)
s=s[:i]+r'''    _Static_assert(sizeof(struct hakios_touch)==24, "redwood event layout");
    void *node = major < 0 ? NULL : devfs_make_node(makedev(major, 0), DEVFS_CHAR,
        UID_ROOT, GID_WHEEL, 0666, "hakios-touch");
    exit_call = thread_call_allocate(exit_hold_elapsed, NULL);
    uint32_t mode = 0;
    if (!node || devfs_make_link(node, "redwood-touch") != 0) {
        hakios_tl("LMI_TOUCH_NODE_FAILED\n");
    } else if (PE_parse_boot_argn("lmi_touch", &mode, sizeof(mode)) && mode == 6) {
        thread_t worker;
        if (kernel_thread_start(lmi_touch_thread, NULL, &worker) == KERN_SUCCESS) {
            thread_deallocate(worker);
            hakios_tl("LMI_TOUCH_LINKED\n");
        } else {
            hakios_tl("LMI_TOUCH_THREAD_FAILED\n");
        }
    }
'''+s[j:]
pos=s.index('\treturn 0;',s.index('\ntouch_open('))
s=s[:pos]+'\thakios_tl("LMI_TOUCH_OPEN\\n");\n'+s[pos:]
pos=s.index('\treturn moved ? 0 : error;')
s=s[:pos]+r'''    static uint32_t first_read;
    if (moved && !__atomic_exchange_n(&first_read, 1, __ATOMIC_RELAXED))
        hakios_tl("LMI_TOUCH_FIRST_READ\n");
'''+s[pos:]
s+=r'''
/* No panel diagnostics. Keep the log in the existing loader buffer. */
typedef unsigned long long lmi_u64;
lmi_u64 lmi_shim_io_map(lmi_u64 phys,lmi_u64 size) { return ml_io_map(phys,size); }
lmi_u64 lmi_shim_io_map_memory(lmi_u64 phys,lmi_u64 size) { return ml_io_map_unmappable(phys,size,0); }
void lmi_shim_delay(unsigned int us, unsigned int unused) {
    (void)unused;
    if (us) delay_for_interval(us, NSEC_PER_USEC);
}
void lmi_shim_log_line(const char *line) { hakios_tl("%s",line); }
void lmi_shim_log_hex(lmi_u64 n) { hakios_tl("%llx\n",n); }
int lmi_shim_boot_arg(const char *name, void *value, int size) { return PE_parse_boot_argn(name,value,size); }
void *lmi_shim_current_thread(void) { return (void *)current_thread(); }
int lmi_shim_terminate(void *t) { return thread_terminate((thread_t)t); }
void lmi_shim_touch_post(unsigned int type,unsigned int finger,unsigned int x,unsigned int y) {
    hakios_touch_post(type,finger,x,y);
}
void lmi_touch_note(const char *name,lmi_u64 value) { hakios_tl("LMI touch %s=%llx\n",name,value); }
'''
q.write_text(s)
(dev/'hakios.input.c').write_text(s)
