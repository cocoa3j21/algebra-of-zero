"""Render the eight-system comparison table from the draft into the Zenn top image.

The cell text is parsed out of articles/zero_division_eight_answers.md so the figure cannot drift
away from the article.  Numbers themselves come from results/division_systems_matrix.json, which
`zero_division_two_hints.py` writes.

usage: python make_top_figure.py
"""
import io
import re
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

HERE = Path(__file__).resolve().parent
ARTICLE = HERE / 'articles' / 'zero_division_eight_answers.md'
OUT = HERE / 'images' / 'zero-division-eight-answers-top.png'

CANDIDATE_FONTS = ['Yu Gothic', 'Meiryo', 'Noto Sans CJK JP', 'MS Gothic', 'DejaVu Sans']


def pick_font():
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in CANDIDATE_FONTS:
        if name in available:
            return name
    return None


def parse_table(markdown):
    """First table block in the article, as plain strings without Markdown emphasis."""
    rows = []
    for line in markdown.splitlines():
        if not line.strip().startswith('|'):
            if rows:
                break
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if all(set(c) <= set('-: ') for c in cells):
            continue
        cells = [re.sub(r'`|\*\*(.+?)\*\*', lambda m: m.group(1) or '', c) for c in cells]
        rows.append(cells)
    return rows


def main():
    text = ARTICLE.read_text(encoding='utf-8')
    rows = parse_table(text)
    if len(rows) != 9 or len(rows[0]) != 6:
        print('unexpected table shape: %d rows' % len(rows))
        return 1

    header, body = rows[0], rows[1:]
    restores = [i for i, row in enumerate(body) if '2/2' in row[5]]
    for i, row in enumerate(body):
        print('%d %-34s %s' % (i, row[0], row[5]))
    print('restoring systems: %s' % restores)

    font = pick_font()
    print('font: %s' % font)
    if font:
        matplotlib.rcParams['font.family'] = [font, 'DejaVu Sans']
        matplotlib.rcParams['axes.unicode_minus'] = False

    fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=150)
    ax.axis('off')
    fig.patch.set_facecolor('#ffffff')

    ax.text(0.5, 0.955, 'ゼロ除算を数学の 8 体系に投げた結果', ha='center', va='top', fontsize=25,
            fontweight='bold', color='#1a1a1a')
    ax.text(0.5, 0.885, '6÷3 は 8 つとも 2。0÷0 は 8 通りに割れ、掛け戻して元に戻るのは 2 つだけ',
            ha='center', va='top', fontsize=14.5, color='#444444')

    table = ax.table(cellText=body, colLabels=header, cellLoc='center', loc='center',
                     colWidths=[0.285, 0.075, 0.125, 0.12, 0.125, 0.19], bbox=[0.02, 0.10, 0.96, 0.74])
    table.auto_set_font_size(False)
    table.set_fontsize(12.4)
    table.scale(1, 1.62)

    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor('#d8d8d8')
        cell.set_linewidth(0.7)
        if r == 0:
            cell.set_facecolor('#2f3640')
            cell.set_text_props(color='#ffffff', fontweight='bold')
            continue
        name = body[r - 1][0]
        if r - 1 in restores:
            cell.set_facecolor('#e6f4ea')
            if c == 0:
                cell.set_text_props(fontweight='bold', color='#14532d')
        elif name.startswith('clear'):
            cell.set_facecolor('#f4f4f5')
        else:
            cell.set_facecolor('#ffffff')
        if c == 0:
            cell.set_text_props(ha='left')
            cell.PAD = 0.03

    ax.text(0.02, 0.055, '緑 = 0 の代表元 x で (a·x)÷x が a に戻る（Q(t)・sh）。両方とも 0 を 0 でないものに差し替えている',
            fontsize=12.2, color='#14532d', va='center')
    ax.text(0.02, 0.015, '実測: CPython 3.14.3 / github.com/cocoa3j21/algebra-of-zero', fontsize=11,
            color='#777777', va='center')

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        OUT.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(OUT, facecolor=fig.get_facecolor(), bbox_inches='tight')
    missing = sorted({str(w.message) for w in caught if 'missing from font' in str(w.message)})
    print('missing glyphs: %d' % len(missing))
    for m in missing[:12]:
        print('   %s' % m)
    print('wrote %s (%d bytes)' % (OUT, OUT.stat().st_size))
    return 0


if __name__ == '__main__':
    sys.exit(main())
