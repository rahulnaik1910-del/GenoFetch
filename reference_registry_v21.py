"""Standalone local FASTA/GFF3 registration for GenoFetch."""
import argparse
import json
import os
import re
import tempfile
from pathlib import Path
from datetime import datetime, timezone

from genofetch_paths import HOME as ROOT
REGISTRY = ROOT / 'config' / 'cli_references.json'
RESERVED = set()

def load_registry(path=REGISTRY):
    path = Path(path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('Invalid registry structure')
    return data

def validate_reference(fasta, gff=None):
    fasta, gff = Path(fasta).resolve(), Path(gff).resolve() if gff is not None else None
    for path in (fasta, gff):
        if path is not None and not path.is_file():
            raise ValueError(f'File not found: {path}')
    lengths = {}
    current = None
    with fasta.open(encoding='utf-8-sig') as handle:
        for number, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            if line.startswith('>'):
                tokens = line[1:].split()
                if not tokens or tokens[0] in lengths:
                    raise ValueError(f'Empty or duplicate FASTA identifier at line {number}')
                current = tokens[0]
                lengths[current] = 0
            else:
                if current is None or not re.fullmatch(r'[ACGTRYSWKMBDHVNacgtryswkmbdhvn]+', line):
                    raise ValueError(f'Invalid DNA FASTA at line {number}')
                lengths[current] += len(line)
    if not lengths or not all(lengths.values()):
        raise ValueError('FASTA contains no sequences or an empty sequence')
    if gff is None:
        return {"chromosomes": len(lengths), "bases": sum(lengths.values()), "annotation_records": 0, "annotated_chromosomes": 0}
    count = 0
    annotated = set()
    with gff.open(encoding='utf-8-sig') as handle:
        for number, line in enumerate(handle, 1):
            line = line.rstrip('\r\n')
            if line == '##FASTA':
                break
            if not line.strip() or line.startswith('#'):
                continue
            fields = line.split('\t')
            if len(fields) != 9:
                raise ValueError(f'GFF3 line {number}: expected nine columns')
            chrom = fields[0]
            if chrom not in lengths:
                raise ValueError(f'GFF3 line {number}: unknown sequence ID {chrom}')
            try:
                start, end = int(fields[3]), int(fields[4])
            except ValueError:
                raise ValueError(f'GFF3 line {number}: noninteger coordinates') from None
            if not 1 <= start <= end <= lengths[chrom]:
                raise ValueError(f'GFF3 line {number}: coordinates outside reference')
            annotated.add(chrom)
            count += 1
    if not count:
        raise ValueError('No GFF3 feature records found')
    return {'chromosomes': len(lengths), 'bases': sum(lengths.values()), 'annotation_records': count, 'annotated_chromosomes': len(annotated)}

def register(alias, fasta, gff=None, species='', assembly='', registry=REGISTRY):
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,63}', alias):
        raise ValueError('Alias must start with a lowercase letter and contain only lowercase letters, digits or hyphens (maximum 64 characters)')
    registry = Path(registry)
    data = load_registry(registry)
    if alias in RESERVED or alias in data:
        raise ValueError(f'Alias already exists: {alias}')
    stats = validate_reference(fasta, gff)
    entry = {'species': species or alias, 'assembly': assembly, 'fasta': str(Path(fasta).resolve()), 'gff': str(Path(gff).resolve()) if gff is not None else None, 'registered_utc': datetime.now(timezone.utc).isoformat(), **stats}
    data[alias] = entry
    registry.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=registry.parent, delete=False) as handle:
            temp = Path(handle.name)
            json.dump(data, handle, indent=2)
            handle.write('\n')
        os.replace(temp, registry)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()
    return entry

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    p = commands.add_parser('register')
    p.add_argument('alias')
    p.add_argument('--fasta', required=True)
    p.add_argument('--gff')
    p.add_argument('--species', default='')
    p.add_argument('--assembly', default='')
    commands.add_parser('list')
    args = parser.parse_args()
    try:
        result = register(args.alias, args.fasta, args.gff, args.species, args.assembly) if args.command == 'register' else load_registry()
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError) as error:
        print(f'GENOFETCH ERROR: {error}', file=__import__('sys').stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
