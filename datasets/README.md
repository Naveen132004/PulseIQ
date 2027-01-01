# Data Sets

Raw and processed files are ignored by Git. Record each data set here before using it.

| Data set | Planned use | Version and licence confirmed? |
|---|---|---|
| [LifeSnaps](https://zenodo.org/records/7229547) | Replay on real readings, used on 31 December 2026 | Yes: version 4, open, CC BY 4.0. Version 2 (record 6832186) is restricted |
| [PMData](https://datasets.simula.no/pmdata) | Second data set | Not yet; sources disagree on the licence |

## LifeSnaps

Cite: Yfantidou et al., *Scientific Data* 9, 663 (2022), https://doi.org/10.1038/s41597-022-01764-x.

Only one 2 MB file from the archive (`rais_anonymized.zip`, 615 MB) is needed:
`csv_rais_anonymized/daily_fitbit_sema_df_unprocessed.csv`, CRC-32 `c099bf5b`. Save it as
`datasets/raw/lifesnaps/daily.csv`. Then, with the services running:

```powershell
cmd /c "docker compose exec -T api python -m research.real_data < datasets\raw\lifesnaps\daily.csv"
```
