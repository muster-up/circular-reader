# Contributing to circular-reader

circular-reader turns regulator circulars into clean data you can check. It's young, which means you can help shape it. Small, careful contributions are worth more to us than big ones.

- [Ways to help right now](#ways-to-help-right-now)
- [How the reader works](#how-the-reader-works)
- [Set up](#set-up)
- [Make a change](#make-a-change)
- [Code style](#code-style)
- [Pull request titles](#pull-request-titles)
- [Review](#review)
- [AI tools and low-effort contributions](#ai-tools-and-low-effort-contributions)
- [Ground rules](#ground-rules)

## Ways to help right now

**Send us a tricky circular.** Most IFSCA circulars follow one shape, but not all of them. If you find one with an odd layout, open a [Bug](https://github.com/muster-up/circular-reader/issues/new?template=bug.yml) issue with its link and say what's odd. Every odd one becomes a test, so this is real help even before you write any code.

**Suggest a regulator.** RBI, SEBI and IRDAI all publish circulars too. Open an [Add a regulator](https://github.com/muster-up/circular-reader/issues/new?template=add-a-regulator.yml) issue.

**Fix the words.** If the README or this guide confused you, that's a bug. Tell us, or send a fix.

**Write code.** Look for issues labelled `good first issue` or `help wanted`. Comment that you're taking one before you start, so two people don't build the same thing.

When we read 14 recent circulars side by side, these were the things that varied.

| What | How it varies |
|---|---|
| Subject | labelled `Subject:`, labelled `Sub:`, or not labelled at all |
| Dates | `December 11, 2026`, `27th October 2026` or `26.10.2026` |
| Paragraphs | usually `1.`, `2.`, sometimes `(1).`, and some leave paragraph 1 unnumbered and start at `2.` |
| Recipients | one per line, numbered, or split by `;` |
| Deadlines | often relative, like "within thirty (30) days", so the date has to be worked out |
| Page breaks | lines like `Page 2 of 4` land in the middle of paragraphs |
| Circular numbers | sometimes hold a space, like `IFSCA-PMTS/10/2023-Precious Metals/2026/8` |
| Annexures | 6 of the 14 had one, which needs its own handling |

## How the reader works

The reader is a chain of small steps. Each step takes one thing in, gives one thing out, and can be tested on its own.

| Step | File | Takes | Gives |
|---|---|---|---|
| fetch | `sources/ifsca.py` | IFSCA's list of circulars | new circulars with links to their PDFs |
| read | `pdf.py` | a PDF | clean lines, with page footers removed |
| parse | `parse.py` | clean lines | number, date, who it's for, subject and paragraphs |
| dates | `dates.py` | text | every date in it, written any of the ways above |
| deadlines | `deadlines.py` | paragraphs | due dates, each with its paragraph and the rule used |
| mentions | `mentions.py` | paragraphs | the earlier circulars it refers to |
| write | `write.py` | all of the above | a page and the facts for [ifsca-circulars](https://github.com/muster-up/ifsca-circulars) |

`sources/ifsca.py`, `pdf.py`, `parse.py`, `dates.py`, `deadlines.py` and `write.py` are built, and the `cli/` folder puts them behind the `circular-reader` command. `mentions.py` is next. If you'd do it differently, say so in an issue.

Four rules hold the design together.

1. **Facts come from rules, not AI.** Numbers, dates, paragraphs and deadlines are found with plain code, so they're exact and testable. AI only drafts summaries, and every summary line must cite its paragraph.
2. **Never guess.** If the reader isn't sure, it leaves the field empty and says why. A blank is better than something that looks right and isn't.
3. **Show the working.** A worked-out date records how it was worked out, such as "30 days from the circular's date".
4. **One step, one job.** A step never reaches into another step's work.

## Set up

You need Python 3.12 or newer and [uv](https://docs.astral.sh/uv/). Fork the repo on GitHub, then

```bash
git clone https://github.com/YOUR-USERNAME/circular-reader.git
```
```bash
cd circular-reader
```
```bash
git remote add upstream https://github.com/muster-up/circular-reader.git
```
```bash
uv sync
```

`uv sync` creates a virtual environment and installs the dev tools.

## Make a change

1. Start from an up-to-date main.

   ```bash
   git switch main
   ```
   ```bash
   git pull upstream main
   ```
   ```bash
   git switch -c read-subjects-without-label
   ```

2. Keep the change about one thing. Two small pull requests are easier to review than one big one.

3. Check your work before you push.

   ```bash
   uv run ruff format
   ```
   ```bash
   uv run ruff check
   ```

   ```bash
   uv run pytest
   ```

   CI runs the same three checks on every pull request. Every fix comes with a test built from the circular that broke.

   To see your change on a real circular, run `uv run circular-reader read circular.pdf`.

   `uv run pytest -m network` also reads IFSCA's real list and 14 real circulars from ifsca.gov.in. It's slow and needs the internet, so CI skips it. Run it when you change how circulars are fetched or read.

4. Push to your fork and open a pull request once it's ready for review. Fill in the template, including the AI use section. Draft pull requests from forks are closed automatically, so to claim an issue, comment on it instead.

## Code style

- Python 3.12, with type hints on every function.
- Small files, each with one job.
- Plain names and short functions. Comments explain why, in plain words.
- [Ruff](https://docs.astral.sh/ruff/) formats and lints the code, set up in `pyproject.toml`.
- Ask in an issue before adding a dependency. We want installing to stay light.

## Pull request titles

We squash every pull request into one commit, and its title becomes the commit message. Titles follow [Conventional Commits](https://www.conventionalcommits.org/), and a check on every pull request tells you if one is off.

```
type(scope): what changed, starting in lowercase
```

For example

```
feat(deadlines): work out dates written as "within N days"
```
```
fix(parse): read subjects that have no "Subject:" label
```
```
docs(readme): show how to install
```

Every title needs a scope, docs too. Commits on your own branch can say anything. Only the title counts.

| Type | Use it for |
|---|---|
| `feat` | something new the reader can do |
| `fix` | something it got wrong |
| `docs` | words only |
| `test` | tests only |
| `refactor` | the same behaviour in cleaner code |
| `ci` | checks and workflows |
| `chore` | anything else, like tidying files |

| Scope | Covers |
|---|---|
| `parse` | number, date, subject and paragraphs |
| `pdf` | turning a PDF into clean text |
| `deadlines` | finding deadlines and working out their dates |
| `mentions` | links to earlier circulars |
| `write` | the files for ifsca-circulars |
| `sources` | where each regulator publishes |
| `cli` | the command line |
| `readme` | README.md |
| `contributing` | this file |
| `github` | issue templates, pull request template and workflows |
| `deps` | dependencies |

If you add a new part, add its scope to `.github/workflows/pr-title.yml` in the same pull request.

## Review

- A maintainer reads every pull request. We try to reply within a few days.
- We might ask for changes. Push them to the same branch and the pull request updates itself.
- We squash when we merge, so your branch history doesn't need to be tidy.
- A pull request that goes quiet for 30 days might be closed. You can always reopen it.

## AI tools and low-effort contributions

You can use AI tools. You're still the author, so

- understand every line you send and be ready to explain it
- run it, and check the result against the real circular, before you open a pull request
- say in the pull request if AI wrote a real part of it, and which part
- write issues and review replies in your own words, even if they're short

For anything bigger than a small fix, open an issue first and wait for a yes.

We close these without a detailed review

- pull requests that look generated and unchecked, such as code nobody ran, functions or circulars that don't exist, made-up paragraph numbers, or a description that doesn't match the change
- large changes nobody asked for, like reformatting or renaming across many files
- issues about problems nobody checked, or answers pasted from an AI tool
- spam, self-promotion, and pull requests made only to count toward events like Hacktoberfest, which we mark as spam

Maintainers can say no to any contribution, even one that works, if it doesn't fit the project or would take more to review than it gives back. Repeated spam gets you blocked from the muster-up organization.

## Ground rules

- Every summary line points to the paragraph that says it.
- Don't commit circular PDFs or their full text. Link to the original on ifsca.gov.in.
- Leave out officers' names, emails and phone numbers.
- We're not affiliated with IFSCA, so keep their logo and anything that looks official out.
- Found a security problem? Don't open a public issue. Email us at the address on [musterup.in](https://musterup.in).

By contributing, you agree that your work is released under the [MIT license](LICENSE).
