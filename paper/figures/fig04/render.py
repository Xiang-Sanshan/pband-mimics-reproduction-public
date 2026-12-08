"""Author final_1.3 Figure 4 layout; archived responses only."""
import os
from pathlib import Path
from dataclasses import replace
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ft2font import FT2Font
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator


def render(rows, OUT, *, portable_fonts=False):
    fields = ('native_total_db', 'E_D', 'E_N', 'M_DN')
    if portable_fonts:
        fonts = {'font.family':'DejaVu Serif', 'mathtext.fontset':'dejavuserif'}
    else:
        font_manager.findfont('Times New Roman', fallback_to_default=False)
        font = os.environ.get('CAMBRIA_MATH_FONT') or font_manager.findfont('Cambria Math', fallback_to_default=False)
        if FT2Font(font).family_name != 'Cambria Math':
            raise ValueError('CAMBRIA_MATH_FONT must identify a licensed Cambria Math face')
        font_manager.fontManager.addfont(str(font))
        font_manager.fontManager.ttflist[-1] = replace(font_manager.fontManager.ttflist[-1], name='Cambria Math Review')
        font_manager.fontManager._findfont_cached.cache_clear()
        fonts = {'font.family':'Times New Roman', 'mathtext.fontset':'custom',
                 'mathtext.rm':'Cambria Math Review', 'mathtext.it':'Cambria Math Review',
                 'mathtext.bf':'Cambria Math Review'}
    plt.rcParams.update({**fonts, 'font.size':13.0, 'axes.labelsize':13.0,
        'axes.titlesize':14.7, 'xtick.labelsize':12.4, 'ytick.labelsize':12.4, 'svg.fonttype':'none',
        'pdf.fonttype':42, 'mathtext.default':'regular', 'mathtext.fallback':'stix',
        'axes.spines.top':False, 'axes.spines.right':False, 'axes.linewidth':.75})
    styles = {100:('#175A83','-','o'),200:('#377FA0','--','s'),300:('#75A5B9','-.','^'),400:('#C96832',':','D')}
    labels = (
        r'Total $\sigma^{0}$ (dB)',
        'Diameter elasticity\n'+r'$E_D=\partial\ln\sigma^{0}/\partial\ln D$',
        'Stem density elasticity\n'+r'$E_N=\partial\ln\sigma^{0}/\partial\ln N$',
        'Mixed log sensitivity\n'+r'$M_{DN}=\partial^{2}\ln\sigma^{0}/(\partial\ln D\,\partial\ln N)$',
    )
    fig, axes = plt.subplots(4, 3, figsize=(10.5, 12), sharex=True)
    fig.subplots_adjust(left=.160,right=.988,bottom=.068,top=.912,hspace=.43,wspace=.33)
    for i, field in enumerate(fields):
        vals = [float(r[field]) for r in rows]
        lo, hi = min(vals), max(vals)
        pad = max((hi-lo)*.08, 1e-15)
        for j, pol in enumerate(('HH','HV','VV')):
            ax = axes[i,j]
            for target,(color,ls,marker) in styles.items():
                group = sorted((r for r in rows if r['polarization']==pol and int(float(r['target_agb']))==target),key=lambda r:float(r['diameter_plot_cm']))
                x=[float(r['diameter_plot_cm']) for r in group]; y=[float(r[field]) for r in group]
                if i == 0: ax.plot(x,y,color=color,linestyle=ls,marker=marker,markersize=3.1,linewidth=1.15)
                else: ax.scatter(x,y,c=color,marker=marker,s=18,linewidths=0)
            ax.set_title(f'({chr(97+i*3+j)}) {pol}',loc='left',fontweight='bold',pad=6)
            ax.set_xlim(12,46); ax.set_xticks([15,25,35,45]); ax.grid(axis='y',color='.90',linewidth=.5)
            if i:
                ax.set_ylim(min(0,lo)-pad,max(0,hi)+pad); ax.axhline(0,color='.55',linestyle='--',linewidth=.65)
                ax.yaxis.set_major_locator(MaxNLocator(6))
            else: ax.yaxis.set_major_locator(MaxNLocator(5))
            if j==0: ax.set_ylabel(labels[i],labelpad=7)
            if i==3: ax.set_xlabel('Trunk diameter (cm)')
    handles=[Line2D([],[],color=c,linestyle=ls,marker=m,markersize=5,label=str(a)) for a,(c,ls,m) in styles.items()]
    fig.legend(handles=handles,title=r'Target AGB ($\mathrm{Mg}\,\mathrm{ha}^{-1}$)',loc='upper center',ncol=4,frameon=False,bbox_to_anchor=(.53,.995))
    for ext in ('png','pdf','svg'):
        fig.savefig(OUT/f'Figure_4.{ext}',dpi=600,facecolor='white')
    fig.savefig(OUT/'preview.png',dpi=100,facecolor='white')
    plt.close(fig)
