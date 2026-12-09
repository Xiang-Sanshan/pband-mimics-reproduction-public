"""Replay the final Figure 5 layout from frozen simulated plotting tables."""
from itertools import product
import os
import numpy as np

FACTORS = ("soil", "trunk", "branch")
LABELS = {"soil": "Soil", "trunk": "Trunk", "branch": "Branches 1–4"}
COLORS = {"soil": "#17749d", "trunk": "#bb572d", "branch": "#23816e"}
POLS = ("HH", "HV", "VV")
ROWS = tuple(product(FACTORS, ("DC", "TG", "GT")))

def render(out, x, e, grid, full, lo, hi, heat, joint, jfit, jlo, jhi, *, portable_fonts=False):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.ticker import FixedLocator, MaxNLocator
    from matplotlib import font_manager
    from dataclasses import replace

    # At 165 mm Word width, a canvas point scales by 165/(25.4*13.8).
    # Normal labels are 9.23 pt and panel identifiers are 10.35 pt in print.
    from matplotlib.ft2font import FT2Font
    if portable_fonts:
        fonts = {'font.family':'STIXGeneral', 'mathtext.fontset':'stix'}
    else:
        font_path = os.environ.get("CAMBRIA_MATH_FONT") or font_manager.findfont("Cambria Math", fallback_to_default=False)
        if FT2Font(font_path).family_name != "Cambria Math":
            raise ValueError("Set CAMBRIA_MATH_FONT to a licensed standalone Cambria Math font readable by Matplotlib.")
        font_manager.fontManager.addfont(font_path)
        font_manager.fontManager.ttflist[-1] = replace(
            font_manager.fontManager.ttflist[-1], name="Cambria Math Review")
        font_manager.fontManager._findfont_cached.cache_clear()
        fonts = {'font.family':'Times New Roman', 'mathtext.fontset':'custom',
                 'mathtext.rm':'Cambria Math Review', 'mathtext.it':'Cambria Math Review',
                 'mathtext.bf':'Cambria Math Review'}
    plt.rcParams.update({**fonts, 'font.size':19.6,'svg.fonttype':'none','pdf.fonttype':42,
                         'mathtext.default':'regular', 'mathtext.fallback':'stix',
                         'axes.spines.top':False,'axes.spines.right':False})
    fig=plt.figure(figsize=(13.8,11.0))
    gs=fig.add_gridspec(4,3,left=.141,right=.875,bottom=.082,top=.935,wspace=.49,hspace=.28,
                       height_ratios=[1,.12,1.025,1.29])
    ax=np.empty((3,3),dtype=object)
    for row,gs_row in enumerate((0,2,3)):
        for col in range(3):
            ax[row,col]=fig.add_subplot(gs[gs_row,col],sharex=ax[0,0] if row or col else None)
            if row<2:ax[row,col].tick_params(axis='x',labelbottom=False)
    key_ax=fig.add_subplot(gs[1,:])
    key_ax.set_axis_off()
    panels=[]
    amax=float(np.max(np.abs(heat)))
    lv=np.r_[lo.ravel(),hi.ravel(),full.ravel(),0.]
    lmin,lmax=np.nanmin(lv),np.nanmax(lv)
    lpad=(lmax-lmin)*.08
    handles=[Line2D([0],[0],color=COLORS[f],lw=2.6,label=LABELS[f]) for f in FACTORS]
    handles.append(Patch(facecolor='.60',alpha=.26,edgecolor='none',label='95% interval'))
    shared=key_ax.legend(handles=handles,ncol=4,loc='center',bbox_to_anchor=(.5,.7),borderaxespad=0,
                         frameon=False,fontsize=19.6,handlelength=1.55,handletextpad=.38,columnspacing=1.0)
    values=np.concatenate((joint.ravel(),jlo[np.isfinite(jlo)],jhi[np.isfinite(jhi)],np.array([0.])))
    mn,mx=float(values.min()),float(values.max())
    pad=(mx-mn)*.075
    for k,pol in enumerate(POLS):
        a,b,c=ax[:,k]
        for row,axis in enumerate((a,b)):
            axis.axhline(0,color='.46',lw=.7)
            axis.grid(axis='y',color='.91',lw=.55)
            axis.ticklabel_format(axis='y',style='sci',scilimits=(-2,2),useMathText=True)
        for row,axis in enumerate((a,b,c)):
            letter=f'({chr(97+k+row*3)})'
            panel=axis.set_title(f'{letter} {pol}' if row==0 else letter,loc='left',
                                 fontweight='bold',fontsize=22,pad=9)
            panels.append((panel,axis))
        dots = a.scatter(x,joint[:,k],s=8.,color='#85898b',alpha=.21,linewidths=0,rasterized=True,zorder=2)
        color=('#0072B2','#E69F00','#009E73')[k]
        a.fill_between(grid,jlo[:,k],jhi[:,k],color=color,alpha=.22,lw=0,zorder=3)
        line, = a.plot(grid,jfit[:,k],color=color,ls=('-','--','-.')[k],lw=2.05,zorder=4)
        np.testing.assert_array_equal(dots.get_offsets(), np.column_stack((x, joint[:, k])))
        np.testing.assert_array_equal(line.get_ydata(), jfit[:, k])
        a.set_ylim(mn-pad,mx+pad)
        a.yaxis.set_major_locator(FixedLocator([-.025,0,.025,.05,.075,.1,.125]))
        for i,factor in enumerate(FACTORS):
            j=3*k+i
            b.fill_between(grid,lo[:,j],hi[:,j],color=COLORS[factor],alpha=.19,linewidth=0)
            line, = b.plot(grid,full[:,j],color=COLORS[factor],lw=1.8)
            np.testing.assert_array_equal(line.get_ydata(), full[:, j])
        b.set_ylim(lmin-lpad,lmax+lpad)
        b.yaxis.set_major_locator(MaxNLocator(5))
        im=c.pcolormesh(e,np.arange(len(ROWS)+1)-.5,heat[:,k*len(ROWS):(k+1)*len(ROWS)].T,
                        cmap='RdBu_r',norm=TwoSlopeNorm(vmin=-amax,vcenter=0,vmax=amax),shading='flat',
                        linewidth=0,antialiased=False,rasterized=True)
        np.testing.assert_array_equal(im.get_array().reshape(9, 500), heat[:,k*9:(k+1)*9].T)
        c.set_ylim(len(ROWS)-.5,-.5)
        for div in (2.5,5.5):
            c.axhline(div,color='.35',lw=.65)
        factor_names={'soil':'Soil','trunk':'Trunk','branch':'Branch'}
        c.set_yticks(range(len(ROWS)),[f'{factor_names[f]}  {path}' if path=='DC' else path
                                       for f,path in ROWS] if k==0 else [])
        c.set_xlabel(r'AGB (Mg ha$^{-1}$)' if portable_fonts else 'AGB (Mg ha⁻¹)')
        c.set_xlim(e[0],e[-1])
        c.set_xticks([60,150,250,350,450])
    ax[0,0].set_ylabel(r'Total  $\sigma^{0}_{\mathrm{wet}}-\sigma^{0}_{\mathrm{dry}}$', labelpad=6)
    ax[1,0].set_ylabel(r'Total moisture elasticity', labelpad=7)
    ax[2,0].set_ylabel('Input / path', labelpad=5)
    marker=ax[1,1].yaxis.get_offset_text()
    marker.set_x(.27)
    marker.set_horizontalalignment('left')
    pos=ax[2,2].get_position()
    cax=fig.add_axes([.890,pos.y0+.021,.013,pos.height-.042])
    colorbar=fig.colorbar(im,cax=cax)
    colorbar.locator=MaxNLocator(5,symmetric=True)
    colorbar.update_ticks()
    colorbar.set_label('First-order change (% of total)',labelpad=7)
    cax.set_ylim(-amax,amax)
    fig.set_dpi(200)
    fig.canvas.draw()
    assert all(tuple(a.get_xlim()) == (e[0], e[-1]) for a in ax.ravel())
    assert all(tuple(a.get_ylim())==tuple(ax[1,0].get_ylim()) for a in ax[1])
    assert all(tuple(a.collections[0].get_clim())==(-amax,amax) for a in ax[2])
    ren=fig.canvas.get_renderer()
    legbox=shared.get_window_extent(ren)
    assert legbox.y1<ax[0,0].bbox.y0 and legbox.y0>ax[1,0].bbox.y1
    for art,axis in panels:
        box=art.get_window_extent(ren)
        assert box.y0>=axis.bbox.y1 and not box.overlaps(legbox), art.get_text()
        offset=axis.yaxis.get_offset_text()
        if offset.get_text():
            assert not box.overlaps(offset.get_window_extent(ren)), 'Panel label and multiplier overlap'
    # Inspect all visible tick strings, offset labels, titles, axis labels and legend entries.
    # Exclude ticks whose coordinates fall beyond the displayed axis limits.
    items=[]
    def add(text):
        if text.get_visible() and text.get_text():
            items.append((text.get_text(),text.get_window_extent(ren)))
    for axis in (*ax.ravel(),cax):
        for target,limits in [(axis.xaxis,axis.get_xlim()),(axis.yaxis,axis.get_ylim())]:
            add(target.label)
            add(target.get_offset_text())
            for tick in target.get_major_ticks():
                if min(limits)<=tick.get_loc()<=max(limits):
                    add(tick.label1)
                    add(tick.label2)
    for panel,_ in panels:add(panel)
    for entry in shared.get_texts():add(entry)
    for i,(name,box) in enumerate(items):
        assert fig.bbox.contains(box.x0,box.y0) and fig.bbox.contains(box.x1,box.y1),('Clipping',name,box)
        for other,otherbox in items[:i]:
            assert not box.overlaps(otherbox),('Text overlap',name,other)
    for ext in ('png','pdf','svg'):
        fig.savefig(out/f'Figure_5.{ext}',dpi=600)
    plt.close(fig)
    return dict(middle_shared_limits=[lmin-lpad,lmax+lpad],color_limits_percent=[-amax,amax],color_normalization="symmetric linear, no clipping")


