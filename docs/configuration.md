# Configuration reference

How to configure lore with a YAML file, and what every setting and source type
does.

## Most configs need only this

A knowledge base is one YAML file with a name and a list of sources. Run
`lore init` in your project and it writes this for you:

```yaml
# .lore/lore.yaml
name: My Docs

base_dir: ..

sources:
  - path: ./docs
    glob: "**/*.md"
```

That indexes every Markdown file under `docs/`, chunks it by heading
structure, and stores the index in `.lore/store`. Everything else has a
default.

The config lives in a `.lore/` directory at the root of your project:

```text
my-project/
  .lore/
    lore.yaml  # config
    store/     # created by lore ingest
  docs/
  src/
```

Relative paths resolve from the config file's directory. `base_dir: ..`
points local source paths one level up, at the project root, so `./docs`
means `my-project/docs` and not `my-project/.lore/docs`.

What people usually add next:

- A `topic` on each source, so agents can filter by it:
  [fields every source accepts](#fields-every-source-accepts).
- Websites, repositories, feeds, and other remote content:
  [source types](#source-types).
- `processing.drop_sections` to skip boilerplate such as "See also":
  [processing](#processing).
- Different chunking for code and prose:
  [processing profiles](#processing-profiles).
- Defaults for every project on your machine:
  [global config](#global-config).

A complete [annotated example](#annotated-example) with every field closes
this page.

## How configuration works

lore looks for a config file in this order:

1. `-c`/`--config` CLI flag (repeatable)
2. `LORE_CONFIG` environment variable (colon-separated for several
   knowledge bases)
3. The current directory: `.lore/lore.yaml`, `.lore/lore.yml`,
   `lore.yaml`, `lore.yml`

Settings resolve with this precedence (highest wins):

1. `LORE_*` [environment variables](#environment-variables)
2. Project config (`lore.yaml`)
3. [Global config](#global-config) (`~/.config/lore/config.yaml`)
4. Built-in defaults

Misspelled keys fail validation with a suggestion for the field you
probably meant.

## Source types

Each entry under `sources:` is one source. The key that is present decides
its type, and every type key accepts a single string or a list:

```yaml
sources:
  - path: ./docs                     # one local directory
  - url:                             # two web pages
      - https://example.com/a.html
      - https://example.com/b.html
```

<!-- BEGIN GENERATED: enum-source-types -->
| Type | Key | Description |
| --- | --- | --- |
| Local | `path` | Local file(s) or directory(ies). Supports `glob` patterns. Archives (zip, tar, gz) are extracted automatically. |
| Git | `git` | Git repository URL(s). Cloned/fetched to a local cache. `ref` selects a branch, tag, or commit. |
| S3 | `s3` | S3 URI(s) (`s3://bucket/prefix`). Requires the `s3` feature flag. `glob` and `include` filter keys. |
| URL | `url` | Single HTTP/HTTPS URL, or a list of URLs. Archive content types are detected and extracted. |
| Sitemap | `sitemap` | XML sitemap URL(s). Discovers and fetches all listed pages. `include` filters URLs by regex. |
| Feed | `feed` | RSS or Atom feed URL(s). Fetches linked articles. `discard: true` removes old entries on update. |
| YouTube | `youtube` | YouTube video, playlist, or channel URL(s). Fetches transcripts via `yt-dlp`. |
| Maildir | `maildir` | Maildir directory (or directories). Indexes all messages in `new/` and `cur/`. |
| Exec | `exec` | Command(s) to execute. stdout is parsed as JSONL (default) or consumed as raw content. |
| MCP | `mcp` | Upstream MCP server source. Connects to an MCP server and ingests resources and/or tool call results. Requires the `mcp` feature. |
<!-- END GENERATED: enum-source-types -->

### Fields every source accepts

| Field | Purpose |
| --- | --- |
| `topic` | Label for every chunk from this source. Agents and `lore search --topic` filter by it. |
| `tags` | Comma-separated labels for every document from this source. |
| `update` | How the source refreshes on incremental ingests: `auto`, `always`, or `never`. |
| `processing` | A preset name or an inline profile. See [Processing profiles](#processing-profiles). |

#### Update mode

`update` controls how a source refreshes during `lore ingest` without
`--recreate`:

```yaml
sources:
  - git: https://github.com/org/archive-repo
    update: never       # index once, then preserve
    topic: Archive

  - feed: https://blog.example.com/feed.xml
    update: always      # re-fetch the feed on every ingest
    discard: true
```

<!-- BEGIN GENERATED: enum-update-mode -->
| Mode | Behavior |
| --- | --- |
| `auto` | Smart freshness detection: mtime+size for local files, ETags and content hashes for remote sources. This is the default. |
| `always` | Always re-fetch and re-process the source, bypassing all freshness checks. Equivalent to `--force` but scoped to a single source. |
| `never` | Skip the source on incremental ingests once it has been indexed. Existing documents are protected from stale-document cleanup even if the source becomes unreachable. |
<!-- END GENERATED: enum-update-mode -->

A source with `update: never` is still processed on its first ingest, when
the store has no documents from it yet. `--force` and `--recreate` both
override `update: never`.

#### Tags

lore has two independent tag layers, and both are searchable.

Document tags (the `tags` field) come from the source config and from
loaders that produce tags on their own, such as maildir flags. lore merges
them, loader tags first:

```yaml
sources:
  - path: ./docs
    tags: "internal, engineering"      # applied to every document

  - maildir: ~/Mail/INBOX
    tags: "inbox"                      # merged with maildir flags
    # a flagged message gets: "seen, flagged, inbox"
```

LLM tags (the `llm_tags` field) are keywords the LLM writes per chunk. They
exist only when `llm.enrich_chunks.enabled` is `true` (see
[LLM enrichment](#llm)). Config tags need no LLM, and you can use either
layer without the other.

### Local files (`path`)

```yaml
- path: ./docs
  glob: "**/*.md"
  topic: Documentation

- path:                   # several paths in one source
    - ./guides
    - ./runbooks
  glob: "**/*.md"
```

<!-- BEGIN GENERATED: config-source-local -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `path` | string or list | - | Path(s) to files or directories (string or list). Supports `~` and `$VAR` expansion. |
| `glob` | string | - | Glob pattern relative to `path`. Only matching files are ingested (default: `"**/*"`). |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name (`"code"`) or an inline profile object. |
<!-- END GENERATED: config-source-local -->

A path to a single file ingests that file. A directory is walked with
`.gitignore` rules applied, and files are matched against `glob` (default
`**/*`). Archives (zip, tar, tar.gz, tar.bz2, tar.xz, tar.zst) are
extracted and each file inside is processed on its own. Relative paths
resolve from [`base_dir`](#base_dir-and-path-expansion).

### Git repositories (`git`)

```yaml
- git: https://github.com/user/repo
  ref: main
  glob: "**/*.md"
```

<!-- BEGIN GENERATED: config-source-git -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `git` | string or list | - | Repository URL(s) (string or list). Allowed schemes: `https`, `http`, `ssh`, `git`. |
| `ref` | string | - | Branch, tag, or commit to check out. |
| `glob` | string | - | Glob pattern for files to ingest (default: `"**/*.md"`). |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name or an inline profile object. |
<!-- END GENERATED: config-source-git -->

lore clones the repository into the [cache](#cache) (or fetches updates)
and re-processes only when HEAD changes.

lore disables interactive credential prompts (`GIT_TERMINAL_PROMPT=0`), so
set up authentication before `lore ingest`: SSH keys, a Git credential
helper, or a token in the URL (`https://token@host/repo`). Without valid
credentials, git fails at once instead of prompting.

### S3 (`s3`)

Requires a build with `--features s3`.

```yaml
- s3: s3://my-bucket/docs/
  glob: "**/*.pdf"
  include: "/reports/202[1-6]"
  topic: Reports
```

<!-- BEGIN GENERATED: config-source-s3 -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `s3` | string or list | - | S3 bucket URI(s) in `s3://bucket/prefix` format (string or list). |
| `glob` | string | - | Glob pattern for objects to ingest. |
| `include` | string | - | Regex filter applied to object keys. Only matching objects are fetched. |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name or an inline profile object. |
<!-- END GENERATED: config-source-s3 -->

lore lists the objects under the prefix, filters them by `glob` and
`include`, and downloads each one. Credentials come from the standard AWS
chain (environment variables, profiles, IAM roles). Objects with an
unchanged ETag are skipped on update ingests and served from the local
cache.

### Web pages (`url`)

```yaml
- url: https://example.com/guide.html
  topic: Guides

- url:
    - https://example.com/page1.html
    - https://example.com/page2.html
```

<!-- BEGIN GENERATED: config-source-url -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `url` | string or list | - | One or more HTTP/HTTPS URLs to fetch (string or list). |
| `headers` | map | `{}` | HTTP headers for requests. Values support `${LORE_*}` env var expansion. |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name or an inline profile object. |
<!-- END GENERATED: config-source-url -->

If the response content type is an archive, lore extracts it and indexes
its contents.

### HTTP headers and authentication

`url`, `sitemap`, and `feed` sources accept a `headers` map. Values expand
`$VAR` and `${VAR}`, but only for variables with the `LORE_` prefix, so a
config cannot leak unrelated secrets from your environment:

```yaml
- sitemap: https://internal.docs.corp/sitemap.xml
  headers:
    Authorization: "Bearer ${LORE_DOCS_TOKEN}"
  topic: internal-docs
```

lore sends the headers on every request for that source (discovery and
content), but not to `robots.txt`. Git and S3 sources do not take
`headers`: git uses your credential helpers and SSH keys, and S3 uses the
AWS credential chain.

### Sitemaps (`sitemap`)

```yaml
- sitemap: https://example.com/sitemap.xml
  include: "/docs/"
```

<!-- BEGIN GENERATED: config-source-sitemap -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `sitemap` | string or list | - | XML sitemap URL(s) (string or list). |
| `include` | string | - | Regex filter applied to discovered URLs. Only matching URLs are fetched. |
| `headers` | map | `{}` | HTTP headers for requests. Values support `${LORE_*}` env var expansion. |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name or an inline profile object. |
<!-- END GENERATED: config-source-sitemap -->

lore reads every URL in the sitemap, including nested sitemaps, and fetches
the pages that match `include`.

### Feeds (`feed`)

RSS and Atom both work.

```yaml
- feed: https://example.com/rss.xml
  include: "/blog/"
  discard: true
```

<!-- BEGIN GENERATED: config-source-feed -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `feed` | string or list | - | RSS/Atom feed URL(s) (string or list). |
| `include` | string | - | Regex filter applied to entry URLs. Only matching entries are fetched. |
| `discard` | bool | `false` | Remove documents from the index when their entries disappear from the feed (default: false). |
| `headers` | map | `{}` | HTTP headers for requests. Values support `${LORE_*}` env var expansion. |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name or an inline profile object. |
<!-- END GENERATED: config-source-feed -->

lore fetches the articles the feed links to. Without `include`, it fetches
every link. With `discard: true`, entries that drop out of the feed are
removed from the index on the next update ingest.

### YouTube transcripts (`youtube`)

Requires [yt-dlp](https://github.com/yt-dlp/yt-dlp) on your `PATH`.

```yaml
- youtube: https://www.youtube.com/watch?v=JZfJTSlhOXM
  lang: en
  topic: Talks

- youtube: https://www.youtube.com/@example-channel
  max_videos: 20
```

<!-- BEGIN GENERATED: config-source-youtube -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `youtube` | string or list | - | YouTube video, playlist, or channel URL(s) (string or list). |
| `lang` | string | `"en"` | Transcript language code (default: `"en"`). |
| `include` | string | - | Regex filter applied to video titles. Only matching videos are processed. |
| `max_videos` | int | `50` | Maximum videos to fetch from a playlist or channel (default: 50). |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name or an inline profile object. |
<!-- END GENERATED: config-source-youtube -->

Accepts video, playlist, and channel URLs (`/@handle`, `/channel/`,
`/c/`). lore runs `yt-dlp` as a subprocess for metadata, playlist
discovery, and subtitles instead of calling YouTube's APIs, so `yt-dlp`
absorbs protocol changes.

Manual captions win over auto-generated ones. `lang` matches exactly, then
by prefix (`en` matches `en-US`). With no match, lore takes any language
the video has. Each
transcript starts with a header holding the title, author, tags, and the
start of the description.

Update ingests skip videos already in the store. Use `--force` to fetch
every transcript again.

### Maildir email (`maildir`)

```yaml
- maildir:
    - ~/Mail/INBOX
    - ~/Mail/Archive
  topic: Email
```

<!-- BEGIN GENERATED: config-source-maildir -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `maildir` | string or list | - | Path(s) to Maildir root directories (string or list). Supports `~` and `$VAR` expansion. |
| `skip_trashed` | bool | `true` | Skip messages with the Trashed (`T`) flag (default: true). |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name or an inline profile object. |
<!-- END GENERATED: config-source-maildir -->

Indexes messages in the [Maildir](https://cr.yp.to/proto/maildir.html)
layout: each directory needs `cur/` or `new/`, and `tmp/` is ignored.
Flag changes alone (for example marking a message read) do not trigger
re-indexing. Active flags (seen, replied, flagged, draft, passed) become
document tags. Freshness uses mtime and size, like local files.

For `.eml`, `.mbox`, and `.pst` files, use a `path` source instead: the
maildir source is only for the Maildir directory layout.

### Command output (`exec`)

Use `exec` when your data lives in a database, an API, or a format lore
does not read natively. lore runs each command with `sh -c`, stdin
closed, in the directory you start lore from (or `dir`).

```yaml
# JSONL (default): each stdout line is one document
- exec: python3 scripts/export-kb.py
  topic: Wiki

# raw: all of stdout is one document
- exec: ./scripts/export-config.sh
  output: raw
  source_key: exported-config
  format: yaml

# options
- exec: ./scripts/fetch.sh
  dir: ..
  timeout_secs: 120
  env:
    BASE_URL: https://api.example.com
```

In JSONL mode each non-empty line is a JSON object with a stable `source`
key and the `content`. Optional fields: `title`, `author`, `lang`,
`created_at`, `tags`, `format`, `kind`.

```python
#!/usr/bin/env python3
import json

pages = {"kb/setup": "To get started...", "kb/faq": "Questions..."}
for source, content in pages.items():
    print(json.dumps({"source": source, "content": content}))
```

<!-- BEGIN GENERATED: config-source-exec -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `exec` | string or list | - | Shell command(s) to run via `sh -c` (string or list). |
| `output` | string | - | Output mode: `jsonl` (default) or `raw`. In `raw` mode the entire stdout becomes a single document. |
| `source_key` | string | - | Stable identity key used as the document `source` in `raw` mode. Defaults to the command string when omitted. Ignored in `jsonl` mode. |
| `format` | string | - | Format hint for the document content (for example `"md"`, `"txt"`). In `raw` mode this tells the extractor how to parse the content. In `jsonl` mode it applies to every line that omits the `format` field. |
| `dir` | string | - | Working directory override (default: config base dir). Supports `~` and `$VAR`. |
| `env` | map | - | Extra environment variables passed to the subprocess. |
| `timeout_secs` | int | - | Per-source timeout in seconds (default: `processing.extraction_timeout_secs`). |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name or an inline profile object. |
| `max_output_bytes` | int | - | Maximum bytes to read from stdout (default: 10 MiB). Commands that exceed this limit fail with an error; raise this value or narrow the command if needed. |
<!-- END GENERATED: config-source-exec -->

In raw mode the document `source` defaults to the command string. Set
`source_key` for a stable key, and leave it out when one source lists
several raw commands, so each keeps its own identity.

Invalid JSONL lines, and lines without `source` or `content`, are logged
and skipped. Empty raw output, a non-zero exit, or a timeout fails the
whole source. lore runs the command on every ingest and re-indexes only
documents whose content hash changed. Use `--force` to re-index all of them.

### Upstream MCP servers (`mcp`)

Requires the `mcp` feature (on by default).

```yaml
# every resource from a stdio server
- mcp: npx -y @internal/wiki-mcp-server
  resources: all
  topic: internal-wiki

# explicit tool calls
- mcp: npx -y @aws/docs-mcp-server
  tools:
    - name: search_docs
      args: { query: "lambda best practices", limit: 50 }

# HTTP transport with a bearer token
- mcp: http://internal-kb.corp:8080/mcp
  transport: http
  token: "${LORE_KB_TOKEN}"
  resources: all

# another lore knowledge base
- mcp: lore serve -c /path/to/other/.lore/lore.yaml
  resources: all
  tags: "upstream, imported"
```

<!-- BEGIN GENERATED: config-source-mcp -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `mcp` | string | - | Server command (stdio) or URL (http). |
| `transport` | string | - | Transport protocol: `stdio` (default) or `http`. |
| `resources` | any | - | Resource discovery mode: `"all"` to auto-discover, or a list of specific resource URIs. |
| `tools` | list of objects | - | Explicit tool calls to invoke on the upstream server. |
| `env` | map | - | Extra environment variables passed to the stdio subprocess. |
| `token` | string | - | Bearer token for HTTP transport. Supports `${LORE_*}` env var expansion. |
| `timeout_secs` | int | - | Per-session timeout in seconds (default: `processing.extraction_timeout_secs`). |
| `update` | string | - | Update mode: auto, always, or never (default: auto). |
| `topic` | string | - | Topic label applied to all chunks from this source. |
| `tags` | string | - | Comma-separated tags applied to all documents from this source. |
| `processing` | string or object | - | Processing override: a preset name or an inline profile object. |
<!-- END GENERATED: config-source-mcp -->

`resources: all` calls `list_resources` and reads everything, which suits
wikis and documentation servers. A list of URIs reads only those. `tools`
calls the named tools with your arguments, for servers that expose only
tools. One source can combine both.

`transport: stdio` (the default) spawns the command. `transport: http`
connects over Streamable HTTP, with `token` sent as a bearer token. Change
detection uses content hashes, and `--force` re-indexes everything.

## Processing

The `processing` block controls extraction and chunking for all sources.
The two settings people change most are chunk size and dropped sections:

```yaml
processing:
  max_chunk_chars: 1600
  drop_sections:
    - References
    - See also
  text_extensions:          # read these as plain text
    - mdx
    - astro
```

<!-- BEGIN GENERATED: config-processing -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `extract` | string | `"auto"` | Metadata extraction mode: auto, builtin, kreuzberg, or none. |
| `max_chunk_chars` | int | `1600` | Maximum characters per chunk (passed to kreuzberg). |
| `min_chunk_chars` | int | `30` | Merge chunks shorter than this into the next chunk. |
| `drop_sections` | list of strings | `[]` | Drop chunks under these section headings (case-insensitive). |
| `pipeline` | list of objects | `[]` | Ordered content/metadata transform pipeline. |
| `max_file_mb` | int | `50` | Maximum file size in MB. Files larger than this are skipped. |
| `max_archive_files` | int | `5000` | Maximum number of files extracted from a single archive (default: 5,000). |
| `max_archive_mb` | int | `2048` | Maximum total decompressed size of an archive in MB (default: 2,048 = 2 GB). |
| `extraction_timeout_secs` | int | `120` | Timeout in seconds for file content extraction (default: 120). |
| `commit_interval` | int | `30` | Seconds between automatic commits during ingest (default: 30). Commits persist progress so cancelled ingests can resume. Set to 0 to commit only at the end. |
| `concurrency` | int | half cores | Maximum number of parallel chunking threads (default: half of available cores, min 2). |
| `text_extensions` | list of strings | `null` | Treat files with these extensions as plain text, bypassing kreuzberg extraction. |
| `content_filter` | object | see below | Content filtering for document extraction (headers, footers, repeating text, watermarks). Controls what kreuzberg strips from extracted content. |
| `presets` | map | `{}` | Named processing presets, reusable via per-source `processing: "name"`. |
<!-- END GENERATED: config-processing -->

`content_filter` controls the page furniture kreuzberg strips from
documents such as PDFs. Leave it out to keep kreuzberg's defaults:

<!-- BEGIN GENERATED: config-content-filter -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `include_headers` | bool | `false` | Include running headers in extracted text (default: false). |
| `include_footers` | bool | `false` | Include running footers in extracted text (default: false). |
| `strip_repeating_text` | bool | `true` | Strip text that repeats across a supermajority of pages (default: true). Disable if brand names or repeated headings are incorrectly removed from PowerPoint-exported PDFs. |
| `include_watermarks` | bool | `false` | Include watermark text in extracted output (default: false). |
<!-- END GENERATED: config-content-filter -->

To try settings before a full ingest, run `lore preview` on a path. It
never writes to the store (see [`lore preview`](./cli.md#preview)).

Changing `extract`, `pipeline`, or `presets` without touching the source
files needs `lore ingest --force` to take effect. `--recreate` rebuilds
from scratch.

### Processing profiles

A profile lets one source deviate from the global `processing` block.
Name it once under `presets` when several sources share it, or write it
inline on a single source:

```yaml
sources:
  - path: ./src
    glob: "**/*.rs"
    processing: code         # named preset

  - path: ./data
    glob: "**/*.csv"
    processing:              # inline profile
      extract: none
      max_chunk_chars: 4000

  - path: ./docs             # no processing key: global defaults

processing:
  presets:
    code:
      extract: none
      max_chunk_chars: 800
      pipeline:
        - type: strip_lines
          first: 5
        - type: extract_builtin
```

<!-- BEGIN GENERATED: config-processing-profile -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `extract` | string | `"auto"` | Metadata extraction mode: auto, builtin, kreuzberg, or none. |
| `max_chunk_chars` | int | `1600` | Maximum characters per chunk (passed to kreuzberg). |
| `min_chunk_chars` | int | `30` | Merge chunks shorter than this into the next chunk. |
| `drop_sections` | list of strings | `[]` | Drop chunks under these section headings (case-insensitive). |
| `pipeline` | list of objects | `[]` | Ordered content/metadata transform pipeline. |
<!-- END GENERATED: config-processing-profile -->

A profile is complete on its own: fields it does not set take the defaults
in this table, not the values from the global `processing` block. Only a
source without a `processing` key inherits the global block. lore never
merges pipelines: a profile's `pipeline` replaces the global one.

### Extraction modes

`extract` decides how lore collects metadata such as title, author, and
date. Text files are always read directly. The mode only changes which
metadata extractors run:

<!-- BEGIN GENERATED: enum-extract-mode-detail -->
| Mode | Text files | Binary files |
| --- | --- | --- |
| `auto` | Builtin metadata extraction | Kreuzberg metadata + builtin extraction + merge |
| `builtin` | Builtin metadata extraction only | Builtin metadata extraction only (kreuzberg not called) |
| `kreuzberg` | No metadata extraction | Kreuzberg full extraction (document parsing + metadata) |
| `none` | No metadata extraction | No metadata extraction; use `extract_builtin` in a pipeline for explicit control |
<!-- END GENERATED: enum-extract-mode-detail -->

`auto` suits most knowledge bases. Pair `none` with a pipeline
`extract_builtin` step when extraction has to run after other transforms.

### Pipeline transforms

`pipeline` is an ordered list of transforms that runs on each document
after loading, globally or in a profile:

```yaml
processing:
  pipeline:
    - type: strip_lines        # drop a 3-line header and last line
      first: 3
      last: 1
    - type: replace_text       # remove a banner
      pattern: '(?m)^CONFIDENTIAL.*$'
      replacement: ""
    - type: extract_metadata   # first capture group becomes the author
      pattern: '^Author:\s*(.+)$'
      field: author
    - type: extract_builtin    # built-in heuristics on the cleaned text
```

<!-- BEGIN GENERATED: enum-transform-types -->
| Type | Fields | Effect |
| --- | --- | --- |
| `strip_lines` | `first`, `last` | Strip leading and/or trailing lines from content. |
| `replace_text` | `pattern`, `replacement` | Regex find-and-replace on content. |
| `extract_builtin` | (none) | Run builtin metadata extraction (YAML frontmatter, org-mode, RFC headers, heuristics) on current content. First-wins: only fills empty fields. Useful with `extract: none` to control when extraction runs in the pipeline. |
| `extract_metadata` | `pattern`, `field` | Custom regex metadata extraction. First-wins per field. |
<!-- END GENERATED: enum-transform-types -->

Where the pipeline sits in ingest:

```text
load and extract (per `extract` mode)
  -> freshness check (unchanged documents stop here)
  -> pipeline transforms, in order
  -> content hash
  -> chunking (max_chunk_chars, drop_sections)
  -> merge small chunks (min_chunk_chars)
  -> store
```

## Store

Where the index lives and how it is built:

```yaml
store:
  path: ./store            # relative to the config file
  language: german         # stemming and stop words
```

<!-- BEGIN GENERATED: config-store -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `path` | string | `"./store"` | Store directory path, relative to the config file (default: `"./store"`). |
| `writer_heap_mb` | int | `256` | Tantivy writer heap size in MB (default: 256). Divided across indexing threads. Larger values reduce segment flushes and speed up bulk ingests at the cost of higher memory use. |
| `phrase_search` | bool | `false` | Enable phrase query support (default: false). When false, uses `WithFreqs` instead of `WithFreqsAndPositions`, reducing index size ~18% and speeding up indexing. Exact phrase queries (`"like this"`) do not work, and BM25 ranking is unaffected. Only takes effect on `--recreate` or first-time store creation. |
| `language` | string | `"english"` | Stemming and stop-word language (default: english). Only takes effect on `--recreate` or first-time store creation. |
| `doc_store_cache_blocks` | int | `500` | Tantivy document store LRU cache size in 16 KB blocks (default: 500). Higher values trade memory for faster random-access reads. |
<!-- END GENERATED: config-store -->

`language` and `phrase_search` only apply when the store is created. Run
`lore ingest --recreate` after changing them.

## Fetch

HTTP behavior for `url`, `sitemap`, and `feed` sources:

```yaml
fetch:
  delay: 1.0               # be gentler with one host
  user_agent: "my-bot/1.0"
```

<!-- BEGIN GENERATED: config-fetch -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `delay` | float | `0.5` | Seconds between requests to the same host (default: 0.5). |
| `concurrency` | int | half cores | Maximum parallel HTTP requests (default: half of available cores). |
| `timeout` | float | `30` | HTTP request timeout in seconds (default: 30.0). |
| `download_timeout` | int | `600` | Total timeout for streaming downloads in seconds (default: 600). |
| `max_retries` | int | `3` | Maximum retry attempts for rate-limited (429/503) responses (default: 3). |
| `respect_robots` | bool | `true` | Honour robots.txt rules (default: true). |
| `user_agent` | string | - | Custom User-Agent header for HTTP requests. When `None`, uses lore's built-in agent string. |
| `prefer_markdown` | bool | `true` | Request Markdown via the Accept header (Cloudflare "Markdown for Agents"). When true, sends `Accept: text/markdown, text/html;q=0.9, */*;q=0.8`. |
| `cache_ttl` | float | `3600` | Cache TTL in seconds; `None` disables caching (default: 3600). |
| `max_download_mb` | int | `50` | Maximum HTTP response/download size in MB (default: 50). |
<!-- END GENERATED: config-fetch -->

With `prefer_markdown` on, sites behind Cloudflare's
[Markdown for Agents](https://developers.cloudflare.com/fundamentals/reference/markdown-for-agents/)
return Markdown instead of HTML, often about 80% smaller. Other sites
return HTML as before.

## LLM

Optional enrichment: topic labels, document summaries, and per-chunk
summaries, keywords, and quality scores. `lore ingest` uses it while
indexing and `lore enrich` adds it to documents already in the store. It
needs a build with the `llm` feature:

```bash
cargo install --locked --path cli --features llm
```

Without that feature, an `llm` block fails validation at startup.

```yaml
llm:
  provider: ollama         # ollama, anthropic, openai, or bedrock
  detect_topics:
    enabled: true
  enrich_chunks:
    enabled: true
```

<!-- BEGIN GENERATED: config-llm -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `provider` | string | - | LLM provider; auto-detected from available credentials when `None`. |
| `bedrock_model` | string | `"anthropic.claude-haiku-4-5-20251001-v1:0"` | Model ID for AWS Bedrock. |
| `anthropic_model` | string | `"claude-haiku-4-5-20251001"` | Model ID for the Anthropic API. |
| `openai_model` | string | `"gpt-4o-mini"` | Model ID for the OpenAI-compatible API. |
| `ollama_model` | string | `"llama3.2"` | Model ID for the local Ollama instance. |
| `ollama_url` | string | `"http://localhost:11434"` | Base URL for the local Ollama instance. Defaults to `http://localhost:11434` when the `llm` block is present. |
| `timeout_secs` | int | `120` | Total request timeout in seconds for LLM API calls (default: 120). |
| `connect_timeout_secs` | int | `10` | TCP connect timeout in seconds for LLM API calls (default: 10). |
<!-- END GENERATED: config-llm -->

Each task is off until you enable it.

`detect_topics` assigns a topic label to documents:

<!-- BEGIN GENERATED: config-llm-detect-topics -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `enabled` | bool | `false` | Enable LLM topic detection (default: false). |
| `max_tokens` | int | `50` | Maximum tokens for the LLM response (default: 50). |
| `max_content_chars` | int | `1500` | Maximum document characters sent to the LLM (default: 1500). |
| `prompt` | string | - | Custom system prompt override for topic detection. |
<!-- END GENERATED: config-llm-detect-topics -->

`summarize_docs` writes a document-level summary:

<!-- BEGIN GENERATED: config-llm-summarize-docs -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `enabled` | bool | `false` | Enable LLM document summarization (default: false). |
| `max_tokens` | int | `150` | Maximum tokens for the LLM response (default: 150). |
| `max_content_chars` | int | `4000` | Maximum document characters sent to the LLM (default: 4000). |
| `prompt` | string | - | Custom system prompt override for document summarization. |
<!-- END GENERATED: config-llm-summarize-docs -->

`enrich_chunks` writes per-chunk summaries, keyword tags, and quality
scores:

<!-- BEGIN GENERATED: config-llm-enrich-chunks -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `enabled` | bool | `false` | Enable LLM enrichment (summaries, tags, quality scoring) (default: false). |
| `quality_threshold` | float | `0.3` | Minimum quality score (0.0--1.0) for a document to be enriched. |
| `concurrency` | int | half cores | Maximum parallel LLM requests (default: half of available cores). |
| `max_tokens` | int | `200` | Maximum tokens for the LLM response (default: 200). |
| `max_content_chars` | int | `2000` | Maximum document characters sent to the LLM (default: 2000). |
| `prompt` | string | - | Custom system prompt override for enrichment. |
<!-- END GENERATED: config-llm-enrich-chunks -->

## base_dir and path expansion

`base_dir` sets where local `path` sources resolve from. It is itself
relative to the config file's directory, and defaults to `.`:

| Value | Local source paths resolve from |
| --- | --- |
| *(omitted)* | The config file's directory |
| `..` | Its parent, the project root when the config is in `.lore/` |
| `/absolute/path` | That directory |

`base_dir` affects local `path` sources only. `store.path` always resolves
from the config file's directory. Exec commands run in the directory you
start lore from, and a relative exec `dir` resolves from there too.

Local paths, `maildir` paths, `store.path`, `base_dir`, and exec `dir`
expand `~` to your home directory and `$VAR` or `${VAR}` to environment
variables.

## Global config

A global config holds user-level defaults for every project on the
machine, such as your LLM provider or fetch politeness. Create it with
`lore init --global`:

```yaml
# ~/.config/lore/config.yaml
fetch:
  concurrency: 4
  delay: 1.0

store:
  writer_heap_mb: 512

llm:
  provider: ollama
  ollama_url: http://gpu-box:11434
```

It lives at `$XDG_CONFIG_HOME/lore/config.yaml`, which is
`~/.config/lore/config.yaml` on macOS and Linux unless you set
`XDG_CONFIG_HOME`, and at `%APPDATA%\lore\config.yaml` on Windows. Set
`LORE_GLOBAL_CONFIG` to use another path.

<!-- BEGIN GENERATED: config-global -->
| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `store` | object | - | Default store tuning parameters. |
| `processing` | object | - | Default processing parameters. |
| `fetch` | object | - | Default HTTP fetch behavior. |
| `llm` | object | - | Default LLM provider and model configuration. |
<!-- END GENERATED: config-global -->

Project fields (`name`, `description`, `base_dir`, `sources`) are rejected.
Within each block, a global value applies only where the project config
does not set that field.

## Environment variables

Environment variables override both config files.

| Variable | Overrides | Type |
| --- | --- | --- |
| `LORE_CONFIG` | `--config` | path, colon-separated for several knowledge bases |
| `LORE_GLOBAL_CONFIG` | global config location | path |
| `LORE_STORE_PATH` | `store.path` | path |
| `LORE_STORE_WRITER_HEAP_MB` | `store.writer_heap_mb` | integer |
| `LORE_STORE_PHRASE_SEARCH` | `store.phrase_search` | `true` or `false` |
| `LORE_STORE_DOC_STORE_CACHE_BLOCKS` | `store.doc_store_cache_blocks` | integer |
| `LORE_FETCH_DELAY` | `fetch.delay` | seconds |
| `LORE_FETCH_CONCURRENCY` | `fetch.concurrency` | integer |
| `LORE_FETCH_TIMEOUT` | `fetch.timeout` | seconds |
| `LORE_FETCH_CACHE_TTL` | `fetch.cache_ttl` | seconds |
| `LORE_MAX_CHUNK_CHARS` | `processing.max_chunk_chars` | integer |
| `LORE_MIN_CHUNK_CHARS` | `processing.min_chunk_chars` | integer |
| `LORE_MAX_FILE_MB` | `processing.max_file_mb` | integer |
| `LORE_CACHE_DIR` | [cache](#cache) root | absolute path |
| `LORE_SERVE_TOKEN` | `lore serve --token` | string |
| `LORE_PAGER`, `PAGER` | pager for `read` and `preview` | command |
| `LORE_NO_DRIFT` | turns off the ingest animation | any value |
| `RUST_LOG` | log filter, for example `debug` | filter string |

## Cache

lore keeps one cache for all knowledge bases: HTTP responses, git clones,
and extracted archives. It lives in `~/Library/Caches/lore` on macOS and
`~/.cache/lore` on Linux. Set `LORE_CACHE_DIR` to an absolute path to move
it.

<!-- BEGIN GENERATED: cache-subdirs -->
| Directory | Contents |
| --- | --- |
| `archives/` | Extracted archive contents. |
| `http/` | HTTP responses with ETag/Last-Modified support. |
| `logs/` | Ingest failure logs. |
| `repos/` | Bare clones of git repositories. |
| `tmp/` | Temporary files (cleaned up automatically). |
<!-- END GENERATED: cache-subdirs -->

Clear it with `lore maintain clean`, or one scope at a time, for example
`lore maintain clean http` (see [`maintain clean`](./cli.md#maintain-clean)).

## Annotated example

Every field with its default. Copy only what you need.

```yaml
name: My Knowledge Base
description: Shown in lore info and in the MCP server instructions

base_dir: ..                  # default: "."

sources:
  - path: ./docs
    glob: "**/*.md"           # default: **/*
    topic: Architecture
  - url: https://example.com/guide.html
    headers:
      Authorization: "Bearer ${LORE_API_TOKEN}"
  - git: https://github.com/user/repo
    ref: main
    glob: "**/*.md"           # default: **/*.md
  - sitemap: https://example.com/sitemap.xml
    include: "/docs/"
  - feed: https://example.com/rss.xml
    discard: false
  - s3: s3://my-bucket/prefix # needs --features s3
    glob: "**/*.pdf"
  - youtube: https://www.youtube.com/watch?v=JZfJTSlhOXM
    lang: en
  - maildir: ~/Mail/INBOX
  - exec: ./scripts/fetch-docs.sh
  - mcp: npx -y @internal/wiki-mcp-server
    resources: all

store:
  path: ./store
  writer_heap_mb: 256
  phrase_search: false
  language: english
  doc_store_cache_blocks: 500 # 16 KB blocks, 500 = 8 MB

processing:
  extract: auto               # auto, builtin, kreuzberg, or none
  max_chunk_chars: 1600
  min_chunk_chars: 30
  max_file_mb: 50
  max_archive_files: 5000
  max_archive_mb: 2048
  extraction_timeout_secs: 120
  concurrency: 4              # default: half the CPU cores, 2 to 32
  commit_interval: 30         # seconds, 0 = only at the end
  drop_sections: []
  text_extensions: []
  content_filter:
    include_headers: false
    include_footers: false
    strip_repeating_text: true
    include_watermarks: false
  pipeline: []
  presets: {}

fetch:
  delay: 0.5
  concurrency: 4              # default: half the CPU cores, 2 to 32
  timeout: 30.0
  download_timeout: 600
  max_retries: 3
  respect_robots: true
  user_agent: "my-bot/1.0"    # default: lore's own agent string
  prefer_markdown: true
  cache_ttl: 3600.0           # null disables the cache
  max_download_mb: 50

llm:                          # needs --features llm
  provider: ollama            # default: detected from credentials
  ollama_model: llama3.2
  ollama_url: http://localhost:11434
  anthropic_model: claude-haiku-4-5-20251001
  openai_model: gpt-4o-mini
  bedrock_model: anthropic.claude-haiku-4-5-20251001-v1:0
  timeout_secs: 120
  connect_timeout_secs: 10
  detect_topics:
    enabled: false
    max_tokens: 50
    max_content_chars: 1500
  summarize_docs:
    enabled: false
    max_tokens: 150
    max_content_chars: 4000
  enrich_chunks:
    enabled: false
    quality_threshold: 0.3
    concurrency: 4            # default: half the CPU cores, 2 to 32
    max_tokens: 200
    max_content_chars: 2000
```
