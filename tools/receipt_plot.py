"""Draw the estimates printed in the released Fig. 6 refit receipt."""
import csv
import io
from xml.sax.saxutils import escape

POLS = ('HH', 'HV', 'VV')
SERIES = (('MIMICS-I', 'partial', 'MIMICS-I', '#303e50'),
          ('PolSARproSim+ partial', 'partial', 'PolSARproSim+', '#a45b19'),
          ('PolSARproSim+ structure and mass', 'structure_mass', 'PolSARproSim+', '#146b63'))

def csv_bytes(header, rows):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8')

def receipt_outputs(receipt):
    contrasts = receipt['contrasts_430_minus300_db']
    rmse = receipt['render']['rmse_db']
    endpoints = []
    for pol in POLS:
        for label, case, model, color in SERIES:
            group = f'{model} {pol}'
            q = contrasts[case][group]
            if model == 'MIMICS-I' and q != contrasts['structure_mass'][group]:
                raise ValueError('The two reference series no longer coincide')
            endpoints.append((pol, label, q['delta_430_minus300_db'], q['ci025_db'], q['ci975_db'], color))
    # Coordinates are in dB. The limits cover the archived values and all whiskers.
    def x(v):
        if not -1 <= v <= 1.5:
            raise ValueError('Endpoint outside the plotted axis')
        return 358 + (v + 1) * 164
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1110 612" role="img" aria-labelledby="title desc">',
           '<title id="title">Figure 6 numerical summary from the archived refit receipt</title>',
           '<desc id="desc">Within-model changes from 300 to 430 Mg per hectare with percentile intervals, and RMSE of relative curves between models for the two matches.</desc>',
           '<rect width="1110" height="612" fill="white"/>',
           '<g font-family="Georgia, Times New Roman, serif" fill="#172a31">']
    def label(xpos, y, value, size=16, extra=''):
        svg.append(f'<text x="{xpos}" y="{y}" font-size="{size}" {extra}>{escape(str(value))}</text>')
    def line(x1, y1, x2, y2, color, width=1, extra=''):
        svg.append(f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" stroke="{color}" stroke-width="{width}" {extra}/>')
    label(36, 44, 'Figure 6  |  Archived numerical comparison', 30)
    label(36, 74, 'Reference AGB, 500 paired stands per configuration. Plotted values come from the verified refit receipt.', 17)
    label(36, 119, 'Within-model change, 430 minus 300 Mg ha⁻¹', 21)
    label(813, 119, 'Curve RMSE (dB)', 21)
    label(813, 148, 'Pol.', 16)
    label(918, 148, 'Partial', 16, 'text-anchor="middle"')
    label(1030, 148, 'Struct. + mass', 16, 'text-anchor="middle"')
    for tick in (-1, -.5, 0, .5, 1, 1.5):
        pos = x(tick)
        line(pos, 153, pos, 489, '#788d91' if tick == 0 else '#d6dfe0', 1.4 if tick == 0 else 1)
        label(f'{pos:.3f}', 510, f'{tick:g}', 15, 'text-anchor="middle"')
    label(558, 536, 'Change in fitted power (dB)', 17, 'text-anchor="middle"')
    for i, (pol, name, value, low, high, color) in enumerate(endpoints):
        group, series = divmod(i, 3)
        y = 181 + group * 113 + series * 27
        if series == 0:
            label(36, y+5, pol, 19, 'font-weight="bold"')
            label(813, y+5, pol, 18)
            for xpos, result in zip((918, 1030), rmse[pol], strict=True):
                label(xpos, y+5, f'{result:.3f}', 18, 'text-anchor="middle"')
        label(85, y+5, name, 16)
        line(x(low),y,x(high),y,color,2.5)
        for endpoint in (low,high):
            line(x(endpoint), y-5, x(endpoint), y+5, color, 1.7)
        svg.append(f'<circle cx="{x(value):.3f}" cy="{y}" r="4.5" fill="{color}"><title>{escape(name)} {pol}: {value:.6f} [{low:.6f}, {high:.6f}] dB</title></circle>')
    label(36, 573, 'Whiskers show the 2.5th and 97.5th percentiles of the within-model bootstrap contrast (300 draws).', 16)
    label(36, 596, 'RMSE compares the complete relative curves. The submission contains the six original panels.', 16)
    svg.extend(['</g>', '</svg>'])
    return {'Fig6_receipt_summary.svg': ('\n'.join(svg)+'\n').encode('utf-8'),
            'Fig6_endpoints.csv': csv_bytes(('polarization','series','delta_430_minus300_db','ci025_db','ci975_db'), [r[:5] for r in endpoints]),
            'Fig6_rmse.csv': csv_bytes(('polarization','partial_rmse_db','structure_mass_rmse_db'), [(p, *rmse[p]) for p in POLS])}
