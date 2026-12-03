# Notices and credits

**No affiliation.** This portfolio is independent work. lemlist, n8n and the other companies and products it names are used only as public demo targets or examples; none of them is affiliated with it or has sponsored or endorsed it. Names and trademarks belong to their owners.

The MIT licence in `LICENSE` covers the code and documentation written for this portfolio. It does not cover the third-party material below, which keeps its own terms.

## Data

**Upworthy Research Archive** (used by `projects/03-growth-bet-desk`, licence **CC BY 4.0**)
- Citation: Matias, J. N., Munger, K., Aubin Le Quere, M., & Ebersole, C. (2021). *The Upworthy Research Archive, a time series of 32,487 experiments in U.S. media.* Scientific Data 8, 195. https://doi.org/10.1038/s41597-021-00934-7
- Correction: Author Correction (2024), Scientific Data 11, 765. https://doi.org/10.1038/s41597-024-03600-w. The randomization-erratum window it defines is excluded from every study here (see `projects/03-growth-bet-desk/data/upworthy/SOURCE.md`).
- Source: Open Science Framework, https://osf.io/jd64p/. The archive files are **not** redistributed in this repo; `SOURCE.md` lists the files, their OSF ids and SHA-256 hashes so you can download them yourself.
- Changes made: tests in the erratum window dropped; founder-size samples drawn without replacement; results in `projects/03-growth-bet-desk/validation/`.
- Redistributed excerpt: `projects/03-growth-bet-desk/validation/hunch/*-items.txt` and the hunch prompts reproduce 250 headline pairs from the archive, under the same CC BY 4.0 licence and citation.

## Cited, not copied

**Clay, *How to Hire a Go-to-Market Engineer for the Agentic GTM Era*** (https://www.clay.com/blog/how-to-hire-a-go-to-market-engineer-agentic-gtm). Project 3's README maps its design against the hiring criteria in this guide. The criteria are named and linked; no text or take-home assignment from the guide is reproduced.

## Upstream code and skills

No third-party repository is vendored. Two MIT-licensed projects were used as references for report and company-context conventions in `projects/01-customer-intelligence-by-codex`. Their notices are kept in that project's `licenses/` folder:
- **Vantage**, MIT, Copyright (c) 2026 macmenes: https://github.com/macmenes/vantage (`licenses/VANTAGE-MIT.txt`)
- **Growth OS**, MIT, Copyright (c) 2026 NoCodeWork: https://github.com/nocodework/growth-os (`licenses/GROWTH-OS-MIT.txt`)

Projects 2 and 3 re-type small helpers from this repo's own Project 1 and Project 2 code (marked in comments). That is reuse within this repo, not third-party code.

**Runtime dependencies** (Project 1 Codex browser app only): FastAPI, Uvicorn, Pydantic, HTTPX and Beautiful Soup, installed from PyPI (`requirements.txt`). Their licences come with their distributions. Every other project uses the Python standard library only.

## Third-party text quoted as evidence

Some reports, reviews and tests quote short excerpts of public web pages (for example n8n's site and community forum, and lemlist's public pages) as evidence. In the Project 1 Codex outputs, each stored page is trimmed to the spans the run cited; full third-party pages are not republished. Copyright in those excerpts remains with their authors. Forum usernames in the Project 1 Codex outputs are replaced with placeholders (`forum-user-NN`), and LinkedIn post URLs that identify individual authors are removed. Companies from Project 2's live runs appear under consistent fictional names with `.example` domains. Company names belong to their owners. Their appearance here implies no endorsement or relationship.
