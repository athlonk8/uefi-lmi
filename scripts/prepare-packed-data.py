#!/usr/bin/env python3
"""Verify the selected owner Data seed and grow a packed copy for the payload."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('unixnu', type=Path)
    parser.add_argument('seed_dir', type=Path)
    parser.add_argument('defconfig', type=Path)
    args = parser.parse_args()
    tree = args.unixnu.resolve()

    compiled_uuids = re.findall(r'^CONFIG_XNU_OWNER_DATA_VOLUME_UUID="([^"]+)"$',
                                args.defconfig.read_text(), re.MULTILINE)
    manifest = json.loads((args.seed_dir / 'seed.json').read_text())
    if compiled_uuids != [manifest['volume_uuid']]:
        raise SystemExit('Data seed does not match the UUID selected by the defconfig')

    raw = args.seed_dir / 'owner-data-32.cdr'
    packed = args.seed_dir / 'owner-data-32.dbr'
    grown = args.seed_dir / 'owner-data-3g.dbr'
    result = subprocess.check_output([
        sys.executable, '-I', str(tree / 'drivers/DarwinBoot/Test/packed_ramdisk.py'), str(raw), str(packed)])
    if json.loads(result)['sha256'] != manifest['sha256']:
        raise SystemExit('Packed seed does not reproduce the original Data image')

    subprocess.run([sys.executable, '-I', str(tree / 'scripts/seed-data-grow.py'),
                    '--gib', '3', str(packed), str(grown)], check=True)
    sys.path.insert(0, str(tree / 'scripts'))
    from unixnu.runtime import seed_uuid
    if seed_uuid(tree, grown) != manifest['volume_uuid']:
        raise SystemExit('Growing the Data seed changed its volume UUID')
    print(f"Data seed {manifest['volume_uuid']}: {grown.stat().st_size} bytes packed")


if __name__ == '__main__':
    main()
