from pathlib import Path
import sys,re
from lmi import install, FILES
rel='bsd/dev/hakios.buttons.c'
install(rel,FILES[rel])
f=Path(sys.argv[1])/'bsd/dev/hakios.battery.c'
s=f.read_text()
aliases=['SYSCTL_NODE(_kern, OID_AUTO, redwood, CTLFLAG_RD | CTLFLAG_LOCKED, 0, "Legacy battery readings");']
for key in ['soc','charging','present','charger_present','voltage_mv','current_ma','temperature_c']:
    entry,=re.findall(r'SYSCTL_INT\(_kern_hakios, OID_AUTO, battery_'+key+r', CTLFLAG_RD \| CTLFLAG_LOCKED,\s*&\w+, 0, "[^"]*"\);',s)
    aliases.append(entry.replace('_kern_hakios','_kern_redwood'))
f.write_text(s+'\n'+'\n'.join(aliases)+'\n')
