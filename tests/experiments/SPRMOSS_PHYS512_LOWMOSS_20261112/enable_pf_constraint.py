"""Enable an explicit Pathfinder node-type override without changing OLMT's default."""
from pathlib import Path

path = Path('/projects/hpcl-cli185/proj-shared/zdr/elm-olmt/model_ELM/ensemble.py')
text = path.read_text()
old = '''def add_pathfinder_multinode_constraint(parsed, machine):
    """Pin multi-node Pathfinder jobs to Big Loop nodes to avoid mixed allocations."""
    if str(machine).lower() != 'pathfinder':
        return parsed
    try:
        nodes = int(parsed.get('nodes') or 1)
    except Exception:
        nodes = 1
    if nodes > 1:
        parsed['constraint'] = 'BL'
    return parsed
'''
new = '''def add_pathfinder_multinode_constraint(parsed, machine):
    """Keep multi-node Pathfinder jobs on one node type."""
    if str(machine).lower() != 'pathfinder':
        return parsed
    try:
        nodes = int(parsed.get('nodes') or 1)
    except Exception:
        nodes = 1
    if nodes > 1:
        constraint = os.environ.get('OLMT_PATHFINDER_MULTINODE_CONSTRAINT', 'BL').upper()
        if constraint not in ('BL', 'PF'):
            raise ValueError('OLMT_PATHFINDER_MULTINODE_CONSTRAINT must be BL or PF')
        parsed['constraint'] = constraint
    return parsed
'''
assert text.count(old) == 1, 'Unexpected Pathfinder constraint code; refusing patch'
path.write_text(text.replace(old, new))
print(path)
