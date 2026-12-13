# Dub Digger dataset

This is the [standalone database](https://github.com/leselecta/dubdigger-data/releases) behind [dubdigger.com](https://dubdigger.com).

Dub Digger is a web tool for digging, a curated database centred on dub techno, deep, ambient and experimental artists and labels, based on Discogs data. On the site you type a name, see who they worked with and what labels they released on, then click any of those and keep going. Here you get the same map as a single SQLite file, so you can walk it your own way.

I'm sharing it because the hard part of the project was never the data itself. Discogs gives that away for free. The hard part was deciding where the scene starts and where it stops, and how close each name is to it. That's exactly what you'll find here.

## What's in it

One file per Discogs monthly dump, attached to the [releases](https://github.com/leselecta/dubdigger-data/releases) of this repo. The current one is built from the November 2026 dump:

- **306,532 artists** and **109,524 labels**, with a relevance grade each.
- **1,055,834 releases**, each with the reason it got in.
- **3,975,224 collaborations**, ranked by how many releases two artists share.
- **1,207,616 artist and label links**, with release counts and the years active.

It's 200 MB as SQLite, 70 MB compressed. It's also on [Hugging Face](https://huggingface.co/datasets/Simone-ferraro/dubdigger), as Parquet files you can browse online.

I'm not guaranteeing that this will be regularly updated monthly, but I will do my best to always provide the latest version available.

## How the corpus is put together

In short, so the tables make sense to you:

- **The core:** releases tagged with the core styles (dub techno and deep techno, plus minimal and dub on electronic records, and ambient when it's tagged techno too). The artists behind them and the labels where they make up a good share of the roster become the core.
- **Ingesting logic:** a release joins if it credits a core artist (`channel_a`), or if it's on a core label (`channel_b`). So you get both the people who worked with the scene and the label mates who shared a room with it without ever working together.
- **Grades:** five grades, `very high`, `high`, `medium`, `low` and `none`. For an artist it's how much of their work sits in the core. For a label it's how many in the roster are core artists.
- **Traditions:** Discogs tags alone can't see any cultural influence. By the numbers King Tubby scored the same as the Spice Girls. So nine traditions (roots dub, reggae, Detroit techno, dubstep and UK garage, and a few more) raise an artist to a minimum grade. `lineage` says which one.
- **Curated by hand:** a small number of names are graded by hand, and `override_reason` says why.

If you're into the details, there's a [longer write-up](https://medium.com/design-bootcamp/dub-digger-the-dub-techno-index-c9a75ceea3a6) of how all this came together.

## What's not in it

No Apple previews or covers: I'm allowed to use them on the site, not to share them. No credits, tracklists, formats or bios: they're in the Discogs dump, and anyone can get them there. No search indexes or anything else that only the website needs.

Every id is a Discogs id, so if you need the rest, it joins straight back to the dump and to discogs.com.

## Tables

| table | what's in it |
|---|---|
| `about` | which dump, which version of the site, when it was built, the licence |
| `artists` | id and name |
| `labels` | id and name |
| `releases` | id, title, year, and how it got in: `is_seed`, `channel_a`, `channel_b` |
| `release_artists` | the artist line of each release, as printed |
| `release_labels` | the labels of each release, with the catalogue number |
| `artist_collaborators` | two artists on the same release, both ways round, with `shared_releases` |
| `artist_labels` | each artist on each label, with `release_count`, `first_year`, `last_year` |
| `artist_grades` | the grade and what it stands on (see below) |
| `label_grades` | the grade, `seed_ratio` (the share of the roster that is a core artist) and `seed_releases` |

A few things:

- **`relevance` is the grade the site shows.** `measured` is what the core styles alone said. If they look different, `lineage` or `override_reason` tells you why.
- **`credited_releases` 0 means nobody entered credits**, not that the artist worked alone.
- **Not everyone on a release is in `artists`.** A big compilation names lots of people without making them part of the scene, so `release_artists.name` is there for the ones without a row.
- **Releases with more than 20 people on them don't count as collaborations.** Most of the time, a forty-artist compilation is not people working together. It's people sharing the same release.

The schema itself has comments too: open the file and run `.schema`.

## Quick start

A few example queries for your convenience:

```sh
zstd -d dubdigger-20261101.sqlite.zst
sqlite3 dubdigger-20261101.sqlite
```

Who Mark Ernestus worked with most:

```sql
SELECT a.name, c.shared_releases
FROM artist_collaborators c
JOIN artists a ON a.id = c.collaborator_id
WHERE c.artist_id = (SELECT id FROM artists WHERE name = 'Mark Ernestus')
ORDER BY c.shared_releases DESC
LIMIT 5;
```

Who released the most on Chain Reaction, and how close they are to the core:

```sql
SELECT a.name, g.relevance, al.release_count
FROM artist_labels al
JOIN artists a ON a.id = al.artist_id
JOIN artist_grades g ON g.artist_id = al.artist_id
WHERE al.label_id = (SELECT id FROM labels WHERE name = 'Chain Reaction')
ORDER BY al.release_count DESC
LIMIT 5;
```

Why King Tubby is graded `medium`:

```sql
SELECT a.name, g.relevance, g.measured, g.lineage
FROM artist_grades g
JOIN artists a ON a.id = g.artist_id
WHERE a.name = 'King Tubby';
-- King Tubby | medium | none | roots dub
```

## Limits

It's a beta, like the site. Some grades will look wrong to you, and that's either the data or one of my decisions. Both can be argued with, so feel free to open an issue.

The schema may change from one dump to the next. I'll say so in the release notes when it does.

## Licence

The dataset is licensed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Use it, change it, build on it, just not commercially, and please credit it as:

> Dub Digger dataset by Simone Ferraro (simoneferraro.co.uk), built from Discogs data.

The Discogs data underneath is CC0, and the full dump is free to download from [Discogs](https://data.discogs.com/). Dub Digger is not affiliated with or endorsed by Discogs.

## Thanks

To the amazing Discogs community, who typed in every credit this is built on. And to you, if you do something with it. I'd love to see it.
