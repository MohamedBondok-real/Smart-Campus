# Official source ingestion checklist

Before indexing a document:
1. Confirm it is hosted by the official Faculty of Computers and Information, Tanta University site or another officially designated source.
2. Record the exact URL, title, publication/effective date, and the regulation version it belongs to.
3. Preserve the original PDF and its checksum.
4. Extract text while retaining page boundaries.
5. Review extraction quality, especially tables, footnotes, and Arabic text.
6. Store chunks with metadata: regulation_version, source_title, source_url, page, effective_date, checksum.
7. Index 2019 and 2023 in separate namespaces/collections.
8. Test retrieval with questions whose answers are known from the source.

Do not mark a passage as authoritative merely because its filename contains a year. Do not invent page numbers or fill gaps with general knowledge.
