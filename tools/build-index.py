#!/usr/bin/env python3
"""Builds an APT index for repo.bechou.dev from the packages in its pool/.

Two sources live here: the stable one at the root (https://repo.bechou.dev/) and the beta one in beta/
(https://repo.bechou.dev/beta/), for a small group of testers. Each has its own pool/, Packages (plain, .gz,
.bz2, .xz) and Release. Each package's stanza is its control file as built, plus Filename, Size and digests,
plus the fields in tools/packages-extra.json for that package (Sileo's depiction and icon).
Run it after adding or removing a .deb: python3 tools/build-index.py [beta|alpha]
"""
import bz2, gzip, hashlib, json, lzma, subprocess, sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
EXTRA = json.loads((SITE / 'tools/packages-extra.json').read_text())
# The fields that differ between the sources; Sileo and Zebra name a source by its Origin and Label.
SOURCES = {
    'stable': ('.', {
        'Origin': 'bechou',
        'Label': 'bechou',
        'Suite': 'stable',
        'Description': 'Tweak của bechou cho iPhone đã jailbreak (rootless, roothide và rootful).',
    }),
    'alpha': ('alpha', {
        'Origin': 'bechou alpha',
        'Label': 'bechou alpha',
        'Suite': 'alpha',
        'Description': 'Median alpha cho nhom thu (rootless va roothide).',
    }),
    'beta': ('beta', {
        'Origin': 'bechou beta',
        'Label': 'bechou beta',
        'Suite': 'beta',
        'Description': 'Bản thử tweak của bechou cho một nhóm nhỏ, trước khi lên repo.bechou.dev (rootless và roothide).',
    }),
}
SHARED = {
    'Version': '1.0',
    'Codename': 'ios',
    'Architectures': 'iphoneos-arm iphoneos-arm64 iphoneos-arm64e',
    'Components': 'main',
}


def control(deb):
    text = subprocess.run(['dpkg-deb', '-f', str(deb)], capture_output=True, text=True, check=True).stdout
    fields, last = [], None
    for line in text.splitlines():
        if line.startswith((' ', '\t')) and last is not None:
            fields[-1] = (fields[-1][0], fields[-1][1] + '\n' + line)
        elif ':' in line:
            key, value = line.split(':', 1)
            fields.append((key, value.strip()))
            last = key
    return fields


def stanza(deb):
    data = deb.read_bytes()
    fields = control(deb)
    package = dict(fields)['Package']
    known = {key for key, _ in fields}
    extra = [(key, value) for key, value in EXTRA.get(package, {}).items() if key not in known]
    fields += extra + [
        ('Filename', 'pool/' + deb.name),
        ('Size', str(len(data))),
        ('MD5sum', hashlib.md5(data).hexdigest()),
        ('SHA1', hashlib.sha1(data).hexdigest()),
        ('SHA256', hashlib.sha256(data).hexdigest()),
    ]
    return '\n'.join(f'{key}: {value}' for key, value in fields)


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else 'stable'
    if name not in SOURCES or len(sys.argv) > 2:
        sys.exit('Usage: python3 tools/build-index.py [beta|alpha]')
    folder, fields = SOURCES[name]
    root = (SITE / folder).resolve()
    debs = sorted((root / 'pool').glob('*.deb'))
    if not debs:
        sys.exit(f'No packages in {(root / "pool").relative_to(SITE)}/.')
    packages = ('\n\n'.join(stanza(deb) for deb in debs) + '\n').encode()
    files = {
        'Packages': packages,
        'Packages.gz': gzip.compress(packages, mtime=0),
        'Packages.bz2': bz2.compress(packages),
        'Packages.xz': lzma.compress(packages),
    }
    for file, data in files.items():
        (root / file).write_bytes(data)
    order = ('Origin', 'Label', 'Suite', 'Version', 'Codename', 'Architectures', 'Components', 'Description')
    release = [f'{key}: {({**SHARED, **fields})[key]}' for key in order]
    for title, digest in (('MD5Sum', hashlib.md5), ('SHA1', hashlib.sha1), ('SHA256', hashlib.sha256)):
        release.append(title + ':')
        release += [f' {digest(data).hexdigest()} {len(data)} {file}' for file, data in files.items()]
    (root / 'Release').write_text('\n'.join(release) + '\n')
    print(f'{name}: {len(debs)} package(s): ' + ', '.join(deb.name for deb in debs))


if __name__ == '__main__':
    main()
