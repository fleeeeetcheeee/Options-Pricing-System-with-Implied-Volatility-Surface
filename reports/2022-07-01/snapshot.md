# SPX end-of-day snapshot, July 1, 2022

The file contains **8,747 usable call–put pairs**. Of 51 unexpired root/expiry groups, 50 have at least three paired strikes on each side of the forward. They span 45 calendar expiry dates. The December 17, 2027 SPX expiry has 16 contracts and zero pairs. The [full inventory](inventory.csv) includes it so the totals reconcile.

| Root | Settlement | Unexpired contracts | Expiry groups | Usable pairs | Below forward | Above forward | Ambiguous |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SPX | AM | 7,094 | 20 | 3,305 | 1,712 | 1,586 | 7 |
| SPXW | PM | 11,948 | 31 | 5,442 | 2,981 | 2,459 | 2 |

## Input and observation time

- **Source.** HistoricalData.net, free US options sample for July–December 2022. The local archive is `data/raw/options_sample_2022H2.zip`, SHA-256 `8517b069f4d41e44f950dc79a3cdab694359b0fae91664190011e39dd8e48b76`. [Vendor sample and download](https://historicaldata.net/samples.html)
- **Daily input.** Archive member `day_by_date/2022-07-01_options.csv` is available locally as `data/raw/2022-07-01_options.csv`. Its 6,626,588 bytes, 34,898 data rows and SHA-256 `00a1c5086256ac6d66fc07f0045e755904fc240dbb29f90f9245ee5142c51ab2` match the bundled manifest. The vendor also publishes the daily checksum on its sample page.
- **Timing.** The observation is the July 1 US end-of-day standing book, in the America/New_York trading session (EDT, UTC−04:00). The feed reports the trading date. All 19,552 SPX and SPXW rows have a blank `quote_time`, so collection time and quote age cannot be verified to the minute. For later year-fraction calculations, use 16:00 EDT as an explicit valuation convention. Same-day expiries are excluded. [Vendor field definitions](https://historicaldata.net/options.html)
- **Contract identity.** Both roots are European and cash-settled. The SPX contracts in this file settle against the expiration morning’s opening prices. SPXW contracts settle against the closing prices. Keep the roots separate even when the expiration dates match. See note N9 in the archive README.
- **Use.** The bundled `LICENSE.txt` allows free-sample evaluation. Keep raw files local, publish aggregate results that do not allow substantial reconstruction, and credit HistoricalData.net in public research. [Vendor data license](https://historicaldata.net/terms.html#license)

## Coverage check

Of 34,898 rows, 19,552 have an SPX or SPXW contract root. Removing 510 same-day SPXW contracts leaves 19,042 contracts. Group by root, settlement, expiration and strike. A usable pair has exactly one call and one put. Each leg must have a positive bid, an ask at least as large as its bid, and positive displayed size on both sides. Spread-width and calibration-fit filters belong to milestone 6.

European put–call parity gives `C − P = D × (F − K)` with positive discount factor `D`. A call bid above the put ask puts the strike below the forward across the whole quoted spread. A put bid above the call ask puts the strike above. Overlapping or touching quote intervals leave the side ambiguous. This coverage check requires no fitted forward or assumed interest rate.

## Reproduce

Download the options ZIP from the vendor sample page into `data/raw/`. Run these commands from the repository root. Compare the daily digest to the value above. The final command prints any difference from the checked-in inventory.

```sh
unzip -n -j data/raw/options_sample_2022H2.zip day_by_date/2022-07-01_options.csv -d data/raw
shasum -a 256 data/raw/2022-07-01_options.csv
sqlite3 -batch :memory: < reports/2022-07-01/inventory.sql > /tmp/spx-2022-07-01-inventory.csv
diff -u reports/2022-07-01/inventory.csv /tmp/spx-2022-07-01-inventory.csv
```
