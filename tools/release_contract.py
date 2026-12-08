"""Select versioned reader contracts; historical files remain addressable."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PATHS={
 'final_2.1':('docs/validation/final21_contract.json','docs/figures/manifest.json','paper/figures/supplement_provenance.json'),
 'final_3.2':('docs/validation/final32_contract.json','docs/figures/manifest_final30.json','paper/figures/supplement_provenance_final30.json'),
 'final_3.0':('docs/validation/final30_contract.json','docs/figures/manifest_final30.json','paper/figures/supplement_provenance_final30.json'),
}
def current_version():
    version=(ROOT/'VERSION').read_text().strip()
    if version not in PATHS:raise ValueError('Unsupported release VERSION: '+version)
    return version
def paths(version=None):
    version=version or current_version()
    if version not in PATHS:raise ValueError('Unsupported release VERSION: '+version)
    return tuple(ROOT/p for p in PATHS[version])
def load_contract(version=None):
    version=version or current_version();meta=json.loads(paths(version)[0].read_text(encoding='utf-8'))
    if meta['version']!=version:raise ValueError('VERSION and release contract disagree')
    return meta
