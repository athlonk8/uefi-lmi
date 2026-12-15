from pathlib import Path
from shutil import copyfile,copytree
import subprocess,sys
tree,umi,port=map(Path,sys.argv[1:])
o=umi/'devices/xiaomi-mi-10/overlays'
lmi=port/'patches/kernel'
d=tree/'bsd/dev'
inc=tree/'bsd/sys'
for f in ['umi_pcie.c','umi_pcie_phy.h','umi_mhi.c','umi_rpmh.c','hakios.wifi.c','hakios.lx.c','hakios.wlfw.c','hakios.qmi.c','hakios.apple80211.c','hakios.board.c']:
    copyfile(o/'xnu/files/bsd/dev'/f,d/f)
for f in ['umi_mhi.h','umi_pcie.h','hakios.board.h','hakios.lx.h','hakios.qmi.h','hakios.qrtr.h']:
    copyfile(o/'xnu/files/bsd/sys'/f,inc/f)
copyfile(lmi/'hakios.umi_wifi.c',d/'umi_wifi.c')
pass
for patch in ['04-wifi-qca6390-napi-and-m3.patch','08-lmi-rpmh-and-mhi.patch']:
    raw=(lmi/patch).read_bytes()
    for cwd,t in [(Path('.'),'wifi/'),(tree,'bsd/')]:
        sections=[b'--- a/'+x for x in raw.split(b'--- a/')[1:] if x.startswith(t.encode())]
        if sections:subprocess.run(['patch','-p1','-f','-F','0'],input=b''.join(sections),cwd=cwd,check=True)
conf=tree/'bsd/conf/files'
with conf.open('a') as f:
    for unit in ('umi_pcie','umi_mhi','umi_rpmh','umi_wifi','hakios.board'):
        f.write(f'\nbsd/dev/{unit}.c\toptional hakios_wifi\n')
