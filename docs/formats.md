# Supported document formats

Which file formats lore can extract text and metadata from, and what each one
needs.

lore uses [kreuzberg](https://github.com/kreuzberg-dev/kreuzberg) for document
extraction, so you do not install a tool per format. lore detects the format
from the file extension and MIME type.

## Formats

Every document is assigned a `kind` based on its file extension and MIME
type. Filter by it with `--kind` in `lore search`, `lore topics`, and
`lore docs`. The four kinds are:

### document (default)

PDF, DOCX, PPTX, ODT, ODP, EPUB, RTF, FictionBook (fb2), XLSX, XLS, ODS,
HTML, Markdown, reStructuredText, Org-mode, LaTeX, OPML, images (PNG,
JPEG, TIFF, BMP, GIF, WebP, requires `ocr` feature), Apple iWork
(Keynote, Pages, Numbers, requires `iwork` feature), archives
(<!-- BEGIN GENERATED: format-archive-extensions -->
`zip`, `tar`, `gz`, `bz2`, `xz`, `zst`, `tar.gz`, `tar.bz2`, `tar.xz`, `tar.zip`, `tar.zst`, `tar.zstd`
<!-- END GENERATED: format-archive-extensions -->),
YouTube video transcripts (fetched via `yt-dlp`), and any plain text file
not matched by the other kinds.

### code

Source code files detected by extension:
<!-- BEGIN GENERATED: format-code-extensions -->
`rs`, `py`, `js`, `ts`, `go`, `java`, `c`, `cpp`, `h`, `hpp`, `cs`, `rb`, `sh`, `bash`, `zsh`, `swift`, `kt`, `scala`, `zig`, `lua`, `pl`, `r`, `m`, `php`, `ex`, `erl`, `hs`, `ml`, `clj`, `v`, `sv`, `vhd`, `s`, `asm`, `sql`, `proto`, `thrift`, `graphql`, `tf`, `nix`, `jsx`, `tsx`, `vue`, `svelte`, `css`, `scss`, `less`, `sass`
<!-- END GENERATED: format-code-extensions -->

Also matched by MIME types containing `text/x-`, `x-source`, or `x-script`.
Optionally parsed via tree-sitter (requires `tree-sitter` feature).

### data

Structured data files:
<!-- BEGIN GENERATED: format-data-extensions -->
`json`, `yaml`, `yml`, `toml`, `ini`, `properties`, `csv`, `tsv`, `xml`, `xsd`, `wsdl`, `avro`, `parquet`
<!-- END GENERATED: format-data-extensions -->

### email

Email formats:
<!-- BEGIN GENERATED: format-email-extensions -->
`eml`, `mbox`, `pst`
<!-- END GENERATED: format-email-extensions -->

MSG is also detected via MIME type.

## How it works

1. lore resolves the MIME type from the file extension (with overrides for
   extensions where `mime_guess` returns incorrect types).
2. Binary and rich-text formats (for example PDF, DOCX, HTML, XML, CSV) go through
   kreuzberg, which extracts text content and metadata (title, author, language,
   creation date, tags).
3. Some text formats (HTML, XML, CSV, TSV, RST, Org-mode) are routed through
   kreuzberg despite having `text/*` MIME types, because kreuzberg extracts
   structured content better than raw UTF-8 reading. LaTeX (`.tex`) is
   treated as a binary format (`application/x-latex`) and always goes through
   kreuzberg.
4. Remaining plain text files (for example source code, config files, Markdown)
   are read as UTF-8 directly. Metadata is extracted from frontmatter
   (YAML `---`, TOML `+++`), key-value headers, and heuristic patterns.
   Source extensions whose MIME type is not `text/*` (`.sh` ->
   `application/x-sh`, `.sql` -> `application/x-sql`, `.ts` ->
   `video/vnd.dlna.mpeg-tts`) are read this way too, as long as the
   content is valid UTF-8. Binary payloads sharing such an extension
   still go through kreuzberg.
5. Archives are extracted to a temporary directory and each file inside is
   processed individually.

To change which metadata extractors run per source, see
[Extraction modes](./configuration.md#extraction-modes). To pull metadata
out of text with your own regex, see
[Pipeline transforms](./configuration.md#pipeline-transforms).

## Feature flags

<!-- BEGIN GENERATED: compile-features-formats -->
| Flag | What it adds |
| --- | --- |
| `ocr` (default: on) | OCR for scanned PDFs and images. Builds tesseract from source, requires cmake. |
| `llm` | LLM enrichment: per-chunk quality scoring, summaries, and keyword generation via Ollama, Anthropic, OpenAI, or Bedrock. Enriched fields are indexed and boost search relevance. |
| `iwork` | Apple Keynote, Pages, Numbers |
| `tree-sitter` | Language-aware source code parsing |
<!-- END GENERATED: compile-features-formats -->

## Adding custom text extensions

If lore does not recognize a file extension as text, add it to
`processing.text_extensions` in your config:

```yaml
processing:
  text_extensions:
    - mdx
    - astro
    - svelte
```
