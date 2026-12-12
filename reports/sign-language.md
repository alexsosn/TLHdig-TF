# Sign-language conservation

TF version: `0.5.0`

## Frozen population

- source documents: **24,128**
- source / non-anchor signs: **3,431,272**
- recovered pre-line source signs: **16**
- signs with effective source language: **3,431,121**
- genuinely absent: **151**
- synthetic anchors: **20,856** (language-free required)
- source-attested unwrapped signs: **879** on 125 lines
- not converted: **221** lines in 75 documents still have readable text outside every `<w>` (#158; see KNOWN-ISSUES)

## Winning source level

| level | signs |
| --- | ---: |
| word | 40,485 |
| colon | 68,481 |
| line | 3,321,921 |
| text | 234 |
| absent | 151 |

## Most frequent winning raw values

| level | raw value | signs |
| --- | --- | ---: |
| line | `Hit` | 2,983,932 |
| line | `Akk` | 149,436 |
| line | `Hur` | 106,829 |
| colon | `Hit` | 50,545 |
| line | `Hat` | 39,700 |
| line | `Luw` | 27,680 |
| word | `Hur` | 22,521 |
| colon | `Hur` | 11,730 |
| word | `Luw` | 9,481 |
| line | `Sum` | 6,566 |
| line | `Pal` | 5,653 |
| colon | `Hat` | 4,626 |
| word | `Akk` | 3,032 |
| word | `Hit` | 2,120 |
| line | `ign` | 2,042 |
| word | `Hat` | 1,627 |
| colon | `Akk` | 1,532 |
| word | `Sum` | 1,512 |
| text | `Hit` | 233 |
| word | `Lin` | 136 |
| line | `Hit> <w><note n='15' c=` | 53 |
| word | `Pal` | 53 |
| colon | `Luw` | 48 |
| line | `Hit> <w><del_in/> … <del_fin/></w` | 21 |
| line | `5f_` | 5 |
| line | `HLuw` | 3 |
| word | `w` | 2 |
| text | `Akk` | 1 |
| word | `𒉽` | 1 |
| line | `Hittite` | 1 |

## Result

**PASS** — every converted document's ordered non-anchor sign sequence matches the independently reconstructed source language values exactly.
