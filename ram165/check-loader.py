"""Check that the loader in the boot image is the kind that was asked for.

The boot image carries the loader as bytes, and what it may do depends on
which one it is: the RAM kit's loader refuses to write and boots only from
memory, the port's own loader has the darwin window and the CP64 command
line. A build that put the wrong one in would boot and then refuse to do
what it was built for, so the bytes are checked before they are put in.

usage: check-loader.py LOADER_EFI ram|modeb
"""
import sys
from pathlib import Path

path = Path(sys.argv[1])
kind = sys.argv[2] if len(sys.argv) > 2 else 'ram'
b = path.read_bytes()

if not b.startswith(b'MZ'):
    raise SystemExit(f'{path} is not an EFI application')

if kind == 'ram':
    # the RAM kit: the loader boots from memory and writes nothing
    if b'RAM only, cp61' not in b:
        raise SystemExit('the RAM kit wants the loader that refuses to write')
    if b'ufs_write=1' in b:
        raise SystemExit('the RAM kit wants the loader that writes nothing')
    if b'systrace=0 applog=1 cpus=8 touchscreen=1 lmi_touch=6 ' not in b:
        raise SystemExit('the RAM kit wants the CP61 command line')
elif kind == 'modeb':
    # the port's own loader: the darwin window, the CP64 command line, writes
    if b'RAM only, cp61' in b:
        raise SystemExit('the port wants the loader that is not the RAM one')
    if b'ufs_write=1' not in b:
        raise SystemExit('the port wants the loader that writes')
    if b'ufs: darwin:' not in b:
        raise SystemExit('the port wants the loader with the darwin window')
    if b'touchscreen=1 lmi_touch=6 lmi_gpu=46' not in b:
        raise SystemExit('the port wants the CP64 command line')
else:
    raise SystemExit(f'unknown kind: {kind}')

print(f'check-loader: the loader is the {kind} one')
