"""Set this isolated E3SM checkout's Pathfinder machine capacity to 128 cores."""
from pathlib import Path
import re
import shutil

root = Path('/projects/hpcl-cli185/proj-shared/zdr/experiments/SPRMOSS_PHYS1000_20261112/E3SM-Peatlands-Microbe')
path = root/'cime_config/machines/config_machines.xml'
backup = Path('/projects/hpcl-cli185/proj-shared/zdr/elm-olmt/tests/experiments/SPRMOSS_PHYS512_LOWMOSS_20261112/config_machines.xml.pre_128')
if not backup.exists():
    shutil.copy2(path, backup)
text = path.read_text()
pattern = r'(<machine MACH="pathfinder"[^>]*>)(.*?)(</machine>)'
matches = list(re.finditer(pattern, text, re.S))
assert len(matches) == 1, f'Expected one pathfinder machine block, found {len(matches)}'
match = matches[0]
block = match.group(2)
for tag in ('MAX_TASKS_PER_NODE', 'MAX_MPITASKS_PER_NODE'):
    old = f'<{tag}>84</{tag}>'
    new = f'<{tag}>128</{tag}>'
    assert block.count(old) == 1, f'Expected exactly one {old} in Pathfinder block'
    block = block.replace(old, new)
text = text[:match.start(2)] + block + text[match.end(2):]
path.write_text(text)
print('Updated Pathfinder MAX_TASKS_PER_NODE and MAX_MPITASKS_PER_NODE to 128')
