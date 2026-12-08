//! The docs registry (`docs/registry.toml`): one list of user docs that drives the
//! generated index in `docs/README.md` and is checked against the files on disk, the
//! published pages in `schwarzwald/config/subpage.toml` and every relative Markdown link.

use std::collections::BTreeSet;
use std::path::Path;

use anyhow::{Context, Result, bail, ensure};
use serde::Deserialize;

use crate::inject;

const GROUPS: [&str; 5] = ["Start", "Use", "Look up", "Understand", "Contribute"];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Registry {
    doc: Vec<Doc>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Doc {
    path: String,
    group: String,
    #[serde(default)]
    site: bool,
}

#[derive(Deserialize)]
struct Subpage {
    pages: Vec<Page>,
}

#[derive(Deserialize)]
struct Page {
    source: String,
}

pub fn inject_all(repo_root: &Path) -> Result<()> {
    println!("docs:");
    let reg = load(repo_root)?;
    check_disk(repo_root, &reg)?;
    check_site(repo_root, &reg)?;
    inject::inject(
        &repo_root.join("docs/README.md"),
        &[("doc-index", &render_index(repo_root, &reg)?)],
    )?;
    check_links(repo_root)
}

fn load(repo_root: &Path) -> Result<Registry> {
    let path = repo_root.join("docs/registry.toml");
    let text = std::fs::read_to_string(&path)
        .with_context(|| format!("failed to read {}", path.display()))?;
    let reg: Registry = toml::from_str(&text).context("docs/registry.toml")?;
    for d in &reg.doc {
        ensure!(
            GROUPS.contains(&d.group.as_str()),
            "docs/registry.toml: {} has group {:?}, expected one of {GROUPS:?}",
            d.path,
            d.group
        );
    }
    Ok(reg)
}

/// Every doc in `docs/` is registered, and every registered doc exists.
fn check_disk(repo_root: &Path, reg: &Registry) -> Result<()> {
    let listed: BTreeSet<&str> = reg.doc.iter().map(|d| d.path.as_str()).collect();
    let mut on_disk = BTreeSet::new();
    for entry in std::fs::read_dir(repo_root.join("docs"))? {
        let name = entry?.file_name().to_string_lossy().into_owned();
        if name.ends_with(".md") && name != "README.md" {
            on_disk.insert(format!("docs/{name}"));
        }
    }
    let on_disk: BTreeSet<&str> = on_disk.iter().map(String::as_str).collect();
    let missing: Vec<_> = on_disk.difference(&listed).collect();
    let ghosts: Vec<_> = listed.difference(&on_disk).collect();
    ensure!(
        missing.is_empty(),
        "docs/registry.toml: not registered: {missing:?}"
    );
    ensure!(
        ghosts.is_empty(),
        "docs/registry.toml: no such file: {ghosts:?}"
    );
    Ok(())
}

/// The published pages are exactly the README plus the docs marked `site = true`.
fn check_site(repo_root: &Path, reg: &Registry) -> Result<()> {
    let path = repo_root.join("schwarzwald/config/subpage.toml");
    let text = std::fs::read_to_string(&path)
        .with_context(|| format!("failed to read {}", path.display()))?;
    let sub: Subpage = toml::from_str(&text).context("subpage.toml")?;
    let published: BTreeSet<&str> = sub
        .pages
        .iter()
        .map(|p| p.source.as_str())
        .filter(|s| *s != "README.md")
        .collect();
    let marked: BTreeSet<&str> = reg
        .doc
        .iter()
        .filter(|d| d.site)
        .map(|d| d.path.as_str())
        .collect();
    ensure!(
        published == marked,
        "site pages differ from docs/registry.toml site = true: subpage.toml {published:?}, registry {marked:?}"
    );
    Ok(())
}

fn render_index(repo_root: &Path, reg: &Registry) -> Result<String> {
    let mut out = String::new();
    for group in GROUPS {
        let docs: Vec<&Doc> = reg.doc.iter().filter(|d| d.group == group).collect();
        if docs.is_empty() {
            continue;
        }
        out.push_str(&format!(
            "\n## {group}\n\n| Document | Covers |\n| --- | --- |\n"
        ));
        for d in docs {
            let (title, summary) = head(&repo_root.join(&d.path))?;
            let file = d.path.trim_start_matches("docs/");
            out.push_str(&format!("| [{title}](./{file}) | {summary} |\n"));
        }
    }
    out.push('\n');
    Ok(out)
}

/// The H1 and the first paragraph under it, which every doc must have.
fn head(path: &Path) -> Result<(String, String)> {
    let text = std::fs::read_to_string(path)
        .with_context(|| format!("failed to read {}", path.display()))?;
    let mut lines = text.lines();
    let title = lines
        .next()
        .and_then(|l| l.strip_prefix("# "))
        .with_context(|| format!("{}: first line must be the H1", path.display()))?
        .to_owned();
    let para: Vec<&str> = lines
        .skip_while(|l| l.trim().is_empty())
        .take_while(|l| !l.trim().is_empty())
        .collect();
    let first = para.first().copied().unwrap_or_default();
    if para.is_empty() || first.starts_with('#') || first.starts_with('<') || first.starts_with('`')
    {
        bail!(
            "{}: needs a summary paragraph right under the H1",
            path.display()
        );
    }
    Ok((title, para.join(" ").replace('|', "\\|")))
}

/// Relative links in the root docs and `docs/` point at files that exist.
fn check_links(repo_root: &Path) -> Result<()> {
    let mut files: Vec<_> = [
        "README.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "CHANGELOG.md",
    ]
    .iter()
    .map(|f| repo_root.join(f))
    .filter(|p| p.exists())
    .collect();
    for entry in std::fs::read_dir(repo_root.join("docs"))? {
        let p = entry?.path();
        if p.extension().is_some_and(|e| e == "md") {
            files.push(p);
        }
    }
    let mut broken = Vec::new();
    for file in &files {
        let text = std::fs::read_to_string(file)?;
        let dir = file.parent().unwrap_or(repo_root);
        let mut in_fence = false;
        for (n, line) in text.lines().enumerate() {
            if line.trim_start().starts_with("```") {
                in_fence = !in_fence;
            }
            if in_fence {
                continue;
            }
            for target in link_targets(line) {
                let path = target.split('#').next().unwrap_or_default();
                if path.is_empty() || target.contains("://") || target.starts_with("mailto:") {
                    continue;
                }
                if !dir.join(path).exists() {
                    let rel = file.strip_prefix(repo_root).unwrap_or(file);
                    broken.push(format!("{}:{}: {target}", rel.display(), n + 1));
                }
            }
        }
    }
    ensure!(
        broken.is_empty(),
        "broken relative links:\n  {}",
        broken.join("\n  ")
    );
    Ok(())
}

/// Targets of inline links `[text](target)` outside code spans.
fn link_targets(line: &str) -> Vec<&str> {
    let mut out = Vec::new();
    let mut in_code = false;
    let bytes = line.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        match bytes[i] {
            b'`' => in_code = !in_code,
            b']' if !in_code && bytes.get(i + 1) == Some(&b'(') => {
                if let Some(end) = line[i + 2..].find(')') {
                    let t = line[i + 2..i + 2 + end]
                        .split_whitespace()
                        .next()
                        .unwrap_or_default();
                    out.push(t);
                    i += 2 + end;
                }
            }
            _ => {}
        }
        i += 1;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn link_targets_skip_code_spans_and_titles() {
        let cases = [
            ("see [a](./a.md) and [b](b.md#x)", vec!["./a.md", "b.md#x"]),
            ("`[not](x.md)` but [yes](y.md \"t\")", vec!["y.md"]),
            ("no links here", vec![]),
        ];
        for (line, want) in cases {
            assert_eq!(link_targets(line), want, "{line}");
        }
    }
}
