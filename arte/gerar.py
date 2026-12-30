"""Gera logo.svg a partir do vetor da casa Assis Home. Uso: python gerar.py <logo.xml da Assis Home> <pasta com os woff2 da Montserrat>"""
import re, sys
import xml.etree.ElementTree as ET
from pathlib import Path
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

A = "{http://schemas.android.com/apk/res/android}"
xml, fontes = Path(sys.argv[1]), Path(sys.argv[2])


def texto(t, peso, tam, cx, y, espaco, cor):
    f = TTFont(fontes / f"montserrat-latin-{peso}-normal.woff2")
    gs, cmap, k = f.getGlyphSet(), f.getBestCmap(), tam / f["head"].unitsPerEm
    larg = [gs[cmap[ord(c)]].width * k for c in t]
    x = cx - (sum(larg) + espaco * (len(t) - 1)) / 2
    out = ""
    for c, w in zip(t, larg):
        p = SVGPathPen(gs)
        gs[cmap[ord(c)]].draw(p)
        out += f'<path transform="translate({x:.1f} {y}) scale({k:.4f} {-k:.4f})" d="{p.getCommands()}" fill="{cor}"/>\n'
        x += w + espaco
    return out


casa = ""
for p in ET.parse(xml).iter("path"):
    d, g = p.get(A + "pathData"), lambda n: p.get(A + n)
    m = re.match(r"M([\d.]+) ([\d.]+)", d)
    x, y = float(m[1]), float(m[2])
    if y > 655 or (283 <= x < 536 and 460 <= y < 648):  # letreiro e portão ficam de fora
        continue
    at = f'fill="{g("fillColor") or "none"}"'
    if g("strokeColor"):
        at += f' stroke="{g("strokeColor")}" stroke-width="{g("strokeWidth")}" stroke-linecap="round" stroke-linejoin="round"'
    casa += f'<path d="{d}" {at}/>\n'

# no lugar do portão: uma tela com o pulso do servidor
tela = '''<path d="M283 466H526V644H283Z" fill="#0b0d0f"/><path d="M283 466H526V488H283Z" fill="#26282c"/>
<circle cx="297" cy="477" r="4.5" fill="#ff7a6b"/><circle cx="312" cy="477" r="4.5" fill="#f2c14e"/><circle cx="327" cy="477" r="4.5" fill="#7bc77e"/>
<path d="M283 527H526M283 566H526M283 605H526M344 488V644M405 488V644M466 488V644" stroke="#1f2226" stroke-width="3"/>
<path d="M283 580H336L352 560L368 580H378L396 512L422 630L442 580H526V644H283Z" fill="#f5a623" opacity=".16"/>
<path d="M291 580H336L352 560L368 580H378L396 512L422 630L442 580H490" fill="none" stroke="#f5a623" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="500" cy="580" r="9" fill="#f4f4f5"/>
'''
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 750 700"><defs><linearGradient id="g" x1="0" y1="1" x2="1" y2="0"><stop stop-color="#17181b"/><stop offset="1" stop-color="#4b4e55"/></linearGradient></defs>
<rect width="750" height="700" rx="80" fill="url(#g)"/><g transform="translate(-137 -176)">
{casa}{tela}</g>
{texto("ASSIS", 800, 105, 375, 586, 9, "#f4f4f5")}{texto("MONITOR", 600, 48, 379, 651, 14, "#f5a623")}</svg>'''
Path(__file__).with_name("logo.svg").write_text(svg)
