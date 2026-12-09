"""Replot Figure 7 from the six frozen author tables."""
import argparse
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'paper' / 'figures' / 'fig07'))
from contract import DEFAULT_INPUT, OUTPUT_NAMES, load_tables, output_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, default=DEFAULT_INPUT)
    parser.add_argument('--output-dir', '--out', type=Path, default=ROOT / 'outputs' / 'phase2' / 'fig07')
    parser.add_argument('--check-only', action='store_true', help='validate inputs without plotting')
    parser.add_argument('--portable-fonts', action='store_true')
    args = parser.parse_args()
    try:
        tables = load_tables(args.input_dir)
        if not args.check_only:
            output = output_path(args.output_dir)
            for name in OUTPUT_NAMES:
                destination = output / name
                if destination.is_symlink():
                    raise ValueError(f"Render output file must not be a symlink: {destination}")
                output_path(destination)
            os.environ.setdefault('MPLCONFIGDIR', str(ROOT / '.cache' / 'matplotlib'))
            from render import render
            output.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=output, prefix='.fig07-') as staging:
                staging = Path(staging)
                render(staging, *tables, portable_fonts=args.portable_fonts)
                for name in OUTPUT_NAMES:
                    (staging / name).replace(output / name)
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"Figure 7: {exc}\n")
    print('Figure 7 frozen inputs verified' if args.check_only else f"Figure 7 rendered to {args.output_dir}")


if __name__ == '__main__':
    main()

