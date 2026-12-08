# Loads and combinations (Eurocode)

Recommended values from EN 1991-1-1 and EN 1990; the national annex of the project country can
change them. Always state which values were used. Gravity loads are negative Z in SAF.

## Imposed loads, EN 1991-1-1 Table 6.2 (recommended value, range in brackets)
| Category | Use | qk kN/m2 |
| --- | --- | --- |
| A | Domestic floors | 2.0 (1.5-2.0) |
| A | Stairs | 2.0 (2.0-4.0) |
| A | Balconies | 2.5 (2.5-4.0) |
| B | Offices | 3.0 (2.0-3.0) |
| C1 | Areas with tables (cafes, restaurants, schools) | 3.0 (2.0-3.0) |
| C3 | Areas without obstacles (lobbies, halls) | 5.0 (3.0-5.0) |
| C5 | Crowds (concert halls, terraces) | 5.0 (5.0-7.5) |
| D1 | Retail | 5.0 (4.0-5.0) |
| H | Roofs not accessible except for maintenance | 0.4 (0.0-1.0) |
| I | Accessible roofs | as the category of use below it |
Typical extra permanent loads: finishes and services 1.0-2.0 kN/m2, partitions 0.8-1.2 kN/m2
(EN 1991-1-1 6.3.1.2: movable partitions as an equivalent uniform load). Snow and wind come from
EN 1991-1-3 / 1-4 and the site; for coursework state the assumed value (for example sk = 0.5-1.0 kN/m2).

## Combination factors psi, EN 1990 Table A1.1
| Action | psi0 | psi1 | psi2 |
| --- | --- | --- | --- |
| Cat. A domestic, B offices | 0.7 | 0.5 | 0.3 |
| Cat. C congregation, D shopping | 0.7 | 0.7 | 0.6 |
| Cat. E storage | 1.0 | 0.9 | 0.8 |
| Cat. H roofs | 0 | 0 | 0 |
| Snow, sites <= 1000 m a.s.l. | 0.5 | 0.2 | 0 |
| Wind | 0.6 | 0.2 | 0 |

## ULS (STR) Set B, EN 1990 Table A1.2(B), recommended
- gamma_G = 1.35 unfavourable / 1.0 favourable, gamma_Q = 1.5 unfavourable / 0 favourable
- Eq. 6.10: 1.35 G + 1.5 Q1 + 1.5 sum(psi0 Qi)
- or the less favourable of 6.10a: 1.35 G + 1.5 sum(psi0 Q) and 6.10b: 0.85 x 1.35 G + 1.5 Q1 + 1.5 sum(psi0 Qi)

## SLS
- characteristic: G + Q1 + sum(psi0 Qi)
- frequent: G + psi1 Q1 + sum(psi2 Qi)
- quasi-permanent: G + sum(psi2 Q)

## In SCIA
Put each action in its own load case, variable cases in load groups with the right category
(Domestic, Offices, Snow, Wind ...; check the category names in the load group dialog). Then either
let SCIA generate EN combinations (SAF: category "According national standard", national standard
"EN-ULS (STR/GEO) Set B", "EN-SLS Characteristic", "EN-SLS Quasi-permanent") or write linear
combinations with your own factors. frame_builder: `combinations: en | linear | none`.
