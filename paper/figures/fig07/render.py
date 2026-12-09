"""Render the six representative numerical checks directly from frozen plot records."""
import os
from dataclasses import replace

import numpy as np

from contract import AGBS, POLS, STANDS, STRUCT

def extra_axes(fig,axs,c,w,pan,dot,POLS):
 ax=axs[2,0]; pan(ax,'Crown thickness by pathway','e')
 paths=('DC','TG','GT')
 for r in c:
  x=paths.index(r['pathway'])+.13*(POLS.index(r['pol'])-1)+.051*(STANDS.index(r['stand'])-1.5)
  dot(ax,x,float(r['normalized_abs_err_native']),r['pol'])
 ax.set_yscale('log')
 ax.set(xlim=(-.44,2.44),ylim=(8e-9,2e-5),ylabel='|AD − Native FD| / path scale')
 ax.set_xticks(range(3),paths)
 ax=axs[2,1];pan(ax,'Soil and branch water by pathway','f')
 comb=[(v,p) for v in ('soil','branch') for p in paths]
 ax.set_yscale('log')
 vals=[float(r['error_over_tolerance']) for r in w if not r['zero_dependency']]
 ymin=10**(np.floor(np.log10(min(vals)))-.75); ymax=10**(np.ceil(np.log10(max(vals)))+.62)
 ax.set(xlim=(-.45,5.45),ylim=(ymin,ymax),ylabel='|AD − MP reference| / tolerance')
 for r in w:
  if r['zero_dependency']:continue
  x=comb.index((r['parameter'],r['pathway']))+.102*(POLS.index(r['pol'])-1)+.042*(STANDS.index(r['stand'])-1.5)
  dot(ax,x,float(r['error_over_tolerance']),r['pol'])
 ax.set_xticks(range(6),list(paths)*2)
 ax.axvline(2.5,color='.79',lw=.8,zorder=1)
 ax.text(0,.32,'Exact\nzero',transform=ax.get_xaxis_transform(),color='.31',ha='center',fontsize=14)
 ax.text(1,-.19,'Soil',transform=ax.get_xaxis_transform(),ha='center',fontsize=15,weight='semibold')
 ax.text(4,-.19,'Branches 1–4 jointly',transform=ax.get_xaxis_transform(),ha='center',fontsize=15,weight='semibold')



def register_math_font():
    """Register an externally supplied standalone Cambria Math face."""
    from matplotlib import font_manager
    from matplotlib.ft2font import FT2Font

    font_path = os.environ.get("CAMBRIA_MATH_FONT")
    if not font_path:
        font_path = font_manager.findfont("Cambria Math", fallback_to_default=False)
    if FT2Font(font_path).family_name != "Cambria Math":
        raise ValueError("Set CAMBRIA_MATH_FONT to a licensed standalone Cambria Math face.")
    manager = font_manager.fontManager
    manager.addfont(font_path)
    entry = manager.ttflist[-1]
    if entry.name != "Cambria Math":
        manager.ttflist[-1] = replace(entry, name="Cambria Math")
        manager._findfont_cached.cache_clear()
    font_manager.findfont("Times New Roman", fallback_to_default=False)

