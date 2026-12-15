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
f=Path('wifi/lx/src/lx_80211.c')
s=f.read_text()
a=s.index('for (unsigned i = 0; radio != NULL && i < radio->heard_count;',s.index('boundary_heard('))
b=s.index('bzero(&bss,',a)
s=s[:a]+'''unsigned char order[HEARD_MOST];
    if (radio == NULL) return;
    lx_os_lock();
    unsigned count = radio->heard_count;
    for (unsigned i = 0; i < count; ++i) {
        unsigned j = i;
        while (j && radio->heard[order[j-1]].signal < radio->heard[i].signal) {
            order[j] = order[j-1];
            --j;
        }
        order[j] = (unsigned char)i;
    }
    lx_os_unlock();
    for (unsigned i = 0; i < count; ++i) {
        lx_os_lock();
        if (order[i] >= radio->heard_count) {
            lx_os_unlock();
            continue;
        }
        const struct lx_heard *network = &radio->heard[order[i]];
        '''+s[b:]
assert '#define HEARD_MOST' in s
a='radio->answer = ANSWER_NONE;'
assert s.count(a)>=2
s=s.replace(a,'radio->answer_status = 0; '+a)
def once(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
once('uint8_t want[32], want_length;', 'uint8_t want_bssid[6]; bool target_fixed; uint8_t want[32], want_length;')
a='length - 36 <= ELEMENTS_MOST && radio->sta == NULL'
once(a,a+''' && !radio->target_fixed &&
        (is_zero_ether_addr(radio->want_bssid) || memcmp(radio->want_bssid, frame + 16, ETH_ALEN) == 0)''')
a='memcpy(radio->want, name, name_length);'
once(a,'lx_os_lock();\n    '+a)
a='bzero(target, sizeof(*target));'
once(a,a+'''
    memcpy(radio->want_bssid, what->bssid, ETH_ALEN);
    radio->target_fixed = false;
    lx_os_unlock();''')
a=s.index('for (unsigned attempt = 0; attempt < 3 && !target->found;')
b=s.index('if (!target->found)',a)
s=s[:a]+'''lx_os_lock();
    for (unsigned attempt = 0; attempt < 3 && !target->found; attempt++) {
        lx_os_unlock();
        station_scan(radio, name, name_length, false, NULL);
        lx_os_lock();
    }
    radio->target_fixed = true;
    lx_os_unlock();
    '''+s[b:]
a='obstacle = what->security == HAKIOS_STA_OPEN'
once(a,'''lx_tell("lx: ranked scan, pinned=%u selected=%d dBm\\n", (unsigned)!is_zero_ether_addr(what->bssid), (int)target->signal);
    '''+a)
f.write_text(s)
f=d/'hakios.lx.c'
s=f.read_text()
once('if (strcmp(name, "wifi_ba") == 0 || strcmp(name, "wifi_wide") == 0) return 1;', '''if (strcmp(name, "wifi_ba") == 0) return 1;
        if (strcmp(name, "wifi_wide") == 0) return 0;''')
f.write_text(s)
f=Path('wifi/lx/src/lx_bus.c')
s=f.read_text()
once('if (bus.again != 0) {','''if (bus.said >= SAID_FIRST) {
        bus.again = 0;
        return;
    }
    if (bus.again != 0) {''')
f.write_text(s)
f=Path('wifi/lx/src/lx_80211.c')
s=f.read_text()
once('lx: ranked scan, pinned=', 'lx: 20MHz ranked scan, pinned=')
f.write_text(s)
