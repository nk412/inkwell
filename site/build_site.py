#!/usr/bin/env python3
"""Build the Inkwell guide as a static site for GitHub Pages. Vanilla Python 3.8+.

    python3 site/build_site.py [--out _site] [--base-url URL] [--repo-url URL]

Writes into the output folder:
    index.html        the guide, built from site/index.src.html by build.py
    llms.txt          an index of the published files (llmstxt.org)
    DESIGN.md, rules.md, components/*.md
                      the system as plain markdown, at stable addresses
    inkwell-full.md   the whole system in one file (build.py export), also as llms-full.txt
    inkwell.zip       the toolkit, which unzips to an inkwell/ folder

The component catalogue, icon grid, page types and file sizes on the page are read from the
system itself, so the guide cannot drift from it. Any build warning fails the run.
"""
import argparse
import contextlib
import html
import io
import re
import shutil
import sys
import zipfile
from pathlib import Path

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402  (the Inkwell builder, one folder up)

DEFAULT_REPO = "https://github.com/nk412/inkwell"
TOOLKIT = ["build.py", "DESIGN.md", "rules.md", "assets", "components", "templates"]
DESCRIPTION = ("Inkwell is a design system for single-file HTML pages, with a Python builder that adds "
               "the CSS, scripts and page chrome.")


def pages_url(repo_url):
    """https://github.com/OWNER/REPO -> https://OWNER.github.io/REPO, the usual GitHub Pages address."""
    m = re.match(r"https://github\.com/([^/]+)/([^/]+?)/?$", repo_url)
    if not m:
        return ""
    owner, repo = m.group(1), m.group(2)
    if repo.lower() == f"{owner.lower()}.github.io":
        return f"https://{repo.lower()}"
    return f"https://{owner.lower()}.github.io/{repo}"


