"""Audit a cached locality and evaluate associations with a spatial holdout.

    docker compose exec app python -m scripts.evaluate_associations --locality-key 301810

Results are exploratory. Inspect all grid sizes; do not select one merely because
it gives the best holdout score. A small/sparse area may not support evaluation.
"""
import argparse
import json

from geo import association, db
from geo.business_categories import CATEGORIES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--locality-key', default='301810')
    parser.add_argument('--target', choices=list(CATEGORIES), default='hairdressers')
    args = parser.parse_args()
    row = db.one('SELECT name_ar, approximate, ST_AsGeoJSON(geom)::json AS geometry '
                 'FROM boundaries WHERE locality_key = %(key)s', {'key': args.locality_key})
    if not row:
        parser.error('Select this locality in the app first to cache its boundary.')
    print(json.dumps({'locality': row['name_ar'], 'approximate_boundary': row['approximate']}, ensure_ascii=False))
    for size in (250, 500, 1000):
        for shift in (0, .5):
            result = association.analyze(row['geometry'], list(CATEGORIES), size, target=args.target, grid_shift=shift,
                                          rule_source='local')   # this audit tests rules mined from the area itself
            summary = {k: result.get(k) for k in ('status', 'cell_count', 'empty_cell_count', 'category_counts', 'snapshot')}
            summary.update(cell_size_m=size, grid_shift=shift,
                           rule_count=len(result.get('rules', [])), candidate_cells=len(result.get('candidates', [])))
            if result.get('cells'):
                summary['holdout'] = association.evaluate_holdout(result['cells'], args.target)
            print(json.dumps(summary, ensure_ascii=False, default=str), flush=True)


if __name__ == '__main__':
    main()
