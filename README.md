# Academic CV website

The authoritative CV source is `assets/current-cv.pdf`, exported with selectable text
from LaTeX. Do not use `current_cv.pdf` (underscore). The obsolete Word document is
not used. The website retains its existing design and section layout.

## One-time GitHub Pages setup

After committing and pushing this workflow, open the repository on GitHub:
**Settings → Pages → Build and deployment → Source → GitHub Actions**.
This replaces the automatic branch-based Pages deployment with `.github/workflows/deploy.yml`.
If the initial deployment fails because the source has not been switched, select
**Actions → Build CV and deploy Pages → Run workflow** after changing the setting.

## Routine updates in GitHub Desktop

1. Export your LaTeX CV to `assets/current-cv.pdf`, including its `Updated on MM/DD/YYYY` header.
2. In GitHub Desktop, commit the PDF replacement and click **Push origin**.
3. Check **Actions → Build CV and deploy Pages** on GitHub for a successful deployment.

The workflow extracts the PDF, validates it, generates JavaScript and JSON, versions
both PDF links and the data script by content hash, and publishes them together.
No local Python command, generated-file commit, or manual cache edit is needed.
A failed build prevents deployment and leaves the last successful site online.

## Local preview / development

```sh
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/generate_site_data.py
python -m http.server 8000 --directory _site
```

Visit http://localhost:8000. `_site/` is the deployment output and is ignored by Git.
The generated JSON and JavaScript there are derived from the same data object.
Root `index.html` is the layout template; root `assets/site-data.js` is a local
snapshot only. Neither is used as a fallback for CV data. To refresh that local
snapshot explicitly, run `python scripts/generate_site_data.py --output .`.
The action always rebuilds from the PDF, so snapshots cannot override newer PDF content.

## PDF format contract

This parser supports the current LaTeX CV's headings, labeled publications
(`[J3]`, `[Pr6]`, etc.), date-first entries, and selectable text. It reads the ORCID
hyperlink from the PDF and requires consistent update dates across pages. It
rejects missing/empty required sections, missing publication labels, invalid dates,
and malformed date ranges. Tests check preservation of all publication labels.

If you change the LaTeX section structure, add an unfamiliar entry format, or
export a scanned/image-only PDF, the parser may need adjustment. Review the action
error and generated content when changing the template. These validations cannot
guarantee perfect interpretation of arbitrary PDFs. A future structured-data export
from LaTeX would remove this dependency on PDF layout.

The website renders `documentSections`, extracted in PDF reading order by
`scripts/pdf_document.py`. All PDF sections are displayed with their original
headings, publication labels, date columns, and bold/italic text. Teaching retains
institution subheadings; graduate supervision remains separate from service.
The responsive web body follows the PDF hierarchy without fixed page breaks.
Download icons and pending DOI notes remain web enhancements.

This format reader expects the current LaTeX date-column geometry (body text starts
at or beyond 126 PDF points). If you change the LaTeX columns or font layout,
review the extraction and update the reader as necessary. Tests compare section
and reference order and check that every section retains all source characters.
Stylesheet, script, data, and PDF URLs receive content-based cache versions.

## CV sharing and analytics

Share `https://dtrenton.github.io/cv.html` to display the current PDF in a webpage
tracked by GoatCounter. The build updates the embedded PDF URL and its fallback
open/download link with the current PDF hash and date. The page includes a direct
PDF link for browsers that do not display embedded PDFs.

GoatCounter records the viewer page as `/cv.html`. Clicking a direct PDF link on
that page or either main-site Download CV link records the `cv-download` event.
This measures link clicks, not completed downloads or reading. Direct visits to
`assets/current-cv.pdf`, PDF viewer toolbar actions, and later views of saved PDFs
are not tracked. Tracking depends on GoatCounter's script loading in the visitor's
browser; ad blockers may prevent it.

## Full-text papers

`assets/publication-files.json` maps DOI identifiers to full-text links. These are
merged into generated data on every build, so CV changes and citation renumbering
do not remove the links. Local PDFs belong in `assets/papers/`; the build checks
them, adds content hashes to their URLs, and copies them into the Pages artifact.
External links are labeled "Publisher PDF" and may be subject to publisher access
requirements. Clicks are recorded as `paper-<DOI>` events in GoatCounter.

The TATE and JCHE papers are included as local PDFs with enabled full-text links.
To replace either paper, overwrite its file in `assets/papers/`; the next build
updates the URL hash automatically. Add more DOI/file pairs to the manifest as
other manuscripts become available. Enable entries only when a valid PDF is
present; the build does not download papers or require publisher logins.

Conference retrieval notes (December 9, 2026):
- 10.1145/3857223.3862997 and 10.1145/3857223.3863014 currently return DOI 404 responses.
- Three older ACM publisher PDF links were added; automated downloading returned HTTP 403.
- The RESPECT 2020 LSU teacher leadership paper is included as a user-supplied local PDF.
- The AERA entries have no DOI in the CV; author-provided copies are still needed.