def inline_md(text):
    """Escape text and turn `code` spans into <code>."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(text, quote=False))


def component_rows(entries):
    return "\n".join(
        f'      <tr><td class="mono">{html.escape(key)}</td><td class="mono">{html.escape(mod)}</td>'
        f"<td>{inline_md(desc)}</td></tr>"
        for key, mod, desc, _ in entries)


def icon_names():
    return re.findall(r'<symbol id="i-([\w-]+)"', build.read(build.ASSETS / "icons.svg"))


def icon_grid(names):
    return "\n".join(f'  <li>{{{{icon:{n}}}}}<span class="mono">{n}</span></li>' for n in names)


def type_options():
    return "\n".join(
        f'<option value="{k}"{" selected" if k == "report" else ""} title="{html.escape(v)}">{k}</option>'
        for k, v in build.TYPES.items())


def module_line(path, entries):
    """One llms.txt line per components/*.md file: its title and the components it holds."""
    title = re.search(r"^# (.+)$", build.read(path), re.M)
    names = ", ".join(key for key, mod, _, _ in entries if mod == path.stem)
    return f"{title.group(1) if title else path.stem}: {names}."


def llms_txt(base, repo, full_kb):
    entries = build.component_entries()
    comp = "\n".join(f"- [components/{f.name}]({base}/components/{f.name}): {module_line(f, entries)}"
                     for f in sorted(build.COMPONENTS.glob("*.md")))
    types = ", ".join(build.TYPES)
    return f"""# Inkwell

> A design system for single-file HTML pages: one ink on a pale ground, Lora for reading, Outfit for structure, DM Mono for metadata, and colour only for status. A builder (build.py, Python 3.8+, no dependencies) adds all CSS, scripts, icons and page chrome, so a page source holds only content. A built page is one self-contained HTML file, which can be published as a Claude artifact.

To make a page: get the toolkit, scaffold with `python3 ~/inkwell/build.py new PAGE.src.html --type TYPE --title "Title"`, write sections and components using the markup from `build.py snippet NAME`, build with `python3 ~/inkwell/build.py PAGE.src.html`, fix every warning, then check the page at 390px and 1400px in light and dark. Page types: {types}.

## Start here

- [DESIGN.md]({base}/DESIGN.md): the entry point, with the steps, the front matter and a short version of the rules. Read it before the first page.
- [Toolkit]({base}/inkwell.zip): build.py, assets, components and templates. Unzip to your home folder to get ~/inkwell, or `git clone {repo} ~/inkwell`.
- [Guide]({base}/): the guide and component specimen, built with Inkwell.

## Reference

- [rules.md]({base}/rules.md): the full rules for colour, type, layout, icons, data, motion, accessibility and writing. Read only the section a decision needs.
{comp}

## Optional

- [inkwell-full.md]({base}/inkwell-full.md): the whole system in one file, about {full_kb} KB, including every stylesheet and script. For use without Python.
- [llms-full.txt]({base}/llms-full.txt): the same file under the llms.txt name.
"""


def build_site(out, base, repo):
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    # The system as markdown, at stable addresses
    for name in ("DESIGN.md", "rules.md"):
        shutil.copy2(ROOT / name, out / name)
    shutil.copytree(build.COMPONENTS, out / "components")
    with contextlib.redirect_stdout(io.StringIO()):
        build.export(out / "inkwell-full.md")
    shutil.copy2(out / "inkwell-full.md", out / "llms-full.txt")
    full_kb = round((out / "inkwell-full.md").stat().st_size / 1024)

    # The toolkit, unzipping to inkwell/
    with zipfile.ZipFile(out / "inkwell.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for item in TOOLKIT:
            path = ROOT / item
            files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
            for f in files:
                z.write(f, "inkwell/" + f.relative_to(ROOT).as_posix())
    zip_kb = round((out / "inkwell.zip").stat().st_size / 1024)

    (out / "llms.txt").write_text(llms_txt(base, repo, full_kb), encoding="utf-8")

    # The page: fill the placeholders from the system, then build it like any other page
    entries = build.component_entries()
    icons = icon_names()
    fills = {
        "@@BASE@@": base,
        "@@REPO@@": repo,
        "@@COMPONENT_COUNT@@": str(len(entries)),
        "@@COMPONENT_ROWS@@": component_rows(entries),
        "@@ICON_COUNT@@": str(len(icons)),
        "@@ICON_GRID@@": icon_grid(icons),
        "@@TYPE_OPTIONS@@": type_options(),
        "@@TYPE_LIST@@": ", ".join(build.TYPES),
        "@@COMPONENT_FILES@@": "<br>".join(f'<a href="components/{f.name}">components/{f.name}</a>'
                                           for f in sorted(build.COMPONENTS.glob("*.md"))),
        "@@FULL_KB@@": str(full_kb),
        "@@ZIP_KB@@": str(zip_kb),
    }
    source = build.read(SITE / "index.src.html")
    for key, value in fills.items():
        source = source.replace(key, value)
    left = sorted(set(re.findall(r"@@[A-Z_]+@@", source)))
    if left:
        build.fail(f"unfilled placeholders in site/index.src.html: {', '.join(left)}")

    src = out / "index.src.html"
    src.write_text(source, encoding="utf-8")
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        build.build(src, out / "index.html")
    src.unlink()
    report = log.getvalue()
    print(report.rstrip())

    page = (out / "index.html").read_text(encoding="utf-8")
    head_extra = (f'<meta name="description" content="{html.escape(DESCRIPTION)}">\n'
                  '<link rel="alternate" type="text/markdown" href="inkwell-full.md" title="Inkwell as one markdown file">\n'
                  '<link rel="help" href="llms.txt" title="Inkwell file index (llms.txt)">\n')
    page = page.replace("</title>\n", "</title>\n" + head_extra, 1)
    (out / "index.html").write_text(page, encoding="utf-8")

    print(f"site written to {out}: index.html, llms.txt, llms-full.txt, inkwell-full.md ({full_kb} KB), "
          f"inkwell.zip ({zip_kb} KB), DESIGN.md, rules.md, components/")
    if "warning:" in report:
        build.fail("the guide has build warnings; fix them in site/index.src.html")


def main():
    ap = argparse.ArgumentParser(description="Build the Inkwell guide for GitHub Pages.")
    ap.add_argument("--out", default=str(ROOT / "_site"), help="output folder (default: _site)")
    ap.add_argument("--repo-url", default="", help=f"the repository's address (default: {DEFAULT_REPO})")
    ap.add_argument("--base-url", default="", help="where the site is served (default: the repository's Pages address)")
    args = ap.parse_args()
    repo = (args.repo_url or DEFAULT_REPO).rstrip("/")
    base = (args.base_url or pages_url(repo) or pages_url(DEFAULT_REPO)).rstrip("/")
    build_site(Path(args.out).resolve(), base, repo)


if __name__ == "__main__":
    main()
