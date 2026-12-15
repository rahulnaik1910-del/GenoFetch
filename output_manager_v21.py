"""Read-only output discovery and inventory for GenoFetch v2.1."""
import os
import re
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

RUN_NAME = re.compile(r'(batch_seq|batch_ann|extract|batch|seq|ann|plot)_([a-z][a-z0-9-]{0,63})_(\d{8}_\d{6}_\d{6})_([0-9a-f]{8})')


def list_runs(root):
    root = Path(root)
    runs = []
    if not root.exists():
        return runs
    for path in root.iterdir():
        match = RUN_NAME.fullmatch(path.name)
        if not match or not path.is_dir() or path.is_symlink():
            continue
        command, genome, stamp, _ = match.groups()
        try:
            created = datetime.strptime(stamp, '%Y%m%d_%H%M%S_%f')
        except ValueError:
            continue
        runs.append((created, command, genome, path))
    return sorted(runs, key=lambda row: (row[0], row[3].name), reverse=True)


def inventory(root):
    root = Path(root)
    counts = Counter()
    size = 0
    directories = 0
    if root.exists():
        directories = sum(p.is_dir() and not p.is_symlink() for p in root.iterdir())
        for folder, dirs, files in os.walk(root, followlinks=False):
            for name in files:
                path = Path(folder) / name
                if path.is_symlink() or not path.is_file():
                    continue
                size += path.stat().st_size
                counts[path.suffix.lower() or '(none)'] += 1
    anchor = root.resolve()
    while not anchor.exists():
        anchor = anchor.parent
    return {'directories': directories, 'files': sum(counts.values()),
            'bytes': size, 'extensions': counts,
            'free_bytes': shutil.disk_usage(anchor).free,
            'runs': len(list_runs(root))}


def show_summary(root):
    data = inventory(root)
    print('===== GENOFETCH OUTPUT SUMMARY =====')
    print('Output directory:', root)
    print('Output directories:', data['directories'])
    print('Recognized CLI run directories:', data['runs'])
    print('Total files:', data['files'])
    print(f"Storage used: {data['bytes'] / 1024**2:.2f} MiB")
    print(f"Available disk: {data['free_bytes'] / 1024**3:.2f} GiB")
    for extension, count in data['extensions'].most_common():
        print(f'{extension}: {count}')
    return 0


def show_list(root, limit=10):
    if type(limit) is not int or limit < 1:
        raise ValueError('Limit must be a positive integer')
    runs = list_runs(root)
    print('===== RECENT GENOFETCH RUNS =====')
    print(f'Showing {min(limit, len(runs))} of {len(runs)} recognized runs')
    for created, command, genome, path in runs[:limit]:
        print(f'{created:%Y-%m-%d %H:%M:%S} | {command} | {genome} | {path.name}')
    print('Run folders may include failed or incomplete results; inspect report.csv.')
    return 0


def show_latest(root, open_folder=False):
    runs = list_runs(root)
    if not runs:
        print('No recognized CLI run directories found.')
        return 0
    path = runs[0][3]
    print('Latest CLI run:', path)
    print('Run success is not implied; inspect report.csv.')
    if open_folder:
        if os.name == 'nt':
            os.startfile(str(path))
        else:
            print('Automatic folder opening is currently supported on Windows only.')
    return 0


if __name__ == '__main__':
    show_summary(Path(__file__).resolve().parent / 'outputs' / 'v21')
