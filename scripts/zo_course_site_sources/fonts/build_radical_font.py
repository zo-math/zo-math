"""Build the ZO Math HTML font with compact and intermediate STIX radicals."""
from copy import deepcopy
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.otTables import MathGlyphVariantRecord
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates


def main():
    folder = Path(__file__).resolve().parent
    root = folder.parents[2]
    design = root / '_design/ngon_ngu_thiet_ke_zo_math_0_4/07_mau_thi_giac/assets'
    font = TTFont(design / 'STIXTwoMath.ttf', recalcTimestamp=False)
    outlines = font['glyf']
    glyph_order = list(font.getGlyphOrder())
    small, large = 'uni221A', 'uni221A.s1'
    start, end = outlines[small], outlines[large]
    assert start.endPtsOfContours == end.endPtsOfContours and start.flags == end.flags

    variants = font['MATH'].table.MathVariants
    radical = variants.VertGlyphConstruction[variants.VertGlyphCoverage.glyphs.index(small)]
    first, second = radical.MathGlyphVariantRecord[:2]
    assert (first.VariantGlyph, second.VariantGlyph) == (small, large)

    def add_size(name, scale, index):
        def interpolate(a, b):
            return round(a + (b - a) * scale)

        glyph = deepcopy(start)
        glyph.coordinates = GlyphCoordinates([
            (interpolate(x1, x2), interpolate(y1, y2))
            for (x1, y1), (x2, y2) in zip(start.coordinates, end.coordinates)
        ])
        glyph.removeHinting()
        outlines[name] = glyph
        for table in ('hmtx', 'vmtx'):
            if table in font:
                font[table][name] = tuple(interpolate(a, b) for a, b in zip(font[table][small], font[table][large]))
        record = MathGlyphVariantRecord()
        record.VariantGlyph = name
        record.AdvanceMeasurement = interpolate(first.AdvanceMeasurement, second.AdvanceMeasurement)
        radical.MathGlyphVariantRecord.insert(index, record)

    standard = 'uni221A.zoStandard'
    add_size(standard, -0.4, 0)
    add_size('uni221A.zoIntermediate', 0.4, 2)
    # Browsers try the encoded glyph before consulting the size variants.
    # Keep the original outline as the next size up.
    outlines[small], outlines[standard] = outlines[standard], outlines[small]
    for table in ('hmtx', 'vmtx'):
        if table in font:
            metrics = font[table]
            metrics[small], metrics[standard] = metrics[standard], metrics[small]
    radical.MathGlyphVariantRecord[0].VariantGlyph = small
    first.VariantGlyph = standard
    font.setGlyphOrder([*glyph_order, 'uni221A.zoIntermediate', standard])
    radical.VariantCount = len(radical.MathGlyphVariantRecord)

    family = 'ZO Math Radical Trial'
    names = {
        1: family, 3: family + ' Regular 20261209', 4: family + ' Regular',
        6: 'ZOMathRadicalTrial-Regular', 16: family, 18: family + ' Regular',
        21: family, 25: 'ZOMathRadicalTrial',
    }
    for record in font['name'].names:
        if record.nameID in names:
            record.string = names[record.nameID].encode(record.getEncoding())
    font.save(folder / 'ZOMathRadical.ttf')


if __name__ == '__main__':
    main()
