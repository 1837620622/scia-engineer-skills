# Bundled font (Source Han Sans SC)

This directory stores the single bundled font used by both skills. `saf_preview.py` looks for it in the skill's own
`assets/fonts/` first and then in the sibling `scia-engineer` skill (`../scia-engineer/assets/fonts/`), so the single
copy works in a repository checkout, in the `source: "./"` plugin and in copies installed by `install.sh` /
`install.ps1` (which install both skills side by side). System fonts are fallbacks only.

| Item | Value |
| --- | --- |
| Family | Source Han Sans SC Regular (Simplified Chinese sans-serif with Latin glyphs) |
| File | `SourceHanSansSC-Regular.otf` (OpenType/CFF, 16,529,832 bytes ≈ 15.8 MiB) |
| Internal family name | `Source Han Sans SC`, style `Regular`, 65,535 glyphs, 44,853 mapped code points |
| Licence | SIL Open Font License 1.1, full text in [`LICENSE.txt`](LICENSE.txt) (4,463 bytes) |
| Upstream | <https://github.com/adobe-fonts/source-han-sans> |
| Release | tag **2.005R** (2025-06-18), asset `09_SourceHanSansSC.zip` (95,177,106 bytes) |
| Official SHA-256 (release asset) | `ef7364f7ac2564be1ae9c1d74276de2653fe38b73449070398c4fc0b7e032ff1` |
| Path inside the asset | `OTF/SimplifiedChinese/SourceHanSansSC-Regular.otf` |
| Font file SHA-256 | `f1d8611151880c6c336aabeac4640ef434fa13cbfbf1ffe82d0a71b2a5637256` |
| Licence file SHA-256 | `fcac737e761ec63dbfbdce11030a1780161920d80315edba9c8beff1c2bac5a2` |

## Coverage (`tests/test_skills.py` asserts)

- All **6763 / 6763** GB2312 hanzi (level 1: 3755 / 3755, level 2: 3008 / 3008);
- ASCII printable characters 95 / 95 and the punctuation/symbols used by the previews
  `− – — ± × ÷ ≥ ≤ ° ％ ‰ · … “ ” ‘ ’ （ ） 【 】 《 》 、 。 ， ； ： ？ ！ ￥ √ ✓ ｜ η Ω μ`;
- All text in the two skills (scripts, references, assets): **125 distinct CJK characters, 241 distinct characters
  overall, 0 missing**.

## Runtime behaviour

- `saf_preview.py` registers the font with `matplotlib.font_manager.fontManager.addfont()` at import, puts
  `Source Han Sans SC` first in `font.sans-serif` (followed by the existing system CJK detection chain and
  `DejaVu Sans`), so Chinese and Latin share one font and baseline on every machine.
- Before saving, every visible text drawn on the figure (titles, axis labels, tick labels, legend, member labels)
  is checked character by character with the matplotlib `FT2Font` character map of the resolved font chain. Missing
  characters are listed on stderr (`字体缺少以下字形，这些字符无法渲染: …`); matplotlib's own per-glyph warning is
  kept. The preview has no JSON output, so the warning goes to stderr only.
- The "no Chinese-capable font found" note is still printed only when no Chinese-capable font (bundled or system) is
  available and the title or labels contain CJK text.
- PNG previews are raster output; SVG and PDF exports from matplotlib remain text-as-paths / embedded fonts as
  before (`saf_preview.py` only writes PNG).

## Size cost

- Repository working tree: one copy, 16,529,832 bytes for the font plus about 6 KB for the licence and this note;
- `docs/example-frame-preview.png` and `docs/steel-hall-preview.png` were regenerated with the bundled font at the
  same 130 dpi pixel sizes (2340x780 and 1560x780).
