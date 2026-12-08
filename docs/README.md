# Documentation

Every lore doc, grouped by what you want to do. The
[project README](../README.md) covers installation and a first search.

<!-- BEGIN GENERATED: doc-index -->

## Start

| Document | Covers |
| --- | --- |
| [Getting started](./getting-started.md) | Install lore, build your first knowledge base, search it from the terminal, and serve it to an agent over MCP in about ten minutes. |

## Use

| Document | Covers |
| --- | --- |
| [CLI reference](./cli.md) | Every lore command and flag, with examples for building, searching, serving, and maintaining a knowledge base from the terminal. |
| [MCP](./mcp.md) | How to serve a lore knowledge base to LLM agents over the [Model Context Protocol](https://modelcontextprotocol.io/), with the full tool and resource reference. |
| [Research](./research.md) | How to use lore as a local search engine for academic papers, research notes, and course materials. |

## Look up

| Document | Covers |
| --- | --- |
| [Configuration reference](./configuration.md) | How to configure lore with a YAML file, and what every setting and source type does. |
| [Supported document formats](./formats.md) | Which file formats lore can extract text and metadata from, and what each one needs. |
| [Security](./security.md) | How lore handles untrusted input, what it protects against, and what it leaves to you. |

## Understand

| Document | Covers |
| --- | --- |
| [Why lore](./why.md) | Why lore is built the way it is: BM25 search, a single binary, and two interfaces (CLI and MCP). |
| [Architecture](./architecture.md) | How lore is put together internally: the modules, the ingest pipeline stages, and how the pieces connect. |
| [Performance tuning](./performance.md) | How lore's ingest pipeline spends its time and which settings to tune for large datasets. |

## Contribute

| Document | Covers |
| --- | --- |
| [Contributing](./contributing.md) | How to set up a development environment, run the quality gates, and submit changes to lore. |

<!-- END GENERATED: doc-index -->

Runnable configs for every source type live in [examples/](../examples/README.md).
