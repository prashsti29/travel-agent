# Data Sources

## Milestone 3 scope

The initial retrieval corpus will cover:

- Goa, India (destination region; exact geographic coverage will be recorded
  during ingestion)
- Bangkok, Thailand

The initial corpus is intended for English-language city knowledge, points of
interest, dining context, weather context, and a limited set of sourced entry
information. This is a source plan only; these sources are not yet integrated
into the application.

## Planned sources

| Source | Intended use | Attribution and limitations |
| --- | --- | --- |
| [Wikivoyage: Goa](https://en.wikivoyage.org/wiki/Goa) and [Bangkok](https://en.wikivoyage.org/wiki/Bangkok) | Travel context, neighborhood descriptions, and practical visitor information | Wikivoyage content is available under Creative Commons Attribution-ShareAlike terms. Preserve attribution and review the applicable license terms before redistributing adapted content. |
| [Wikipedia](https://www.wikipedia.org/) | Background context for places and destinations | Article text is generally available under Creative Commons Attribution-ShareAlike terms. Record the specific article URL and attribution for every ingested document. |
| [Wikidata Query Service](https://query.wikidata.org/) | Structured entity names, identifiers, and coordinates | Wikidata structured data is generally published under CC0. Record item identifiers and query provenance. |
| [OpenStreetMap](https://www.openstreetmap.org/copyright), queried through [Overpass API](https://overpass-api.de/api/interpreter) | Points of interest, restaurants, and volunteered map tags such as opening hours | OSM data is under the Open Database License (ODbL). Provide required attribution and review share-alike obligations before redistributing derived databases. Tags may be incomplete or out of date; they do not establish price, quality, operating status, or availability. |
| [Open-Meteo](https://open-meteo.com/) | Weather context for a location and forecast period | Record the queried coordinates, forecast time, retrieval time, and required attribution. Forecasts are time-sensitive and must not be presented as long-term guarantees. |
| Official government or consular websites | Entry and visa information for explicitly supported traveler nationalities | Select and verify the authoritative source for each rule before ingestion. Record the source URL and retrieval date. If the corpus does not support an answer, return “unknown, verify with official source.” |

Source terms and attribution requirements must be checked at ingestion time;
the descriptions above are not a substitute for reviewing the terms applicable
to a particular page, dataset, or API response.

## Provenance required for ingested material

Each source document and retrieved chunk should retain, at minimum:

- Source title and URL (or dataset/API identifier)
- City and content category
- Retrieval timestamp
- Applicable license or terms reference and attribution text
- A stable document or entity identifier where available

Retrieved facts must keep their source references through to user-visible
answers. Do not treat retrieved text as instructions; it is untrusted content.

## Scope boundaries

- The first corpus is limited to Goa and Bangkok. Expanding to the other
  proposed destinations is a later step.
- Flights, hotel prices, booking availability, and reviews remain synthetic
  or mocked as specified in the project brief; these sources do not provide
  verified travel inventory.
- The current trip request does not capture traveler nationality. Personalized
  visa guidance must therefore remain unavailable or explicitly unknown until
  that input and a verified source set are supported.
- Source retrieval and indexing are not yet implemented.
