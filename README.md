# Chen Hejian · Academic notebook

Source for **[jermainechen404.github.io](https://jermainechen404.github.io/)**.

This is a small, static academic notebook: a personal homepage, an end-of-term library of course workspaces, and selected work. It replaced the older MkDocs site in December 2026.

The design takes the editorial vocabulary of the Financial Times — salmon paper, a centred serif masthead, thin rules, claret kickers, teal links, a 12-column broadsheet grid — and repurposes it for an academic record. It is not affiliated with or endorsed by the Financial Times, and uses no FT assets, fonts, or code.

## The idea

Notes are written locally in Obsidian during the term. They are **not** published live and no second copy of Markdown is kept here.

At the end of each term:

1. Each course is rebuilt into one standalone interactive HTML workspace.
2. The finished workspace and the files it references are copied into `site/courses/<term>/<course>/workspace/`.
3. The course is registered once in `site/data/courses.json`.

Everything else — the home page, the course library, course overview pages, counts, and the current-edition labels — is rendered from that one catalogue. There is no build step, no content framework, and no Obsidian publishing plugin.

## Layout

```text
site/
├── index.html                    English home
├── courses/index.html            English course library (rendered from the catalogue)
├── course.html?id=<course>       English course overview (rendered from the catalogue)
├── projects/
│   ├── index.html                Projects hub (Featured Quantamental Barbell + More Selected Work)
│   ├── cincinnati-payroll/       Tableau case study with embedded live dashboard
│   └── quantamental-barbell/
│       ├── index.html            Interactive portfolio dossier (31-page PDF, 6 exhibits)
│       └── monitor/              Live portfolio monitor terminal (10s stream, Entry Planner, alerts)
├── about/index.html              About, method, and sources
├── zh/                           Complete Chinese mirror of the framework pages
├── data/courses.json             Single course catalogue
├── assets/
│   ├── styles.css                The whole design system
│   ├── site.js                   Catalogue rendering, language switch, small UI logic
│   ├── fonts.css, fonts/         Self-hosted Newsreader, Libre Franklin + Noto Serif SC subset
│   ├── images/                   Project & Tableau figures
│   └── favicon.svg               Site icon
└── courses/
    └── 2026-fall/
        ├── math2001/workspace/   Original interactive study HTML
        ├── math2023/workspace/   HTML + referenced lecture/tutorial PDFs
        └── math2121/workspace/   HTML + referenced lecture/tutorial PDFs

.github/workflows/deploy-site.yml          Copies ./site to the gh-pages branch on push to main
scripts/update_monitor_data.py             Zero-API-key market/macro/news JSON snapshot builder
scripts/update-monitor-data.workflow.yml   GitHub Actions weekday cron template (HKEX + US pre/post-market)
scripts/cf_quote_proxy.js                  Optional Cloudflare Worker for 5-10s multi-asset live polling
```

Course workspaces are standalone Chinese-language study sites. Their overview pages are bilingual; the interactive material itself is not duplicated or machine-translated.

## Preview locally

From the repository root:

```powershell
python -m http.server 8000 --directory site
# open http://localhost:8000/
```

Use a local server (not `file://`) so the catalogue fetch and PDF links behave as they do in production.

## Add a course at the end of term

1. Build the course summary HTML. Put it and every relative resource it needs under `site/courses/<term>/<course>/workspace/`, preserving relative paths inside that folder.
2. Add a semester/course object to `site/data/courses.json`. The site expects this shape:

```json
{
  "updated": "2026-12-17",
  "semesters": [
    {
      "id": "2026-fall",
      "label": { "en": "Fall 2026", "zh": "2026 年秋季" },
      "academicYear": "2026–27",
      "term": { "en": "Term 1", "zh": "第一学期" },
      "summary": { "en": "…", "zh": "…" },
      "courses": [
        {
          "id": "math2121",
          "code": "MATH 2121",
          "title": { "en": "Linear Algebra", "zh": "线性代数" },
          "rubric": { "en": "Linear algebra", "zh": "线性代数" },
          "summary": { "en": "…", "zh": "…" },
          "overview": { "en": "…", "zh": "…" },
          "units": 14,
          "questions": 358,
          "workspace": "/courses/2026-fall/math2121/workspace/ExamPrep/MATH2121-Exam-Prep.html",
          "workspaceLanguage": { "en": "Chinese (Simplified)", "zh": "简体中文" },
          "topics": [{ "en": "…", "zh": "…" }],
          "facts": [{ "label": { "en": "…", "zh": "…" }, "value": { "en": "…", "zh": "…" } }],
          "resources": [{ "en": "…", "zh": "…" }],
          "note": { "en": "…", "zh": "…" }
        }
      ]
    }
  ]
}
```

3. Put the newest semester **first** in `semesters`. The current-term labels and issue number follow the array; `updated` drives the date shown in the library.
4. Run the preview command above and check the home page, library, and new course overview.
5. Commit and push to `main`. The GitHub Actions workflow copies `site/` to `gh-pages`; no content is compiled. GitHub Pages should be set to serve the `gh-pages` branch.

Adding a course requires no edits to the homepage, library, or course overview templates.

## Design and content notes

- **Palette:** FT-inspired paper `#fff1e5`, ink `#33302e`, claret `#990f3d` for kickers, teal `#0d7680` for links and actions, slate `#262a33` for the top strip.
- **Type:** Newsreader for display, Libre Franklin for UI/body, and a self-hosted Noto Serif SC subset for Chinese display (with Songti SC / STSong fallback); Chinese body uses PingFang SC / Microsoft YaHei / Noto Sans SC. No external font requests at runtime.
- **Projects:** The Tableau case study embeds a live Tableau Public dashboard; the Quantamental Barbell section includes both the interactive research dossier (`site/projects/quantamental-barbell/`) with six 300-DPI exhibits and a 31-page PDF, and a live Portfolio Monitor Terminal (`site/projects/quantamental-barbell/monitor/`) backed by automated weekday GitHub Actions snapshots (`market_snapshot.json`) plus optional on-demand TradingView charts and local-browser position tracking (`localStorage`).
- **No first-party analytics or trackers.** The library, course pages and about page load no third-party JavaScript. The Projects page embeds the live Tableau dashboard from Tableau Public, which loads its own scripts and may set its own cookies; its full-screen and data-source links also leave the site. The two profile links leave the site as well.
- **Course material:** independently prepared study summaries, not official HKUST material. MATH 2023 and MATH 2121 state that they are AI-assisted. Source PDFs belong to their respective authors.
- The old MkDocs site and duplicate note set are preserved at the Git tag `pre-redesign-2026-12`. The separate Obsidian vault is untouched.

## Fonts and licences

Newsreader, Libre Franklin, and Noto Serif SC are distributed under the SIL Open Font License 1.1 and served here as self-hosted subsets originally provided by Google Fonts. Licence texts are in `site/assets/fonts/OFL-*.txt`. The Noto Serif SC subset covers the Chinese text currently on the site; any new characters fall back to the system Chinese serif stack until the subset is regenerated. The design is inspired by the Financial Times but is an independent implementation; no Financial Times code, fonts, logo, photography, or copy is used.

---

© 2026 Chen Hejian (Jermaine)
