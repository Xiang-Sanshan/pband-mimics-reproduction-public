"""Rebuild own Fig1/A1 drawings and analyze/replot archived E07 responses."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'analysis'))
from supplement import analyze,require,sha
from release_contract import paths, current_version
from reproduce import output,guard,supplement_receipt,supplement_paths


def run(script,folder,*options):
    subprocess.run([sys.executable,'-B',str(script),'--out',str(folder),*options],cwd=ROOT,check=True)


def verify_rays(path,meta):
    rays=json.loads(path.read_text(encoding='utf-8'))
    require(set(rays)=={'DC','DG','CG','GC','TG','GT','GCG'} and all(r['antiparallel'] for r in rays.values()),'Fig1 seven-path geometry contract failed')
    if 'ray_geometry_sha256' in meta:
        require(sha(path)==meta['ray_geometry_sha256'],'Fig1 exact ray geometry differs')

def verify_composition(before,after,box):
    from PIL import ImageChops
    outside=ImageChops.difference(before,after)
    outside.paste((0,0,0),box)
    require(outside.getbbox() is None,'Fig1 composition modified pixels outside allowed region')


def figure1(folder,meta,raster):
    for name in ('Figure_1.svg','Figure_1.png','Figure_1.pdf','ray_geometry_verification.json'):
        guard(folder/name,file=True)
    folder.mkdir(parents=True,exist_ok=True)
    run(ROOT/meta.get('renderer','paper/figures/fig01/render.py'),folder)
    svg=folder/'Figure_1.svg'
    require(sha(svg)==meta['reference_svg_sha256'],'Fig1 source SVG differs from active release reference')
    verify_rays(folder/'ray_geometry_verification.json',meta)
    result={'svg_matches_release_source':True,'release_version':current_version(),'svg_sha256':sha(svg),'seven_paths':7,'raster_execution':'NOT_RUN'}
    if raster:
        from PIL import Image
        import pypdfium2 as pdfium
        base=ROOT/'paper/figures/fig01/base_v4.png'
        require(sha(base)==meta['base_sha256'],'Fig1 own base bitmap checksum mismatch')
        browser=shutil.which('msedge') or shutil.which('chromium') or str(
            Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe')
        require(Path(browser).is_file(),'Chromium/Edge executable is an external export dependency')
        pdf=folder/'Figure_1.pdf'
        # Separate profile: never use the user's signed-in browser or accounts.
        with tempfile.TemporaryDirectory(prefix='pband-svg-',ignore_cleanup_errors=True) as tmp:
            work=Path(tmp);page=work/'figure.html'
            page.write_text('<meta charset="utf-8"><style>@page{size:146.5mm 76.3893mm;margin:0}html,body{margin:0}svg{display:block}</style>'+svg.read_text(encoding='utf-8'),encoding='utf-8')
            pdf.unlink(missing_ok=True)
            subprocess.run([browser,'--headless','--disable-gpu','--no-first-run','--disable-extensions',
                            '--no-pdf-header-footer','--user-data-dir='+str(work/'profile'),
                            '--print-to-pdf='+str(pdf),page.as_uri()],check=True,timeout=100,
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            # Chromium may return while its print subprocess is still finishing.
            for _ in range(100):
                if pdf.is_file() and pdf.read_bytes().rstrip().endswith(b'%%EOF'): break
                time.sleep(.2)
            require(pdf.is_file() and pdf.read_bytes().rstrip().endswith(b'%%EOF'),'Incomplete Chromium PDF export')
            with Image.open(base) as image: composed=image.convert('RGB')
            doc=pdfium.PdfDocument(str(pdf))
            require(len(doc)==1,'Expected one SVG export page')
            pageim=doc[0].render(scale=composed.width/(146.5*72/25.4)).to_pil().convert('RGB')
            box=tuple(round(v*composed.width/1120) for v in meta.get('composition_box_svg',(674,199,1092,299)))
            before=composed.copy()
            composed.paste(pageim.crop(box),box)
            verify_composition(before,composed,box)
            composed.save(folder/'Figure_1.png',dpi=(600,600));doc.close()
        result.update(raster_execution='ORIGINAL_PIXEL_COMPOSITION',png_sha256=sha(folder/'Figure_1.png'),
                      png_byte_identical=sha(folder/'Figure_1.png')==meta['reference_png_sha256'],composition_box_pixels=list(box),unchanged_outside_composition=True)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target',choices=('check','figure1','appendix','all'))
    parser.add_argument('--out',default='outputs/phase5/supplement')
    parser.add_argument('--pairs',type=Path,help='Alternative E07 paired table; must match pinned source')
    parser.add_argument('--refit',action='store_true',help='Refit B1 LOWESS with optional statsmodels environment')
    parser.add_argument('--raster-figure1',action='store_true',help='Original Edge/PDFium pixel-composition export')
    parser.add_argument('--portable-fonts', action='store_true', help='Draw the appendix figures with bundled fonts')
    args=parser.parse_args()
    try:
        require(not args.portable_fonts or args.target in ('appendix','all'), '--portable-fonts belongs to appendix/all')
        require(not args.refit or args.target in ('appendix','all'),'--refit belongs to appendix/all')
        require(not args.raster_figure1 or args.target in ('figure1','all'),'--raster-figure1 belongs to figure1/all')
        base=output(args.out)
        meta=json.loads(paths()[2].read_text(encoding='utf-8'))
        if args.target=='check':
            result={'appendixB':analyze(args.pairs)}
            with tempfile.TemporaryDirectory(dir=base,prefix='.contract-') as tmp:
                result['figure1']=figure1(Path(tmp)/'fig01',meta['figure1'],False)
            print(json.dumps(result,indent=2));return
        jobs=[]
        if args.target in ('check','figure1','all'):
            jobs.append((base/'fig01',['Figure_1.svg','Figure_1.png','Figure_1.pdf','ray_geometry_verification.json']))
        if args.target in ('appendix','all'):
            jobs.append((base/'appendix',[f'Figure_{n}.{e}' for n in ('A1','B1') for e in ('png','pdf','svg')]+['Table_B1.csv']))
        for folder,names in jobs:
            guard(folder)
            for name in names:guard(folder/name,file=True)
        receipt=base/supplement_receipt(args.target,args.refit,args.raster_figure1)
        guard(receipt,file=True)
        result={}
        # Validate all E07 input before exporting any selected appendix figure.
        if args.target in ('check','appendix','all'):result['appendixB']=analyze(args.pairs,args.refit)
        if args.target in ('check','figure1','all'):result['figure1']=figure1(base/'fig01',meta['figure1'],args.raster_figure1)
        if args.target in ('appendix','all'):
            folder=base/'appendix';folder.mkdir(exist_ok=True)
            os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
            font_flags = ['--portable-fonts'] if args.portable_fonts else []
            for name in ('a1','b1'):
                run(ROOT/f'paper/figures/appendix/render_{name}.py',folder,*font_flags)
            # Geometry/data checks ignore unstable SVG IDs and PDF timestamps.
            spec=importlib.util.spec_from_file_location('svg_verifier',ROOT/'tools/verify_fig07.py')
            verifier=importlib.util.module_from_spec(spec);spec.loader.exec_module(verifier)
            import csv
            with (folder/'Table_B1.csv').open('w',encoding='utf-8',newline='') as f:
                rows=result['appendixB']['tableB1'];w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
            result['appendix_render']={}
            for n in ('A1','B1'):
                actual=verifier.svg_summary(folder/f'Figure_{n}.svg')
                reference = meta['appendix']['reference_svg_summary'][n]
                if args.portable_fonts:
                    verifier.verify_portable_panels(actual, reference)
                else:
                    require(actual == reference, f'Appendix {n} geometry/labels differ')
                result['appendix_render'][n]={'render_mode':'portable_fonts' if args.portable_fonts else 'strict_layout',
                                              'svg_geometry_matches':actual == reference,'png_sha256':sha(folder/f'Figure_{n}.png'),
                                              'png_byte_identical':sha(folder/f'Figure_{n}.png')==meta['appendix']['reference_png_sha256'][n]}
        receipt.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(result,indent=2))
    except (OSError,ValueError,KeyError,ImportError,subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
        parser.exit(1,f'Supplement reproduction failed: {exc}\n')


if __name__=='__main__':main()
