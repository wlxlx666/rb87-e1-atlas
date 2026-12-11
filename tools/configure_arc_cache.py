"""Enable a project-local data cache in the private ARC installation.

ARC 3.8.0 hard-codes ~/.arc-data. This configuration-only patch adds the
ARC_DATA_PATH override; no atomic parameters or numerical routines are changed.
Run in a dedicated virtual environment before compute_transition_parameters.py.
"""
from importlib.metadata import distribution
from pathlib import Path
import sys


def configure():
    if sys.prefix == sys.base_prefix:
        raise RuntimeError('Run this helper in a dedicated virtual environment.')
    dist = distribution('ARC-Alkali-Rydberg-Calculator')
    if dist.version != '3.8.0':
        raise RuntimeError('This cache configuration is for ARC 3.8.0 only.')
    path = Path(dist.locate_file('arc/alkali_atom_functions.py'))
    if not path.is_relative_to(Path(sys.prefix)):
        raise RuntimeError('Refusing to modify an ARC installation outside this virtual environment.')
    source = path.read_text(encoding='utf-8')
    old = 'DPATH = os.path.join(os.path.expanduser("~"), ".arc-data")'
    new = 'DPATH = os.environ.get("ARC_DATA_PATH", os.path.join(os.path.expanduser("~"), ".arc-data"))'
    if new not in source:
        if old not in source:
            raise RuntimeError('Unexpected ARC source: cache configuration was not applied.')
        path.write_text(source.replace(old, new, 1), encoding='utf-8')
    print('ARC_DATA_PATH override enabled in', path)


if __name__ == '__main__':
    configure()
