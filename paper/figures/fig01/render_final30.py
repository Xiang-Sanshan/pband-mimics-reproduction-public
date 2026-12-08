"""Generate publication-size Fig. 1 from vector primitives (standard library + Inkscape)."""
from pathlib import Path
from xml.sax.saxutils import escape
import math, random, subprocess, json

import argparse
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',required=True,type=Path)
HERE=parser.parse_args().out
HERE.mkdir(parents=True,exist_ok=True)
NAME='Figure_1'
W,H=1120,584
A=[]
def add(s): A.append(s)
def T(x,y,s,size=21, *, weight='normal',color='#202927', anchor='start'):
    add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>')
def line(x1,y1,x2,y2,color='#7b8982',w=1.4):
    add(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" stroke-width="{w}" fill="none"/>')
def rect(x,y,w,h,fill, stroke='none',r=0):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}"/>')
def circ(x,y,r,fill):
    add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>')
def twig(x,y,l,a,kind):
    add(f'<g transform="translate({x} {y}) rotate({a})">')
    if kind=='branch':
        rect(-l/2,-4,l,8,'#b8895f','#724728',2)
        add(f'<ellipse cx="{l/2-1}" cy="0" rx="2.8" ry="4" fill="#d9b08b" stroke="#724728"/>')
    if kind=='needle':
        add(f'<path d="M{-l/2} 0H{l/2}" fill="none" stroke="#2c6643" stroke-width="2.6" stroke-linecap="round"/>')
    if kind=='leaf':
        add(f'<ellipse rx="{l/2}" ry="{l/6}" fill="#a1c174" stroke="#5b843a" stroke-width="1.2"/>')
        line(-l/2+2,0,l/2-2,0,'#729448',.85)
    add('</g>')
colors={'DC':'#1b5973','DG':'#886015','CG/GC':'#387044','GCG':'#177988','TG/GT':'#413a50'}
dash={'DC':'','DG':'8 5','CG/GC':'4 4','GCG':'1.2 4.6','TG/GT':'10 4 2 4'}
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="146.5mm" height="{146.5*H/W:.4f}mm" viewBox="0 0 {W} {H}" font-family="Liberation Serif, Times New Roman, serif">')
rect(0,0,W,H,'#ffffff')
add('<defs>')
for n,(p,c) in enumerate(colors.items()):
    add(f'<marker id="arr{n}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="4.3" markerHeight="4.3" orient="auto"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>')
crown='M118 180 Q135 163 155 174 T207 172 T260 175 T313 171 T367 175 T420 169 T473 176 T526 173 T581 174 T624 175 L624 309 Q598 320 571 312 T516 317 T463 312 T410 318 T357 312 T303 317 T250 310 T197 317 T144 310 Q130 317 118 309 Z'
add(f'<clipPath id="crownClip"><path d="{crown}"/></clipPath>')
add('</defs>')
T(20,37,'(a) MIMICS-I scattering model',28,weight='bold')
T(20,69,'First-order, equivalent-layer representation',21,color='#4b5751')
T(661,37,'(b) Scientific questions',28,weight='bold')
line(646,24,646,551,'#cbd4cf',1.3)

# Ground, trunk layer and crown layer. Crown marks are schematic, not explicit placement.
ground='M113 399 Q125 396 138 400 T163 398 T188 400 T213 399 T238 398 T263 399 T288 400 T313 398 T338 400 T363 398 T388 400 T413 398 T438 399 T463 400 T488 399 T513 398 T538 400 T563 398 T588 400 T613 398 L624 399 L624 423 L113 423 Z'
add(f'<path d="{ground}" fill="#dfc09a" stroke="#a97e57" stroke-width="1.1"/>')
for x in (172,279,375,477,568):
    rect(x-11,279,22,119,'#b3845c','#805638',3)
    line(x-5,315,x-5,393,'#cfaa86',1.5)
    add(f'<ellipse cx="{x}" cy="398" rx="11" ry="2.6" fill="#b3845c" stroke="#805638"/>')
