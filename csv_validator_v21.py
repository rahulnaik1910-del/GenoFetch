"""Shared structural CSV validation for GenoFetch."""
import csv
from pathlib import Path

MAX_BATCH_QUERIES = 100


def read_query_csv(filename):
    path = Path(filename).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Query file not found: {path}")
    queries = []
    with path.open(encoding='utf-8-sig', newline='') as handle:
        reader = csv.reader(handle, strict=True)
        try:
            header = next(reader, [])
            if len(header) != len(set(header)):
                raise ValueError('CSV contains duplicate column headers.')
            if not {'chromosome', 'start', 'end'}.issubset(header):
                raise ValueError('CSV must contain chromosome, start and end columns.')
            for values in reader:
                if not values:
                    continue
                if len(values) != len(header):
                    raise ValueError(f'CSV line {reader.line_num}: expected {len(header)} fields, got {len(values)}.')
                if len(queries) >= MAX_BATCH_QUERIES:
                    raise ValueError(f'Batch limit exceeded: maximum {MAX_BATCH_QUERIES} queries allowed per batch.')
                row = dict(zip(header, values))
                queries.append({'query_id': row.get('query_id') or str(len(queries)+1),
                                'chromosome': row['chromosome'], 'start': row['start'], 'end': row['end']})
        except csv.Error as error:
            raise ValueError(f'Malformed CSV near line {reader.line_num}: {error}') from error
    if not queries:
        raise ValueError('Query CSV contains no data rows.')
    return queries
