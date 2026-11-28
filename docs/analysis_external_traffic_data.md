# Analysis – External traffic count sources (UR-30)

Status: analysis from 2026-11-12, made by Claude from web research and direct API queries. Licences and access
terms are as published on that date; check them again before integrating a source.

## 1. Question

Where can the public server get **almost real-time counts of cars passing a given street or highway**, to show
them next to the counts of our devices (UR-30)? Countries to start with: Czech Republic and Germany.

Official sources count motor vehicles at detectors on main roads. Our devices count all road users on local
streets, so external counts are shown as reference values, not compared one to one.

## 2. Near real time, verified

| Source | Content | Delay | Access / licence |
|---|---|---|---|
| **Hamburg, Urban Data Platform** – SensorThings API `https://iot.hamburg.de/v1.1/Datastreams` | 829 active city counting stations (infrared detectors), cars per 15 min, also 1 h / 1 day / 1 week; point coordinates, direction | about 3–4 min: on 2026-11-12 10:53 UTC the interval 10:30–10:45 was available | open, no key |
| **Autobahn GmbH – motorways in Bavaria** – Mobilithek offer 748580849261105152, listed by BayernInfo | volume and speed per lane and minute from motorway detectors | 1 min | free of charge, but **licence with restricted use** (not open data); Mobilithek account; DATEX II v2, CSV via BayernInfo |

Hamburg query for the latest 15-minute counts (stations named `… (veraltet)` are retired):

```
https://iot.hamburg.de/v1.1/Datastreams
  ?$filter=properties/layerName eq 'Anzahl_Kfz_Zaehlstelle_15-Min' and not substringof('veraltet',name)
  &$expand=Observations($top=1;$orderby=phenomenonTime desc)
```

Each Datastream has `observedArea` (point), `properties.direction` and `properties.zaehlfelder` (lanes).

## 3. Good data, not real time

| Source | Content | Freshness | Access / licence |
|---|---|---|---|
| **Berlin VIZ – Verkehrsdetektion** `https://api.viz.berlin.de/daten/verkehrsdetektion` | 538 detector sites (TEU infrared, motorway loops), hourly values; locations in `teu_standorte.json` | monthly archive files, newest file June 2025 | open, **dl-de-by-2.0**, credit "Digitale Plattform Stadtverkehr Berlin / Verkehrsdetektion Berlin" |
| **Straßen.NRW** `opendata.strassen.nrw.de/Verkehrsdaten/Dauerzaehlungen` | permanent counting stations on federal and state roads | monthly and yearly reports (PDF) | open |
| **BASt – automatische Zählstellen** (bast.de → Statistik) | hourly values, motorways and federal roads | yearly, with delay | free download; full result files are paid (nw-verlag) |
| **Census: ŘSD (CZ) 2020/2025, Straßenverkehrszählung 2025 (DE)** | vehicles per day, averaged over the year, per road section | every 5 years | ŘSD: scitani.rsd.cz, licence not stated |

The live traffic map at verkehr.nrw is built from floating car data (FCD: probe-vehicle GPS), not from counts.

## 4. Czech Republic

No open real-time car counts were found.

- **ŘSD / NDIC** (registr.dopravniinfo.cz, mobilitydata.rsd.cz): the FCD sources (`cz-ndic_d2-fcd`, `-v2`, DDR
  variants) cover the whole country in near real time, contract and free of charge, but contain **speeds, travel
  times and traffic levels, not vehicle counts**. No detector-count source is in the registry.
- **Prague – TSK detectors**: Golemio ingests them (module `@golemio/traffic-detectors`, data source TSKSTD):
  **5-minute counts per vehicle class**, speed and occupancy per detector. The module has only an integration
  engine, no public output-gateway endpoint, last changed 2022. The data exists; access has to be requested from
  OICT / TSK.
- **Plzeň**: the regional open data portal publishes daily, weekly and yearly detector files (CSV + locations).
  A 2019 city presentation mentions a real-time DATEX II feed from 985 detectors. Not verified.
- **Brno, Ostrava**: no car-count datasets found.

## 5. Both countries

- **Telraam**: hourly counts per street segment, mostly residential streets, cars, bikes, pedestrians and heavy
  vehicles, daylight only. API with token (app.swaggerhub.com/apis-docs/telraam/Telraam-API). Its terms say the
  counts belong to Telraam; redisplay needs their permission.
- **Commercial** (TomTom Traffic Stats, HERE, INRIX): paid, mostly speed and congestion, not counts. Not pursued.

## 6. Recommendation

1. **Hamburg** first: open, real time, REST/JSON, 15-minute buckets that line up with our 5-minute buckets
   (SR-20).
2. **Bavarian motorways**: register on Mobilithek, read the restricted licence before integrating.
3. **Prague TSK**: ask OICT / TSK for open access to the 5-minute detector counts, the only Czech city source
   with this granularity.
4. **Berlin**: load as a historical layer; ask VIZ whether a real-time feed exists.
5. **Telraam**: ask about permission to redisplay.

Import runs on the server, not on the device.

## 7. Open questions

- Q1: Is a "restricted use" Mobilithek licence compatible with a public website?
- Q2: Will OICT / TSK publish the TSK detector counts through the Golemio API?
- Q3: Does Plzeň still run the real-time DATEX II detector feed?
- Q4: May Telraam counts be shown on our public map?

## 8. Sources

- Hamburg SensorThings API, queried 2026-11-12: https://iot.hamburg.de/v1.1/Datastreams
- Berlin open data register: https://datenregister.berlin.de/api/3/action/package_search?q=verkehrsdetektion
- VIZ Berlin archive: https://api.viz.berlin.de/daten/verkehrsdetektion
- BayernInfo data offer: https://www.bayerninfo.de/en/about-bayerninfo-1/data-offer/private-transport-data
- Mobilithek, BAB Bayern per-lane data: https://mobilithek.info/offers/748580849261105152
- NDIC registry, FCD source: https://registr.dopravniinfo.cz/en/sources/cz-ndic_d2-fcd/
- ŘSD mobility data: https://mobilitydata.rsd.cz/Api/GetDocumentation
- Golemio traffic-detectors module: https://gitlab.com/operator-ict/golemio/code/modules/traffic-detectors
- TSK detectors (yearbook 2020): https://www.tsk-praha.cz/static/udi-rocenka-2020-vm-cz-HTML/kapitola_07.html
- Plzeň InnoConnect presentation: https://new.lesprojekt.cz/docs/35/4.1.2019-01-InnoConnect_Analyticke-mapy-dopravy-a-kriminality-Plzen.pdf
- Straßen.NRW permanent counts: https://opendata.strassen.nrw.de/Verkehrsdaten/Dauerzaehlungen/Jahresdaten/2025%20Dauerzaehlung-Schlussbericht.pdf
- verkehr.nrw portal: https://www.land.nrw/pressemitteilung/ueberarbeitung-des-portals-wwwverkehrnrw-aktuelle-verkehrslage-mit-reisezeiten
- BASt automatic counting stations: https://bast.opus.hbz-nrw.de/files/1690/V127.pdf
- BMV Straßenverkehrszählung 2025: https://www.bmv.de/SharedDocs/DE/Artikel/StB/strassenverkehrszaehlung-2025.html
- ŘSD census: https://scitani.rsd.cz
- Telraam terms: https://telraam.net/en/terms-of-use
