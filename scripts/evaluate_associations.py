"""Audit a cached locality and evaluate associations with a spatial holdout (rules mined from the area itself).

    docker compose exec app python -m scripts.evaluate_associations --locality-key 301810

Each business is an IDW basket (geo/association.py). Rules from the western 70 % of the businesses are tested on
the east, with a gap of two radii between them. Results are exploratory: inspect every radius; do not select one
merely because it gives the best holdout score. A small/sparse area may not support evaluation.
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
    for radius in association.RADII:
        result = association.analyze(row['geometry'], list(CATEGORIES), radius, rule_source='local')
        summary = {k: result.get(k) for k in ('status', 'basket_count', 'category_counts', 'snapshot')}
        summary.update(radius_m=radius, rule_count=len(result.get('rules', [])))
        if result.get('points'):
            summary['holdout'] = association.evaluate_holdout(result['points'], args.target, radius)
        print(json.dumps(summary, ensure_ascii=False, default=str), flush=True)


if __name__ == '__main__':
    main()
