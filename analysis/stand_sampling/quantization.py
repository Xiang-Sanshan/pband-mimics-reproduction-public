"""Retain author numeric formatting rules using metadata, never parameter templates."""
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
CONFIG=json.loads((ROOT/'data/stands500/sampler_config.json').read_text(encoding='utf-8'))
PROFILES=CONFIG['format_profiles']


class InputFormatError(ValueError):pass


def formatted(profile,value):
    width=profile['width'];decimals=profile['decimal_places'];notation=profile['notation']
    if notation=='scientific':text=f'{value:.{decimals}E}'
    elif notation=='decimal':
        for current_decimals in range(decimals,0,-1):
            text=f'{value:.{current_decimals}f}'
            if len(text)<=width:return text.rjust(width)
        text=f'{value:.0f}.'
        if len(text)<=width:return text.rjust(width)
        raise InputFormatError('Value does not fit numeric decimal metadata')
    elif notation=='integer':text=str(int(round(value)))
    else:raise InputFormatError('Unknown numeric notation')
    if len(text)<=width:return text.rjust(width)
    compact=f'{value:g}'
    if len(compact)<=width:return compact.rjust(width)
    raise InputFormatError('Value does not fit numeric metadata')


def quantize(key,value):
    if not math.isfinite(value):raise ValueError('Nonfinite sample parameter')
    profile=PROFILES[key]
    try:return float(formatted(profile,value).strip())
    except InputFormatError:
        for candidate in (round(value),math.floor(value),math.ceil(value)):
            try:return float(formatted(profile,float(candidate)).strip())
            except InputFormatError:continue
        raise
