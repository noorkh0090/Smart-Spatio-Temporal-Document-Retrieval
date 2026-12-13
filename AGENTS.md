# Project instructions

## Scope and authority

- Treat the professor's `IR-Project-Handout_Fall_2026-2027.docx.pdf` as the primary source of truth.
- Follow its technical requirements, grading rubric and submission rules.
- Use Reuters-21578, Distribution 1.0 (21,578 articles across 22 SGML files).
- Restrict dataset use to research and teaching.
- Consult `docs/PROGRESS.md` for phase status and acceptance criteria.
- Use `README.md` for the current setup and run commands.

## Workflow

- Implement only the task requested in the current prompt.
- Never start a future stage without explicit authorization.
- Inspect relevant code, configuration, tests and local changes before editing.
- Preserve working behavior and teammates' unrelated changes.
- Avoid unrelated edits, speculative features and unnecessary refactoring.
- Explain important decisions and their impact on correctness or reproducibility.
- Keep the solution understandable to university students.
- Every team member must be able to explain any line during the demo.
- Never copy code from another team.

## Technology

- Use Python 3.10+ and the project virtual environment.
- Run Elasticsearch 8.15.5 through Docker Compose.
- Use BeautifulSoup for tolerant SGML parsing.
- Use spaCy, dateparser and Geopy for entity extraction, dates and geocoding.
- Use Sentence Transformers for semantic embeddings.
- Expose the required services through FastAPI.
- Use pytest for automated testing.
- Prefer reliable libraries and built-in functionality.
- Use notebooks for demonstrations, experiments and evaluation without duplicating reusable code.
- Justify any new dependency and document how to install it.

## Code quality

- Choose meaningful names, focused functions and appropriate type hints.
- Comment non-obvious logic, especially normalization and fallback rules.
- Avoid unnecessary abstractions and duplicated code.
- Keep reusable application logic separate from experiments and notebooks.
- Use `pathlib` for portable paths. Never hardcode machine-specific paths.
- Support Windows, Linux and macOS.

## Data integrity

- Keep all original files under `data-project-IR/` read-only.
- Read SGML as latin-1 and handle malformed markup, entities and control characters.
- Preserve every article, including BRIEF, UNPROC and incomplete records.
- Retain NEWID as the stable identifier through parsing, indexing and evaluation.
- Leave unknown metadata empty. Never invent author emails or other missing facts.
- Distinguish derived approximations from source values and record their provenance.
- Resolve relative dates against the article's publication date.
- Preserve original Reuters labels separately from extracted predictions.
- Cache geocoding results locally by place name and respect provider limits.
- Document how ambiguous names and unresolved locations are handled.

## Indexing and retrieval

- Preserve the working Docker Compose configuration.
- Keep unsecured Elasticsearch local to the machine. Never expose it publicly.
- Use one shared project index for indexing and querying.
- Define mappings, analyzers and settings explicitly in a separate JSON file.
- Make index rebuilding reproducible from the original SGML files.
- Scope recreation to the intended project index. Never delete unrelated indices.
- Report indexing failures clearly with article identifiers and reasons when available.
- Verify the final indexed document count.
- Reuse the document extractors for query dates and places.
- Keep query and document embeddings compatible.

## Testing and evaluation

- Add relevant automated tests for each technical task.
- Cover ordinary inputs, missing data and edge cases.
- Run relevant tests before declaring a task complete.
- Report exact commands and observed results, including failures.
- Identify skipped or unexecuted checks and explain why.
- Never fabricate test outcomes, measurements, manual judgments or annotations.
- Prevent evaluation leakage when selecting features, samples and parameters.
- Exclude label-derived geopoint fallbacks from geographic extraction predictions.
- Keep tuning queries separate from evaluation queries, including Q1–Q5.
- Freeze weights and decay scales before evaluation.

## Documentation

- Maintain one `docs/handoffs/phase-XX.md` per phase. Read relevant handoffs before dependent work.
- Append decisions, results, issues and interface changes after each implementation or correction.
- Preserve earlier entries and never overwrite teammates' handoff files.
- Update `README.md` when setup or usage changes.
- Update `docs/PROGRESS.md` after each task with status and acceptance evidence.
- Record implementation and testing commands, actual results and known limitations.
- Document important design choices and their reasons.
- Track third-party libraries and pretrained models for citation in the report.
- Cite the dataset as “Reuters-21578, Distribution 1.0”.
- Record AI assistance for disclosure in the final course report.

## Git

- Inspect branch dependencies first. Use a separate branch per implementation phase.
- Never merge unfinished dependent phases. Commit, push or merge only with explicit authorization.
- Review the diff and keep changes scoped to the requested work.
- Exclude secrets, virtual environments, generated caches, model weights,
  generated data and temporary files from commits.

## Completion report

End each implementation task with the following information.

1. What was implemented and its status.
2. Files created and modified.
3. How the implementation works.
4. Important design decisions and reasons.
5. Tests executed and actual results, including failures and skipped checks.
6. Exact commands for local verification.
7. Known limitations and remaining issues.
