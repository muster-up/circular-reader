# circular-reader

Reads circulars from IFSCA, the regulator for the International Financial Services Centre in GIFT City, and turns each one into clean data you can check.

> Early days. We're building this in the open, starting December 2026. It fetches and reads circulars today, deadlines included. Links to earlier circulars come next.

## What it pulls out

For every circular

- its number and date
- who it applies to
- the subject
- every paragraph, under its own number
- when it comes into force
- deadlines, including ones written as "within thirty (30) days", worked out to a real date
- the earlier circulars it changes or refers to (coming next)

## Try it

You need [uv](https://docs.astral.sh/uv/). To see IFSCA's 10 newest circulars, run

```bash
uvx --from git+https://github.com/muster-up/circular-reader circular-reader fetch
```

Add `--since 2026-11-01` to go further back, and `--download pdfs` to save their PDFs in a folder called `pdfs`. It skips the PDFs you already have, and waits a second between downloads, so IFSCA's site never feels it.

To read one, give it the PDF.

```bash
uvx --from git+https://github.com/muster-up/circular-reader circular-reader read circular.pdf
```

Here's what it shows for the circular of November 25, 2026. In a terminal, dates and references to other circulars show in colour.

```text
╭─  ✓ IFSCA circular  ─────────────────────────────────────────────────────────╮
│                                                                              │
│  Adherence to advisories and vulnerability notes issued by the Indian        │
│  Computer Emergency Response Team (CERT-In)                                  │
│                                                                              │
│  Number    IFSCA-CSD/MSC/05/2026-DCS                                         │
│  Date      25 November 2026                                                  │
│  For       All Regulated Entities in the International Financial Services    │
│            Centres (IFSCs)                                                   │
│  In force  ✓ with immediate effect                                           │
│                                                                              │
╰─────────────────────────────────────────────────────────────── circular.pdf ─╯

1 deadline ─────────────────────────────────────────────────────────────────────

 9  25 December 2026  within thirty (30) days from the date of this circular

10 paragraphs ──────────────────────────────────────────────────────────────────

 1  IFSCA, vide circular dated March 10, 2025, issued the 'Guidelines on Cyber …
 2  The Indian Computer Emergency Response Team (CERT-In), the national agency …
 3  The Guidelines on Cyber Security for MIIs, inter alia, require the MIIs to:…
 4  Accordingly, with a view to strengthening cyber resilience and ensuring tim…
 5  Clauses (b) to (e) of para 4 above shall apply to the advisories and vulner…
 6  REs operating within group-wide security arrangements may rely on group-lev…
 7  REs are also reminded that the Directions issued by CERT-In under Section 7…
 8  Compliance with this circular shall be covered in the annual cyber security…
 9  REs shall put in place the mechanism referred to in para 4(a) above within …
10  This Circular is issued in exercise of the powers conferred by Sections 12 …

Add --full to read every paragraph.
```

Add `--full` to read every paragraph whole, or `--json` to get the same facts as JSON. Anything the reader can't find is left blank, with the reason.

Paragraph 9 never prints a date. The reader works out "within thirty (30) days from the date of this circular" to 25 December 2026, and `--full` shows how. Some deadlines count from an event instead, like "within 7 working days from receipt of the application". Those have no fixed date, so they're listed with their words and no date.

## Why

Most IFSCA circulars don't stand alone. When we checked in December 2026, 21 of the 40 most recent ones changed, clarified or extended an earlier circular. To know what applies today, you have to follow the chain. This tool keeps track of it.

## The data

Every circular this tool reads goes into [ifsca-circulars](https://github.com/muster-up/ifsca-circulars), one file per circular. `circular-reader update` writes them. Each file has the facts on top as YAML for code, then a short page for people, and links to IFSCA's PDF instead of copying its text.

```bash
uvx --from git+https://github.com/muster-up/circular-reader circular-reader update ifsca-circulars --since 2026-01-01
```

It only downloads circulars that don't have a file yet. After a fix to the reader, add `--rewrite` to write every file again, and git shows exactly what the fix changed.

## Not affiliated with IFSCA

This is an independent project by the team behind [Muster](https://musterup.in). It is not affiliated with or endorsed by the International Financial Services Centres Authority. Nothing here is legal advice. Always read the original circular.

## License

[MIT](LICENSE)
