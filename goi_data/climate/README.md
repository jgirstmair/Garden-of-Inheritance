# Mendel's climate for Garden of Inheritance

The weather in the game comes from Gregor Mendel's own observations in Brünn
(1848–1883). Liznar tabulated them after Mendel's death:

> J. Liznar (1885): *Ueber das Klima von Brünn.* Verhandlungen des
> naturforschenden Vereines in Brünn, Bd. XXIV, S. 3–70.

Mendel published monthly values and counts, not his single daily readings, so
the game plays each **month** as it was measured. Within the month it spreads
the days itself (always the same way for the same garden).

## Folders

| Folder | What is in it |
|---|---|
| `1_source/` | Liznar's article (PDF, scan from the Biodiversity Heritage Library) and photos of the tables used |
| `2_transcription/` | Every table typed in, one text file each, with its printed *Mittel* row, plus `build_game_data.py` |
| `3_game_data/` | The finished files for the game: copy all `*.csv` into `goi_data/climate/`; `mendelclimate.py` goes into `goi_data/` |
| `4_old_versions/` | The 2025 bundles and checks (kept for reference; the "yearly" files there were placeholders filled with the averages) |

## Tables used

| Liznar table | Content | Years | Game file |
|---|---|---|---|
| V, VI, VII | Monthly mean temperature at 6, 14, 22 h | 1848–1878 | `mendel_yearly_monthly_6_14_22.csv` |
| XI | Monthly mean temperature (24 h) | 1848–1883 | 1879–1883 of the file above (6/14/22 h from each month's average offset) |
| XXIV | Cloudiness (0–10) | 1848–1883 | `mendel_yearly_cloudiness.csv` |
| XXV | Precipitation in mm | 1848–1883 | `mendel_yearly_rain.csv` |
| XXVII | Days with precipitation | 1848–1883 | `mendel_yearly_rain.csv` |
| XXVIII | Days with snow | 1848–1883 | `mendel_yearly_snow.csv` |
| XXX | Thunderstorm days | 1848–1883 | `mendel_yearly_thunder.csv` |
| XXXI | Hail days | 1848–1883 | `mendel_yearly_hail.csv` |
| XVII | Last and first frost of each year | 1848–1882 | `mendel_frost_window.csv` |
| *Mittel* rows | The averages | | `mendel_monthly_*.csv` |

(1883 ends with November; December 1883 uses the averages.)

## How the transcription was checked

- Every column was averaged and compared with Liznar's printed *Mittel* row
  (the counts over 1848–1882, the span Liznar averaged).
- Every row was summed and compared with his *Jahr* column.
- The three daily readings of each month were compared with Table XI's
  monthly mean: a misread number shows up as an outlier there.

**One printing error was corrected:** February 1851 at 22 h is printed as
`2·5`. Both the *Mittel* row and Table XI require `−2·5` (sign missing).

**Known inconsistencies inside the original, left as printed:** cloudiness
*Jahr* 1872 and 1874; rain days *Jahr* 1868 and 1874 (off by exactly 10);
snow days *Jahr* 1879 and 1882; thunderstorm days 1865 (row total) and the
July *Mittel*; frost-free day counts 1856, 1858, 1861 (off by one day); a few
months where Tables V–VII and XI disagree by a few tenths of a degree. In all
of these the printed monthly values were re-read at full resolution and
confirmed.

**Corrected in the averages:** the old `mendel_monthly_cloudiness.csv` was
shifted by one column from August on (its December was the yearly mean), and
the old rain-day column was shifted from May on. Both are now the *Mittel*
rows.

## How the game uses it (`mendelclimate.py`)

- **Mendel's records** (F10): every year 1848–1883 is played as measured. The
  temperature at 6, 14 and 22 h averages out to exactly that month's
  recorded value. Its rain falls on the recorded number of days with the
  recorded millimetres, plus its snow, thunderstorm and hail days, its
  cloudiness, and that year's frost dates. Years outside: the averages.
- **Random weather**: each month takes a randomly chosen real month of
  Mendel's (the same month of the year), drawn anew for every garden. The seed
  is saved with the garden.
- **Within a month:** warm and cold spells that run on from month to month;
  a smaller daily swing on wet, grey days (Liznar: overcast days swing about
  half as much as clear days); precipitation in one or two showers of a few
  hours (longer and gentler in winter, short storms on summer afternoons);
  snow when it is cold enough.
