"""Font fallback for quote stickers: pick the first font that has a glyph for each character."""
import unicodedata

from fontTools.ttLib import TTFont
from PIL import ImageFont

import os

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts") + os.sep
PATHS = [D + "Heebo[wght].ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", D + "NotoSansSymbols2-Regular.ttf",
         D + "NotoSansMath-Regular.ttf", D + "NotoSerifTibetan-Regular.ttf",
         "/usr/share/fonts/opentype/unifont/unifont.otf", "/usr/share/fonts/opentype/unifont/unifont_upper.otf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
MONO = len(PATHS) - 1
_cmaps = []
_fonts = {}
for _p in PATHS:
    try:
        _cmaps.append(set(TTFont(_p, fontNumber=0).getBestCmap().keys()))
    except Exception:
        _cmaps.append(set())


def pick(ch):
    """Index of the first font that can draw ch (0 = Heebo, also for ASCII and Hebrew)."""
    o = ord(ch)
    if o < 128 or o in _cmaps[0]:
        return 0
    for i in range(1, len(_cmaps)):
        if o in _cmaps[i]:
            return i
    return 0


def invisible(ch):
    return unicodedata.category(ch) in ("Cf", "Cc") and ch not in "\n"


def font(idx, weight, size):
    key = (idx, weight, size)
    if key not in _fonts:
        f = ImageFont.truetype(PATHS[idx], size, layout_engine=ImageFont.Layout.RAQM)
        if idx == 0:
            try:
                f.set_variation_by_axes([weight])
            except Exception:
                pass
        _fonts[key] = f
    return _fonts[key]