add(f'<path d="{crown}" fill="#e7efe0" stroke="#7e9a71" stroke-width="1.3"/>')
add('<g clip-path="url(#crownClip)">')
rng=random.Random(61)
for i,y in enumerate((198,226,254,283,303)):
    for j,x in enumerate(range(132,628,44)):
        kind=('branch','leaf','needle')[(j+2*i)%3]
        twig(x+rng.randint(-8,8),y+rng.randint(-4,4),{'branch':26,'leaf':25,'needle':22}[kind],rng.randrange(-69,70),kind)
add('</g>')
for y0,y1,labels in [(188,307,['Crown','layer']),(318,393,['Trunk','layer'])]:
    line(108,y0,108,y1); line(103,y0,112,y0); line(103,y1,112,y1)
    m=(y0+y1)/2
    for i,s in enumerate(labels): T(22,m-3+i*20,s,20,weight='bold')
T(21,418,'Rough soil',19,weight='bold')

# Monostatic propagation: screen coordinates x right, y down.
# Equal slope applies to straight schematic legs; G is specular except DG.
top, ground_y, slope = 134, 399, .244
def dx(dy): return slope * dy
def at_top(p): return p[0]-dx(p[1]-top), top
c=(162,225); g=(250,ground_y)
cg=(343,ground_y); cc=(cg[0]+dx(ground_y-244),244)
gg=(445,ground_y); gc=(gg[0]+dx(ground_y-242),242)
tt=(564,335); tg=(tt[0]-dx(ground_y-tt[1]),ground_y)
rays={
 'DC':('C',[at_top(c),c,at_top(c)],'DC'),
 'DG':('G',[at_top(g),g,at_top(g)],'DG'),
 'CG':('CG',[at_top(cc),cc,cg,at_top(cg)],'CG/GC'),
 'GC':('GC',[at_top(cg),cg,cc,at_top(cc)],'CG/GC'),
 'GCG':('GCG',[at_top(gg),gg,gc,gg,at_top(gg)],'GCG'),
 'TG':('TG',[at_top(tt),tt,tg,at_top(tg)],'TG/GT'),
 'GT':('GT',[at_top(tg),tg,tt,at_top(tt)],'TG/GT'),
}
report={}
T(22,123,'Radar',19,weight='bold')
T(22,143,'side',19,weight='bold')
for pos,label in [(144,'DC'),(218,'DG'),(313,'CG / GC'),(408,'GCG'),(533,'TG / GT')]:
    T(pos,115,label,19,weight='bold',color=colors[label.replace(' / ','/')],anchor='middle')

def vector(a,b): return (b[0]-a[0],b[1]-a[1])
def arrow(a,b,f,c):
    x,y=(a[k]+f*(b[k]-a[k]) for k in range(2))
    ang=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
    add(f'<path d="M5.8 0L-6 4.5L-4.8 0L-6 -4.5Z" transform="translate({x:.3f} {y:.3f}) rotate({ang:.3f})" fill="{c}" stroke="#fff" stroke-width="1.35"/>')
# Draw each unique ideal segment once per route. Reciprocal labels denote two
# curves translated purely for readability, with no change to direction.
drawlist=[]
for name,(events,points,family_id) in rays.items():
    v=[vector(a,b) for a,b in zip(points,points[1:])]
    inbound,outbound=v[0],v[-1]
    assert inbound[0]>0 and inbound[1]>0 and outbound[0]<0 and outbound[1]<0
    assert abs(inbound[0]*outbound[1]-inbound[1]*outbound[0])<1e-8
    assert sum(a*b for a,b in zip(inbound,outbound))<0
    assert points[0][1]==points[-1][1]==top
    for k,(event,p) in enumerate(zip(events,points[1:-1])):
        if event=='G':
            assert abs(p[1]-ground_y)<2
            if name!='DG':
                assert math.isclose(v[k][0]/v[k][1],-v[k+1][0]/v[k+1][1],abs_tol=1e-10)
                assert v[k][0]*v[k+1][0]>0 and v[k][1]>0>v[k+1][1]
        elif event=='T':
            assert 318<p[1]<393 and any(abs(p[0]-x)<11 for x in (172,279,375,477,568))
        else:
            assert event=='C' and 188<p[1]<307 and 118<p[0]<624
    offset={'CG':-5.0,'GC':5.0,'TG':-5.0,'GT':5.0}.get(name,0)
    screen=[(x+offset,y) for x,y in points]
    seen={}
    for a,b in zip(screen,screen[1:]):
        seen.setdefault(tuple(sorted((a,b))), (a,b))
    drawlist.append((name,family_id,screen,seen))
    report[name]={'events':events,'ideal_waypoints':points,'vectors':v,'antiparallel':True,
        'ground_specular': [k+1 for k,x in enumerate(events) if x=='G' and name!='DG'],
        'drawing_translation_x':offset}
