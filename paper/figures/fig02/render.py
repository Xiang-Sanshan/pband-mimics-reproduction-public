"""Draw Fig. 2 from the exact three published plotting tables, without fitting."""
from pathlib import Path
import argparse, csv, hashlib
import numpy as np

SOURCE = Path(__file__).resolve().parent
STEM = "fig02_common_reference_20261123_v2"
POLS = ("HH","HV","VV")
PATHS = ("DC","DG","CG","GC","GCG","TG","GT")
CHANNELS = (*PATHS,"Total")
COLORS = ("#0072B2","#999999","#E69F00","#CC79A7","#56B4E9","#D55E00","#009E73","#303942")
TOP = (COLORS[0],COLORS[5],COLORS[6])
INPUT_HASHES = {'figure02_total_native_points_lowess.csv': '1adb15ffc20c8fede2f4110af71b375612faec69c57db3b976ad7013dce1f350', 'data/lhs_15bin_medians.csv': 'de4279a6274d23822a8fc413a3f94d088f60c90e4b3e43ff78b72abcbc07b381', 'fitted_pathway_changes_300_to_430.csv': '828e3270816613c79efe31e73b37f571c79a5b64aa7559a1c78e1ce6004ea8dd'}

def graph(out,x,db,fitted,bins,changes, *, portable_fonts=False):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt, font_manager
    from matplotlib.text import Text
    from matplotlib.ticker import MaxNLocator
    family = 'STIXGeneral' if portable_fonts else 'Times New Roman'
    font_manager.findfont(family, fallback_to_default=False)
    plt.rcParams.update({'font.family':family,'font.size':10.0,
                         'axes.labelsize':11.,'axes.titlesize':12.,'legend.fontsize':10.6,
                         'xtick.labelsize':10.0,'ytick.labelsize':10.0,'mathtext.fontset':'stix',
                         'svg.fonttype':'none','pdf.fonttype':42,'axes.linewidth':.65})
    fig,axs=plt.subplots(3,3,figsize=(180/25.4,154/25.4),gridspec_kw={'height_ratios':[1.04,.91,.96]})
    fig.subplots_adjust(left=.115,right=.985,bottom=.074,top=.893,wspace=.32,hspace=.64)
    for j,pol in enumerate(POLS):
        a,b,c=axs[:,j]
        a.set_title(f'({chr(97+j)}) {pol}',loc='left',weight='bold',pad=5)
        b.set_title(f'({chr(100+j)}) {pol}',loc='left',weight='bold',pad=5)
        c.set_title(f'({chr(103+j)}) {pol}',loc='left',weight='bold',pad=5)
        dots=a.scatter(x,db[j],s=6.6,color='#777f85',alpha=.29,linewidths=0,zorder=2)
        line,=a.plot(x,fitted[j],c=TOP[j],lw=1.5,zorder=3)
        np.testing.assert_array_equal(dots.get_offsets(),np.column_stack((x,db[j])))
        np.testing.assert_array_equal(line.get_ydata(),fitted[j])
        a.set_ylim(db[j].min()-.55,db[j].max()+.55)
        a.yaxis.set_major_locator(MaxNLocator(5,integer=True))
        for i,path in enumerate(PATHS):
            q=[bins[pol,path,k] for k in range(15)]
            xb=[float(r['AGB_Mg_ha']) for r in q]; yb=[float(r['fraction_pct']) for r in q]
            ln,=b.plot(xb,yb,color=COLORS[i],lw=1.28,ls='--' if path=='GT' else '-',label=path)
            np.testing.assert_array_equal(ln.get_xdata(),xb)
            np.testing.assert_array_equal(ln.get_ydata(),yb)
        b.set_ylim(0,100); b.set_yticks([0,25,50,75,100])
        for ax in (a,b):
            ax.set(xlim=(40,480),xticks=[100,200,300,400])
        a.tick_params(axis='x',labelbottom=False)
        b.set_xlabel(r'AGB (Mg ha$^{-1}$)',labelpad=1.5)
        bars=c.bar(np.arange(8),changes[j]*1000,width=.72,color=COLORS,zorder=3)
        assert [p.get_height() for p in bars]==list(changes[j]*1000)
        c.axhline(0,c='#555f69',lw=.73,zorder=2)
        c.axvline(6.50,c='#aeb6bd',ls=':',lw=.7)
        c.set(xlim=(-.55,7.55),ylim=(-18.7,24.1),yticks=[-15,-10,-5,0,5,10,15,20],
              xticks=np.arange(8),xticklabels=CHANNELS)
        c.tick_params(axis='x',labelsize=10.,length=0,pad=4)
        for tick in c.get_xticklabels():tick.set_rotation(90);tick.set_ha('right');tick.set_rotation_mode('anchor')
        c.get_xticklabels()[-1].set_weight('bold')
        for ax in (a,b,c):
            ax.spines[['top','right']].set_visible(False);ax.set_axisbelow(True)
            ax.grid(axis='y',c='#e5e8eb',lw=.55)
            ax.tick_params(direction='out',length=2.7,width=.6)
    axs[0,0].set_ylabel(r'Total $\sigma^0$ (dB)')
    axs[1,0].set_ylabel('Pathway fraction (%)')
    axs[2,0].set_ylabel(r'$\Delta\sigma^0$ ($10^{-3}$)')
    fig.legend(*axs[1,0].get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.54,.99),
               ncol=7,frameon=False,columnspacing=1.05,handlelength=1.55,handletextpad=.5)
    fig.canvas.draw()
    ren=fig.canvas.get_renderer(); bb=fig.bbox
    for t in fig.findobj(Text):
        if t.get_visible() and t.get_text():
            d=t.get_window_extent(ren)
            assert (-1<=d.x0<=d.x1<=bb.x1+1 and -1<=d.y0<=d.y1<=bb.y1+1),t.get_text()
    # Test that all x labels in the fitted-contrast panels are spatially separated.
    for c in axs[2]:
        bs=[t.get_window_extent(ren) for t in c.get_xticklabels()]
        assert not any(q.overlaps(p) for q,p in zip(bs,bs[1:]))
    for ext in ('png','pdf','svg'):
        fig.savefig(out/f'{STEM}.{ext}',dpi=600,facecolor='white')
    plt.close(fig)

def rows(name):
    path = SOURCE / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != INPUT_HASHES[name]:
        raise ValueError(f"Unexpected frozen-table hash: {path}")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def main(out, *, portable_fonts=False):
    points = rows("figure02_total_native_points_lowess.csv")
    assert len(points) == 500
    x = np.array([float(r["AGB_Mg_ha"]) for r in points])
    db = np.array([[float(r[p+"_native_total_db"]) for r in points] for p in POLS])
    fit = np.array([[float(r[p+"_lowess_db"]) for r in points] for p in POLS])
    bins = {(r["polarization"], r["pathway"], int(r["bin"])): r
            for r in rows("data/lhs_15bin_medians.csv")}
    assert len(bins) == 315
    deltas = {(r["polarization"],r["pathway"]): float(r["delta_linear"])
              for r in rows("fitted_pathway_changes_300_to_430.csv") if r["plotted"]=="1"}
    assert len(deltas) == 24
    change = np.array([[deltas[p,k] for k in CHANNELS] for p in POLS])
    out.mkdir(exist_ok=True, parents=True)
    graph(out, x, db, fit, bins, change, portable_fonts=portable_fonts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--portable-fonts", action="store_true")
    args = parser.parse_args()
    main(args.out, portable_fonts=args.portable_fonts)
