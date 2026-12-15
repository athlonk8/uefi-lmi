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
header=inc/'hakios.input.h'
s=header.read_text()
proto=[l for l in (o/'xnu/files/bsd/sys/hakios.input.h').read_text().splitlines() if l.startswith(('bool umi_wifi_', 'void umi_wifi_', 'int hakios_wifi_umi_', 'void hakios_wifi_umi_', 'bool hakios_wlfw_query(', 'bool hakios_wifi_radio_map_at('))]
assert len(proto)==9
anchor='bool hakios_wifi_radio_map('
assert s.count(anchor)==1
header.write_text(s.replace(anchor,'\n'.join(proto)+'\n'+anchor))
f=d/'hakios.wifi.c'
s=f.read_text()
a=s.index('{',s.index('if (!PE_parse_boot_arg_str("wifi_mac"'))+1
b=s.index('\n\t}\n\tgood = true;',a)
s=s[:a]+'''
        uint64_t len = 0;
        const uint8_t *mac = image_file("wlan-local", &len);
        if (!mac || len != 6 || (mac[0] & 3) != 2) return false;
        memcpy(address, mac, 6);
        return true;'''+s[b:]
assert 'brought_up_on' not in s
f.write_text(s)
