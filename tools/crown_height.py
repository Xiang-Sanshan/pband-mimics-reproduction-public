"""Evaluate a fixed-optics crown layer or check the released Fig. 7 comparisons."""
import argparse
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--stand', choices=('stand_025','stand_147','stand_251','stand_464'),
                        help='bundled optical case (default: stand_025)')
    source.add_argument('--case', type=Path, help='another fixed-optics JSON with the same schema')
    parser.add_argument('--height-m', type=float, help='crown thickness in metres (default: reference height)')
    parser.add_argument('--nodes', type=int, choices=(8,16,32), default=16, help='Gauss–Legendre order')
    parser.add_argument('--check', action='store_true', help='check the four stands against Fig. 7 and changed-height finite differences')
    args = parser.parse_args()
    if args.check and (args.stand or args.case or args.height_m is not None or args.nodes != 16):
        parser.error('--check runs all four stands at the documented settings')
    try:
        from analysis.crown_height import PATHS, POLS, forward_jvp, load_case
        if args.check:
            from analysis.crown_height_check import validate
            import json
            print(json.dumps(validate(), indent=2, allow_nan=False))
            return
        case = load_case(args.case or args.stand or 'stand_025')
        height = case.reference_height_m if args.height_m is None else args.height_m
        sigma, per_m, per_eta = forward_jvp(case, height, order=args.nodes)
        writer = csv.writer(sys.stdout, lineterminator='\n')
        writer.writerow(('stand_id','reference_height_m','height_m','path','polarization','sigma0_linear',
                         'd_sigma0_d_height_per_m','d_sigma0_d_eta'))
        for i, path in enumerate(PATHS):
            for j, pol in enumerate(POLS):
                writer.writerow((case.stand_id, case.reference_height_m, height, path, pol,
                                 sigma[i,j], per_m[i,j], per_eta[i,j]))
    except (ArithmeticError, ImportError, KeyError, OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f'Crown-height calculation: {exc}\n')

if __name__ == '__main__':
    main()
