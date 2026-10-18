"""Copy the installed dependency notices into a redistributable folder."""
from importlib.metadata import distribution, version
import json
from pathlib import Path
import shutil
import sys

destination = Path(sys.argv[1]).resolve()
destination.mkdir(parents=True, exist_ok=True)
licenses = destination / 'licenses'
licenses.mkdir(exist_ok=True)
versions = {}
for name in ('PyQt6', 'PyQt6-Qt6', 'PyQt6_sip', 'psutil', 'pyinstaller'):
    package = distribution(name)
    license_file = next(f for f in package.files if 'license' in str(f).lower() or 'copying' in str(f).lower())
    shutil.copy2(package.locate_file(license_file), licenses / (name + '.txt'))
    versions[name] = version(name)
python_license = Path(sys.base_prefix) / 'LICENSE.txt'
if python_license.is_file():
    shutil.copy2(python_license, licenses / 'Python.txt')
versions['Python'] = sys.version.split()[0]
(licenses / 'versions.json').write_text(json.dumps(versions, indent=2) + '\n', encoding='utf-8')
root = Path(__file__).resolve().parent
for name in ('LICENSE', 'NOTICE', 'THIRD_PARTY_NOTICES.md', 'README.md', 'VERSION', 'Start.cmd'):
    if (root / name).resolve() != (destination / name).resolve():
        shutil.copy2(root / name, destination / name)
