"""Identify every missing Fig. 6 role before starting an external replay."""
import json
from pathlib import Path
GUIDE = ('For the archived summary run python -I -S -B review.py. '
         'FIGURE6.md describes access and the six pinned CSVs.')

def check_config(location):
    path = Path(location).resolve()
    if not path.is_file():
        raise ValueError(f'Fig. 6 configuration file is missing: {path.name}. {GUIDE}')
    config = json.loads(path.read_text(encoding='utf-8-sig'))
    records = config['configurations']
    missing = []
    for scenario in ('partial', 'structure_mass'):
        for role in ('points', 'curves', 'summaries'):
            source = path.parent / records[scenario][role]['path']
            if not source.is_file():
                missing.append(f'{scenario}/{role} ({source.name})')
    if missing:
        raise ValueError('Missing Fig. 6 external inputs: ' + ', '.join(missing) + '. ' + GUIDE)
