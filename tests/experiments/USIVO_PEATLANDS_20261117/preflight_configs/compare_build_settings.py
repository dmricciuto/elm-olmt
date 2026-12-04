from pathlib import Path
from xml.etree import ElementTree as ET
root=Path('/output/e3sm_cases')
sets=[]
for case in sorted(root.glob('USIVO_*_CNAD_20261117_US-Ivo_*_cnp_150ad_150final_1850_2006')):
    path=case/'env_build.xml'
    tree=ET.parse(path)
    entries={e.attrib.get('id'):e.attrib.get('value','') for e in tree.iter('entry')}
    sets.append((case.name,entries))
if not sets:raise SystemExit('no cases')
base_name,base=sets[0]
for name,entries in sets:
    diff={k:(base.get(k),entries.get(k)) for k in set(base)|set(entries) if base.get(k)!=entries.get(k)}
    print(name, 'DIFF',diff)
