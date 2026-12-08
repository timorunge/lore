# Getting started

Install lore, build your first knowledge base, search it from the
terminal, and serve it to an agent over MCP in about ten minutes.

lore handles extraction and indexing across document formats, so you can
search your knowledge without worrying about which tool opens which file.
Every command here runs in a real terminal against a real project directory.

## Install

See [Install](../README.md#install) in the README for every option and
feature flag. To build with LLM enrichment (topic detection, summaries,
quality scoring):

```bash
cargo install --path . --features llm
```

For tab completion, see [`lore completions`](./cli.md#completions).

You also need a project directory with some documentation. Markdown files
work well for a first pass.

## Initialize a knowledge base

Navigate to the project you want to index:

```bash
cd ~/work/my-project
lore init
```

lore scans your directory, detects documentation folders and README files, and
writes a starter config to `.lore/lore.yaml`:

```text
[+ ] created .lore/lore.yaml
[+ ] detected 2 sources
[i ] review .lore/lore.yaml, then run `lore ingest`
[i ] add .lore/store to your .gitignore
```

The `.lore/store/` directory does not exist yet. lore creates it when you run
`lore ingest`.

If a `.lore/lore.yaml` already exists, `lore init` exits with an error rather
than overwriting it.

## Review the generated config

Open `.lore/lore.yaml`:

```yaml
name: my-project

base_dir: ..

sources:
  - path: ./docs
    glob: "**/*.md"

  - path: ./README.md

  # Git remote detected:
  # - git: https://github.com/user/my-project.git
  #   glob: "**/*.md"
```

Key fields:

- `name`: the label for this knowledge base, shown by `lore info` and in
  MCP server instructions. Change it to something descriptive.

- `base_dir`: the base directory for resolving local source paths. Since
  the config lives in `.lore/`, `base_dir: ..` makes paths like `./docs`
  resolve from the project root instead of from `.lore/`.

- `sources`: a list of document sources. `lore init` only generates `path`
  sources (local files and directories), but you can manually add other
  source types too: `url`, `git`, `sitemap`, `feed`, `s3`, `youtube`,
  `maildir`, `exec`, or `mcp`. The type is determined by which key is
  present. Each source can also carry optional `topic` and `tags` fields.

- `path`: a local file or directory. When pointing at a directory, `glob`
  controls which files are matched. The default glob is `**/*` (all files).

- The commented-out `git` source is a suggestion based on the detected remote
  URL. Uncomment and adjust it if you want to index the repository itself.

If you want to drop sections like "See Also" or "References" from the store,
add a `processing` block:

```yaml
processing:
  drop_sections:
    - See Also
    - References
    - Changelog
```

## Run your first ingest

```bash
lore ingest
```

lore discovers and processes each source, then writes the store to
`.lore/store/`:

```text
[. ] ingesting "my-project" (2 sources, mode: recreate)
[+ ] [1/2] ./docs (path) -- 23 docs, 187 chunks
[+ ] [2/2] ./README.md (path) -- 1 doc, 4 chunks
[i ] 24 documents, 191 chunks in 1.0s -> .lore/store (1.4 MB)
[. ] 24 docs/s, 191 chunks/s, peak mem 53.4 MB, cpu 1.8s
```

lore extracts text from each document, splits it into chunks that respect
heading boundaries, extracts metadata (title, author, language, created
date, topic, tags), and commits the store to disk.

If some documents fail to process, the source line shows `[! ]` instead of
`[+ ]`. Successfully processed documents are still indexed. Each failure is
printed inline with its reason and written to a JSONL log in the cache
directory (see [`lore ingest`](./cli.md#ingest)). Run `lore ingest --dry-run`
to see what would change without writing anything.

If you built lore with `--features llm` and the config has an `llm` block,
`lore enrich` adds topic labels, summaries, keyword tags, and quality
scores to already-indexed documents without re-fetching them. See
[`lore enrich`](./cli.md#enrich).

To check how documents get extracted and chunked before a full ingest, run
`lore preview ./docs`. It never writes to the store, so use it to tune
`max_chunk_chars` or `drop_sections`. See [`lore preview`](./cli.md#preview).

## Inspect the knowledge base

After ingesting, check what is in the store:

```bash
lore info
```

```text
my-project

Store:          .lore/store
Size:           1.4 MB
Kinds:          24 documents
Formats:        md (24)
Sources:        24 local
Languages:      en (24)
Documents:      24
Chunks:         191
Words:          43.2K
Avg/doc:        8 chunks, 1800 words (225 words/chunk)
Created:        2026-05-04T03:21:09Z
Updated:        2026-05-04T03:21:09Z
Last mode:      recreate
Phrase search:  disabled
Version:        lore v0.1.0
```

When topics are configured, a topics block appears below with chunk
counts per topic.

## Search from the terminal

lore includes terminal-native search commands that work directly
against the store:

```bash
lore search "architecture"
```

```text
2 results for "architecture", 1-2/2.

[0] Architecture Overview  (4.32, #1/4)
    docs/architecture.md
    Architecture
    The main components are the API gateway, the processing
    pipeline, and the storage layer...

[1] Design Decisions  (3.87, #2/6)
    docs/design-decisions.md
    Overview
    Key architectural decisions and their rationale...
```

Browse topics and documents:

```bash
lore topics
lore docs --topic "Project Docs"
lore read docs/architecture.md
lore read docs/architecture.md --full  # continuous text, no chunk separators
```

Use `--pager` to pipe long output through an external pager like `less -R`
or `bat`. Use `--no-pager` to disable it when `LORE_PAGER` or `PAGER` is set.

Query and listing commands support `--json` for scripting:

```bash
lore search "auth" --json | jq '.items[].source'
lore docs --json | jq '.items[] | select(.chunk_count > 10)'
```

## Serve to an agent over MCP

Start the MCP server:

```bash
lore serve                               # stdio (default, for MCP clients that launch subprocesses)
lore serve --transport http --port 8080  # streamable HTTP on localhost:8080/mcp
```

### Stdio (subprocess)

The default stdio transport listens on stdin and writes to stdout. Configure
your MCP client to launch it as a subprocess:

```json
{
  "mcpServers": {
    "my-project": {
      "command": "lore",
      "args": ["serve"],
      "env": {
        "LORE_CONFIG": "/absolute/path/to/my-project/.lore/lore.yaml"
      }
    }
  }
}
```

Use an absolute path for `LORE_CONFIG`. MCP clients launch the server as a
subprocess, so relative paths resolve from the client's working directory, not
yours. `~` expansion works in both `LORE_CONFIG` and the `--config` flag.

### Streamable HTTP

For clients that connect over the network (web apps, remote agents, or
multiple concurrent clients):

```bash
lore serve --transport http
```

Point your MCP client at `http://localhost:8080/mcp` (or configure
`--host` / `--port` as needed).

See [MCP](./mcp.md) for the `--config` flag
alternative, multi-instance setups, and the full tool reference.

The server picks up changes when you run `lore ingest` separately, with no
restart or flags needed. Use `--watch` only if you want the server to
monitor source files and re-ingest on its own.

## Add a second source

Suppose you want to add the CNCF Cloud Native Glossary from its public git
repository. Open `.lore/lore.yaml` and add a new source:

```yaml
name: my-project
description: Internal project docs plus CNCF cloud-native terminology.

base_dir: ..

sources:
  - path: ./docs
    glob: "**/*.md"
    topic: Project Docs

  - path: ./README.md
    topic: Project Docs

  - git: https://github.com/cncf/glossary.git
    glob: "content/en/[!_]*.md"
    topic: CNCF Glossary
```

Two changes from the original config:

- Each source now has a `topic` field. Topics let agents filter results with
  `lore_search`'s `topic` parameter and browse by topic with `lore_read_topic`.
- A `description` field was added. lore surfaces this in `lore info` and
  in MCP server instructions so both humans and agents know what the
  knowledge base contains.

Now run ingest again:

```bash
lore ingest
```

```text
[. ] ingesting "my-project" (3 sources, mode: update)
[+ ] [1/3] ./docs (path)
[+ ] [2/3] ./README.md (path)
[+ ] [3/3] https://github.com/cncf/glossary.git (git) -- 214 docs, 891 chunks
[i ] 214 documents, 891 chunks in 9.1s -> .lore/store (8.7 MB)
```

lore clones the glossary repository into the global cache
(`~/Library/Caches/lore/repos/` on macOS, `~/.cache/lore/repos/` on Linux),
then processes only the matching Markdown files. The local `docs/` and
`README.md` sources are unchanged and report zero new documents.

To add an RSS feed instead (for example, the AWS Architecture Blog):

```yaml
  - feed: https://aws.amazon.com/blogs/architecture/feed/
    include: "/blogs/architecture/"
    topic: AWS Architecture Blog
```

The `include` field is a regex that filters which URLs from the feed are
fetched. Without it, lore fetches every link in the feed.

To add a YouTube talk or playlist:

```yaml
  - youtube: https://www.youtube.com/watch?v=wgdBVIX9ifA
    lang: en
    topic: Architecture Talks
```

lore spawns [yt-dlp](https://github.com/yt-dlp/yt-dlp) as a background
process to fetch video metadata and subtitles, so `yt-dlp` must be
installed and on your `PATH`. For playlists and channels, `max_videos`
caps the number of videos processed.

lore can also index Maildir email, the output of your own scripts
(`exec`), S3 buckets, sitemaps, and upstream MCP servers. See
[Source types](./configuration.md#source-types) for each one.

To change how a source is chunked or cleaned up (presets, inline
overrides, pipeline transforms), see
[Processing profiles](./configuration.md#processing-profiles).

## Run an incremental update

lore tracks a content hash for every document. On subsequent ingests, only
documents that have changed are re-processed.

Run ingest after a day or two:

```bash
lore ingest
```

```text
[. ] ingesting "my-project" (3 sources, mode: update)
[+ ] [1/3] ./docs (path)
[+ ] [2/3] ./README.md (path)
[+ ] [3/3] https://github.com/cncf/glossary.git (git)
[i ] 0 documents, 0 chunks in 0.3s -> .lore/store (8.7 MB)
```

Nothing changed, so nothing was re-indexed. If a few docs changed:

```text
[. ] ingesting "my-project" (3 sources, mode: update)
[+ ] [1/3] ./docs (path) -- 2 docs, 17 chunks
[+ ] [2/3] ./README.md (path)
[+ ] [3/3] https://github.com/cncf/glossary.git (git) -- 3 docs, 14 chunks
[i ] 5 documents, 31 chunks in 1.1s -> .lore/store (8.9 MB)
```

lore commits progress to disk every 30 seconds during ingest (configurable
with `processing.commit_interval`). If a long ingest is cancelled mid-run,
the next `lore ingest` resumes from the last commit rather than starting over.

When the store needs more than an incremental update:

```bash
lore ingest --force     # re-process every document without wiping the store
lore ingest --recreate  # drop the store and rebuild (after changing language or phrase_search)
lore maintain check     # diagnose store issues (read-only); see maintain repair and compact
```

To check whether remote sources have new content without re-ingesting:

```bash
lore status --remote
```

This makes lightweight network requests (HEAD, ls-remote, feed/sitemap
XML) and reports added, changed, or deleted items per source.

To keep remote sources (URLs, feeds, git repos) fresh automatically:

```bash
lore watch --interval 3600
```

This re-ingests all sources every hour while also watching local files for
immediate changes.

## Next steps

- Several knowledge bases side by side: see
  [Multiple knowledge bases](./cli.md#multiple-knowledge-bases) and
  [MCP](./mcp.md#multiple-knowledge-bases).
- Tens of thousands of documents: raise `store.writer_heap_mb`,
  `processing.max_chunk_chars`, and `processing.concurrency`. See
  [Performance tuning](./performance.md) for the benchmark and rationale.
  After the first ingest, updates stay fast at any size because lore skips
  unchanged documents.
- Every command and flag: [CLI reference](./cli.md). Every setting:
  [Configuration](./configuration.md). Worked setups:
  [Examples](../examples/).
