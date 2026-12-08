"""Check, redraw or refit Figure 6 from a set of archived CSVs; see FIGURE6.md."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from analysis.figure6_external import run

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',required=True,help='JSON with paths to the six input CSVs')
    p.add_argument('--mode',choices=['validate','replay','refit'],default='replay')
    p.add_argument('--output',default='outputs/fig06_external')
    args=p.parse_args()
    try: report=run(args.config,args.mode,args.output)
    except (ValueError,KeyError,ImportError,OSError) as e:p.exit(2,str(e)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