def render(out,struct,water,mixed,step,cpath,wpath, *, portable_fonts=False):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    if portable_fonts:
        fonts = {'font.family':'STIXGeneral', 'mathtext.fontset':'stix'}
    else:
        register_math_font()
        fonts = {'font.family':'Times New Roman', 'mathtext.fontset':'custom', 'mathtext.rm':'Cambria Math',
                 'mathtext.it':'Cambria Math:italic', 'mathtext.bf':'Cambria Math:bold'}
    plt.rcParams.update({**fonts, 'font.size':15, 'axes.labelsize':16, 'legend.fontsize':16, 'xtick.labelsize':15, 'ytick.labelsize':15,'axes.spines.top':False,'axes.spines.right':False,
                          'pdf.fonttype':42,'svg.fonttype':'none','axes.linewidth':.77})
    col={'HH':'#0072B2','HV':'#D55E00','VV':'#009E73'}
    mk={'HH':'o','HV':'s','VV':'^'}
    fig,axs=plt.subplots(3,2,figsize=(12.5,12.85))
    fig.subplots_adjust(left=.099,right=.974,bottom=.077,top=.928,wspace=.31,hspace=.52)
    keys=[Line2D([],[],marker=mk[q],linestyle='none',color=col[q],label=q,markersize=7) for q in POLS]
    key=fig.legend(handles=keys,ncol=3,loc='upper center',bbox_to_anchor=(.5,.989),frameon=False,columnspacing=2.)
    def panel(ax,title,n):
        ax.set_title(f'({n}) {title}',loc='left',fontsize=18,weight='bold',pad=10)
        ax.grid(axis='y',which='major',color='.9',lw=.7,zorder=0)
    def dot(ax,x,y,p):
        ax.scatter(x,y,color=col[p],marker=mk[p],s=36,alpha=.83,edgecolors='white',linewidth=.3,zorder=3)
    def posit(v):return max(float(v),1e-18)
    ax=axs[0,0];panel(ax,'Structure: first derivatives','a')
    for r in struct:
        x=list(STRUCT).index(r['parameter'])+(.10*(POLS.index(r['pol'])-1))+.041*(STANDS.index(r['stand'])-1.5)
        dot(ax,x,posit(r['normalized_abs_error']),r['pol'])
    ax.set_yscale('log'); ax.set(xlim=(-.48,6.48),ylim=(1e-8,1),ylabel='|AD − Native FD| / scale')
    ax.set_xticks(range(len(STRUCT)),STRUCT.values(),fontsize=14)
    ax=axs[0,1];panel(ax,'Water: first derivatives','b')
    cs=('soil','trunk','branch')
    for r in water:
        x=cs.index(r['parameter'])+(.13*(POLS.index(r['pol'])-1))+.052*(STANDS.index(r['stand'])-1.5)
        dot(ax,x,posit(r['normalized_abs_error']),r['pol'])
    ax.set_yscale('log');ax.set(xlim=(-.45,2.45),ylim=(1e-11,1e-6),ylabel='|AD − MP reference| / tolerance')
    ax.set_xticks(range(3),['Soil','Trunk','Branches 1–4\n jointly'])
    ax=axs[1,0];panel(ax,'Diameter × density','c')
    for r in mixed:
        x=r['target_agb']+6*(POLS.index(r['pol'])-1)
        dot(ax,x,posit(r['normalized_abs_error']),r['pol'])
    ax.set_yscale('log');ax.set(xlim=(68,432),ylim=(1e-11,1e-6),ylabel='|AD − MP reference| / tolerance',
                                xlabel=r'Target AGB (Mg ha$^{-1}$)')
    ax.set_xticks(AGBS)
    ax=axs[1,1];panel(ax,'Four-corner step refinement','d')
    for q in POLS:
        rz=sorted((z for z in step if z['target_agb']==200 and z['pol']==q),key=lambda r:r['eta_step'])
        h=[z['eta_step'] for z in rz]; e=[posit(z['abs_error']) for z in rz]
        ax.loglog(h,e,marker=mk[q],color=col[q],lw=1.6,ms=6)
    h=np.array([7.8125e-5,6.25e-4]); ax.loglog(h,5e-7*(h/h[-1])**2,ls='--',color='.37',lw=1.15,label=r'$r^2$ guide')
    ax.set(xlabel=r'Relative half-step $r$ ($10^{-4}$)',ylabel='|four-corner FD − MP reference|')
    ax.set_xticks([7.8125e-5,1.5625e-4,3.125e-4,6.25e-4],['0.781','1.56','3.13','6.25'],fontsize=14)
    from matplotlib.ticker import NullLocator, NullFormatter
    ax.xaxis.set_minor_locator(NullLocator()); ax.xaxis.set_minor_formatter(NullFormatter())
    ax.legend(loc='upper left',frameon=False,fontsize=14)
    extra_axes(fig,axs,cpath,wpath,panel,dot,POLS)
    fig.set_dpi(110); fig.canvas.draw()
    from matplotlib.text import Text
    rend=fig.canvas.get_renderer()
    tick_labels={l for a in axs.flat for axis in (a.xaxis,a.yaxis) for tick in (*axis.get_major_ticks(),*axis.get_minor_ticks()) for l in (tick.label1,tick.label2)}
    for art in fig.findobj(Text):
        if art.get_visible() and art.get_text() and art not in tick_labels:
            box=art.get_window_extent(rend)
            if not (box.x0 >= 0 and box.y0 >= 0 and box.x1 <= fig.bbox.x1 and box.y1 <= fig.bbox.y1):
                raise ValueError(f"Figure 7 text outside canvas: {art.get_text()!r}")
    panels = list(axs.flat)
    for index, (axis, table, value) in enumerate(zip(
        panels, (struct, water, mixed, step, cpath, wpath),
        ('normalized_abs_error', 'normalized_abs_error', 'normalized_abs_error',
         'abs_error', 'normalized_abs_err_native', 'error_over_tolerance'), strict=True,
    )):
        if index == 3:
            for pol, line in zip(POLS, axis.lines[:3], strict=True):
                points = sorted((r['eta_step'], posit(r[value])) for r in table
                                if r['target_agb'] == 200 and r['pol'] == pol)
                if list(zip(line.get_xdata(), line.get_ydata())) != points:
                    raise ValueError(f"Panel d line differs from frozen data for {pol}")
            continue
        actual = [artist.get_offsets()[0, 1] for artist in axis.collections]
        expected = [posit(r[value]) if index < 3 else float(r[value])
                    for r in table if not r.get('zero_dependency')]
        if actual != expected:
            raise ValueError(f"Panel {chr(97 + index)} markers differ from frozen data")
    for ext in ('png','pdf','svg'):
        fig.savefig(out/f'Figure_7.{ext}',dpi=600)
    plt.close(fig)


