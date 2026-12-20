# circular-reader

Reads circulars from IFSCA, the regulator for the International Financial Services Centre in GIFT City, and turns each one into clean data you can check.

> Early days. We're building this in the open, starting December 2026. It isn't ready to install yet.

## What it pulls out

For every circular

- its number and date
- who it applies to
- the subject
- every paragraph, under its own number
- deadlines, including ones written as "within thirty (30) days", worked out to a real date
- the earlier circulars it changes or refers to

## What it looks like

A real circular from November 25, 2026, read by our first prototype.

```yaml
number: IFSCA-CSD/MSC/05/2026-DCS
date: 2026-11-25
subject: Adherence to advisories and vulnerability notes issued by the Indian Computer Emergency Response Team (CERT-In)
to:
  - All Regulated Entities in the International Financial Services Centres (IFSCs)
in_force: immediately
deadlines:
  - due: 2026-12-25
    para: "9"
    rule: 30 days from the circular's date
mentions:
  - 2025-03-10
  - 2026-04-20
```

The circular never prints December 25. It says "within thirty (30) days from the date of this circular", so the reader works the date out and records how.

## Why

Most IFSCA circulars don't stand alone. When we checked in December 2026, 21 of the 40 most recent ones changed, clarified or extended an earlier circular. To know what applies today, you have to follow the chain. This tool keeps track of it.

## The data

Every circular this tool reads goes into [ifsca-circulars](https://github.com/muster-up/ifsca-circulars).

## Not affiliated with IFSCA

This is an independent project by the team behind [Muster](https://musterup.in). It is not affiliated with or endorsed by the International Financial Services Centres Authority. Nothing here is legal advice. Always read the original circular.

## License

[MIT](LICENSE)