for name,family_id,screen,seen in drawlist:
    c=colors[family_id]; d=dash[family_id]
    for a,b in seen.values():
        path=f'M{a[0]:.3f} {a[1]}L{b[0]:.3f} {b[1]}'
        add(f'<path d="{path}" stroke="white" fill="none" stroke-width="5.6" opacity=".92"/>')
        add(f'<path d="{path}" stroke="{c}" fill="none" stroke-width="2.5" stroke-linecap="round" '+(f'stroke-dasharray="{d}" ' if d else '')+'/>')
for name,family_id,screen,seen in drawlist:
    for k,(a,b) in enumerate(zip(screen,screen[1:])):
        # Both directions of retraced legs get separate arrowheads on that line.
        f=.42
        if name in ('DC','DG','GCG'):
            f=.65 if k==0 else .78 if k==len(screen)-2 else .38
        arrow(a,b,f,colors[family_id])
(HERE/'ray_geometry_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
# Literal pathway definitions, not color alone.
line(20,438,623,438,'#d3dbd4',1)
for x,y,k,desc,base in [
 (21,464,'DC','direct crown','DC'),(21,487,'DG','direct ground','DG'),
 (177,464,'CG','crown–ground','CG/GC'),(177,487,'GC','ground–crown','CG/GC'),
 (355,464,'TG','trunk–ground','TG/GT'),(355,487,'GT','ground–trunk','TG/GT'),
 (21,512,'GCG','ground–crown–ground','GCG')]:
    T(x,y,k,19,weight='bold',color=colors[base])
    T(x+(50 if k=='GCG' else 36),y,desc,19)
line(20,526,623,526,'#d3dbd4',1)
for x,s,k,l in [(26,'Branch cylinders','branch',21),(216,'Needles','needle',24),(347,'Thin leaf discs','leaf',25)]:
    twig(x+12,551,l,0,k); T(x+31,558,s,19,color='#4b5751')

# Panel b uses the existing palette and typeface.
def question_card(y, height, fill, accent, number, label, question, actions):
    x = 663
    rect(x, y, 435, height, fill, 'none', 9)
    rect(x, y+11, 3, height-22, accent, 'none', 1.5)
    rect(x+17, y+12, 48, 25, accent, 'none', 5)
    T(x+41, y+31, number, 18, weight='bold', color='#ffffff', anchor='middle')
    T(x+76, y+33, label, 24, weight='bold')
    line_y = y+61
    for row in question:
        T(x+17, line_y, row, 21, weight='bold')
        line_y += 23
    line(x+17, line_y-12, x+416, line_y-12, '#d1d9d2')
    line_y += 10
    for action in actions:
        circ(x+22, line_y-6, 2.5, accent)
        for row in action:
            T(x+36, line_y, row, 19)
            line_y += 20
        line_y += 5

question_card(59, 269, '#edf3ef', '#345c4c', 'SQ1', 'Across the AGB gradient',
              ['What drives differences in P-band',
               'backscatter among polarizations across', 'the AGB gradient?'],
              [('Quantify gains and losses across seven', 'scattering pathways'),
               ('Use automatic differentiation to quantify', 'local crown sensitivities'),
               ('Compare backscatter trends between two', 'models for matched stands')])
question_card(341, 218, '#f5f1e9', '#745635', 'SQ2', 'At the same AGB',
              ['How do forest structure and moisture affect',
               'P-band backscatter at the same AGB?'],
              [('Compare stands with different structures', 'at the same AGB'),
               ('Vary soil and wood moisture within each', 'stand without changing AGB')])
add('</svg>')
svg = HERE/(NAME+'.svg')
svg.write_text('\n'.join(A)+'\n', encoding='utf-8', newline='\r\n')
