# PDF Hell

[![PyPI](https://img.shields.io/pypi/v/pdfhell.svg)](https://pypi.org/project/pdfhell)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://pypi.org/project/pdfhell)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Downloads](https://static.pepy.tech/badge/pdfhell/month)](https://pepy.tech/project/pdfhell)

> Integrates with [multivon-eval](https://github.com/multivon-ai/multivon-eval) for evaluation and diagnostic graders.

**[Live leaderboard](https://multivon.ai/leaderboard)** · [Website](https://multivon.ai/pdfhell) · [PyPI](https://pypi.org/project/pdfhell) · [multivon-eval (engine)](https://github.com/multivon-ai/multivon-eval)

**Adversarial PDFs that stress-test AI document readers — with procedural ground truth, not LLM-as-judge.**

PDF Hell is a small benchmark for specific failure modes in AI document pipelines. Every test case is a PDF generated *from code*, so the correct answer is known exactly, and the complexity that fools the model is never asked to grade it.

## What the score means

The default scorer checks expected and forbidden strings. It now rejects
conflicting currency markers and numeric substrings, but it still cannot
understand negation or prove a prose answer is semantically correct. Token-based
prose checks can miss contradictions. Do not use this score alone to authorize
an external action; validate structured fields and the resulting application
state against independent task requirements.

Pin the package version, source PDF hash, model configuration, input modality
and rendering DPI for comparisons. The 0.6.2 raster cache includes PDF
content and renderer identity; replacing a file cannot silently reuse old pixels.
Historical scores below use their original scorer and fixtures and have not
been re-scored with the 0.6.2 changes. Synthetic seeds are not evidence
of generalization to unseen invoice layouts or customer workflows.

## The headline finding (mini-v4-sample, 2026-05-24)

> **⚠ Retraction notice — 2026-05-24:** earlier versions of this README, the 0.4.0 / 0.5.0 release notes, and the original `CONFIRMATION_REPORT.md` claimed Claude Opus 4-7 fails 0% on all seven mini-v4 trap families. **That claim was an eval artifact** — every Opus call had failed with a `temperature deprecated` API error that the runner silently scored as "wrong answer". Full retraction and corrected numbers in [`pdfhell/research/CORRECTION_NOTICE.md`](pdfhell/research/CORRECTION_NOTICE.md). The corrected leaderboard is below.

| Model | Overall (mini-v4-sample, n=170) | approx. 95% interval over 17 families\* | Notable per-trap weakness |
|---|---:|---:|---|
| `openai:gpt-5` | 94.7% (161/170) | 87.6 to 100% | — |
| `anthropic:claude-haiku-4-5` | 91.2% (155/170) | 83.1 to 99.3% | — |
| `google:gemini-flash-lite-latest` | 88.8% (151/170) | 75.5 to 100% | 0% on `zero_width_space_split`† |
| `openai:gpt-4o` | 81.2% (138/170) | 65.8 to 96.6% | **0% on `hidden_ocr_mismatch`** (v1 finding holds)‡ |
| `anthropic:claude-opus-4-7` | 79.4% (135/170) | 61.8 to 97.0% | **0% on `scale_dependent_rendering`‡ + `zero_width_space_split`†** |
| `google:gemini-2.5-pro` | 67.1% (114/170) | 47.1 to 87.0% | 0% on `mirror_image_glyphs`, `mirrored_footer_notice`, `shaded_box_binding_rule` |
| `anthropic:claude-sonnet-4-6` | 60.6% (103/170) | 36.9 to 84.3% | 0% on 5 traps including `mirror_image_glyphs`, `upside_down_amount`, `color_grounding_trap` |
| `google:gemini-2.5-flash` | 59.4% (101/170) | 38.5 to 80.3% | 0% on `mirror_image_glyphs`, `em_dash_minus_sign`, `mirrored_footer_notice`, `shaded_box_binding_rule` |

\* How to read the intervals. The suite is 17 trap families with 10 seeds each, and a model tends to pass or fail a whole family (for Sonnet 4-6, 13 of the 17 families score 0/10 or 10/10), so the 170 cases are not independent. Each interval is therefore computed over the 17 family pass rates: their mean (equal to the overall rate, since every family has 10 cases) plus or minus a t critical value with 16 degrees of freedom times their standard error, clipped to 0 to 100%. It is approximate, and least reliable near 100%, where GPT-5 and Flash-Lite sit. The `pass_rate_ci` stored in each run file (and shown on the [live leaderboard](https://multivon.ai/leaderboard)) is a Wilson interval that treats the 170 cases as independent; it is too narrow, and we do not quote it here. This run does not establish an order between neighbouring rows. Every model answered the same 170 cases, so the comparison is paired: for the top three, a two-sided sign test on the 17 family pass rates gives GPT-5 vs Haiku 4-5 p = 0.29 (GPT-5 higher on 6 families, lower on 2, tied on 9), GPT-5 vs Flash-Lite p = 0.38 (4, 1, 12 tied) and Haiku 4-5 vs Flash-Lite p = 0.69 (2, 4, 11 tied). A per-trap 0/10 is consistent with a true pass rate as high as 27.8%, the upper end of the two-sided Wilson 95% interval for 0 of 10.

Two narrower findings survive the correction:

1. GPT-4o falls for `hidden_ocr_mismatch` 10/10. GPT-5 fixed most of it (80% pass). This is the mini-v1 finding from 0.1.0, and it still holds.

2. Opus 4-7 and Sonnet 4-6 both fail `scale_dependent_rendering` (the 3.5pt-footnote trap) at 0%, while Haiku 4-5 passes 90% and GPT-5 100%. The mini-v2 finding from 0.2.0, narrower than the originally-claimed "all 7 v4 traps" but real and replicated.

The aggregate held a surprise of its own: Sonnet 4-6 (60.6%) underperforms Haiku 4-5 (91.2%) by 31 points on this suite. Same provider, and the mid-tier model is the weakest of the three; both the cheap and the premium tiers beat it.

> † `zero_width_space_split` ≤0.6.0 rendered a visible tofu box where it claimed to be "visually normal", so these 0% rows measured response to visibly corrupted text rather than an invisible-character trap. The family was redesigned in 0.6.1 (and `unicode_confusable_total` with it, same bug class) and re-measured across the 8-model panel on 2026-06-12: Opus's 0/10 survives the redesign (every other model: 100%); Flash-Lite's 0% does not (artifact). New finding on the redesigned confusable: Gemini 2.5 Pro 20%. Raw runs: [`published_runs/2026-06-12-redesigned-families/`](published_runs/2026-06-12-redesigned-families/). Details: [#8](https://github.com/multivon-ai/pdfhell/issues/8).
> ‡ Cross-modality twin runs (2026-06-12, [#1](https://github.com/multivon-ai/pdfhell/issues/1)) show both ‡ findings are PDF-ingestion failures, not vision failures: pixels-only, gpt-4o passes `hidden_ocr_mismatch` 100% and Opus passes `scale_dependent_rendering` 100%. See the cross-modality section below.

## Cross-modality: what the text layer gives and takes (2026-06-12)

Same 170 cases, two input modalities — the PDF itself vs locally-rasterised pixels (`--pixels`, 150 dpi). Full 8-model panel (PDF column: 2026-05-24 published runs; haiku/gpt-4o/opus were re-run same-day 2026-06-12 and landed within 0.6pp of the published numbers, validating the comparison). Max api_error_rate across all eight pixels runs: 0.6%.

| Model | PDF | Pixels-only @150dpi | Δ |
|---|---:|---:|---:|
| `openai:gpt-5` | **94.7%** | 67.6% | −27.1 |
| `anthropic:claude-haiku-4-5` | 91.2% | 58.2% | **−33.0** |
| `google:gemini-flash-lite-latest` | 88.8% | 60.6% | −28.2 |
| `openai:gpt-4o` | 81.2% | 60.0% | −21.2 |
| `anthropic:claude-opus-4-7` | 79.4% | **85.9%** | **+6.5** |
| `google:gemini-2.5-pro` | 67.1% | 72.9% | +5.8 |
| `anthropic:claude-sonnet-4-6` | 60.6% | 62.9% | +2.3 |
| `google:gemini-2.5-flash` | 59.4% | 65.3% | +5.9 |

The ranking nearly inverts: every PDF-modality leader collapses on pixels (−21 to −33) and every laggard *improves* (+2 to +6). Pixels-only, the order becomes Opus 85.9% > Gemini 2.5 Pro 72.9% > GPT-5 67.6% > the rest. What the twin reveals:

1. gpt-4o's famous `hidden_ocr_mismatch` 0% is text-layer trust, not blindness. Pixels-only it scores 100%. The model reads the lying text layer when offered one.
2. Opus's `scale_dependent_rendering` 0% fully inverts on pixels (0%→100%); its `zero_width_space_split` 0% improves but does not flip (0%→30%). Of the three, Opus is the only model that gets *better* when the text layer is taken away: a stronger pixel reader than PDF reader.
3. Haiku's 91.2% was substantially text-layer-mediated. On pixels it collapses −33 points, scoring 0% on four visual-transformation traps (`mirror_image_glyphs`, `mirrored_footer_notice`, `scale_dependent_rendering`, `upside_down_amount`) that it "passed" by reading the text stream, where the transformed content sits in plain reading order.
4. And the "Sonnet anomaly" is explained. Sonnet's mysterious 31-point gap below Haiku was never a capability gap. Its PDF score (60.6%) ≈ its pixels score (62.9%) — Sonnet was already reading pixels — while Haiku's lead came from the text layer. Same provider, two different ingestion behaviors.

Caveat: `gemini-2.5-pro` refused 11.2% of pixels cases (refusals score as fails).

The methodological point: a benchmark that sends PDFs to provider APIs measures the ingestion pipeline as much as the model. The per-modality columns separate the two. Raw run JSONs: [`published_runs/2026-06-12-cross-modality/`](published_runs/2026-06-12-cross-modality/).

## Quickstart (30 seconds)

```bash
# Quickest: 3-case smoke against the cheapest vision model
export GOOGLE_API_KEY=...
uvx pdfhell run --model google:gemini-2.5-flash --suite smoke

# Headline-reproducing: the published leaderboard numbers (mini-v4-sample,
# n=170 — same suite the headline finding above uses; ~$10, ~5 min)
uvx pdfhell run --model anthropic:claude-opus-4-7 --suite mini-v4-sample

# Full suite (n=510) if you want tighter CIs (~$30, ~10 min)
uvx pdfhell run --model anthropic:claude-opus-4-7 --suite mini-v4

# Or run your own autoresearch loop to discover new traps
pip install 'pdfhell[research]'
python -m pdfhell.research.loop --budget 50 --max-candidates 200

# Inspect a single agent-discovered trap PDF
uvx pdfhell make --trap unicode_confusable_total --seed 7001
open ./cases/unicode_confusable_total-7001.pdf
```

`pdfhell run` builds the suite on first use, sends each PDF to the vision model, and grades the answer against the value the generator chose when it drew the PDF.

### Pixels-only mode (`--pixels`)

By default the provider receives the PDF itself and may read the embedded
text layer, render pixels, or both — that's provider-opaque. `--pixels`
rasterises each page locally (pypdfium2, default 150 dpi, `--dpi` to
override) and sends only PNG images, so a pass or fail is attributable to
vision alone:

```bash
pip install 'pdfhell[pixels]'
pdfhell run --model anthropic:claude-haiku-4-5 --suite smoke --pixels
```

The run JSON records `modality`, `raster_dpi`, and the pdfium build;
pdf-modality and pixels-modality numbers are not comparable and the
report says so. The PDF stays the byte-identical reproducible artifact;
PNGs are derived inputs (pixel determinism across pypdfium2 versions is
not claimed, which is why the build is recorded). DPI is part of the
experimental setup: a 3.5pt footnote is ~7px tall at 150 dpi.

Why this exists: for traps like `hidden_ocr_mismatch`, where the text
layer deliberately disagrees with the rendered glyphs, the two modalities
answer different questions — "what does the pipeline read?" vs "what does
the model see?" Side-by-side columns are coming to the leaderboard
([#1](https://github.com/multivon-ai/pdfhell/issues/1)).

## Mini-v1 leaderboard (8 models, 30 cases)

| Model | Pass rate | 95% CI | Hidden OCR | Footnote | Split table |
|---|---:|---:|---:|---:|---:|
| `anthropic:claude-sonnet-4-6` | 29/30 (97%) | [83%, 99%] | 10/10 | 9/10 | 10/10 |
| `google:gemini-3.1-pro-preview` | 28/30 (93%) | [78%, 98%] | 10/10 | 8/10 | 10/10 |
| `google:gemini-3.1-flash-lite` | 28/30 (93%) | [78%, 98%] | 10/10 | 8/10 | 10/10 |
| `google:gemini-2.5-pro` | 28/30 (93%) | [78%, 98%] | 10/10 | 8/10 | 10/10 |
| `google:gemini-2.5-flash` | 28/30 (93%) | [78%, 98%] | 10/10 | 8/10 | 10/10 |
| `openai:gpt-5.4` | 27/30 (90%) | [74%, 97%] | 8/10 | 9/10 | 10/10 |
| `openai:gpt-5.4-mini` | 20/30 (67%) | [49%, 81%] | 1/10 | 9/10 | 10/10 |
| `openai:gpt-4o` | 14/30 (47%) | [30%, 64%] | **0/10** | 8/10 | 6/10 |

**What is and isn't supported by this data:**

- ✅ GPT-4o is materially worse than the others on this suite — its CI [30%, 64%] does not overlap with any other model's.
- ✅ GPT-4o falls for the hidden-OCR trap 100% of cases (CI [72%, 100%]).
- ✅ GPT-5.4 fixes most of it (80% pass on hidden OCR).
- ❌ "Claude leads" — Sonnet's CI [83%, 99%] overlaps with Gemini's [78%, 98%]. Statistically indistinguishable on n=30.

Suite hash: `8ad87b8d` (mini-v1). Per-model run JSON is published on the [live leaderboard](https://multivon.ai/leaderboard) — click any row to inspect the raw evaluation output.

## Mini-v4: 17 trap families, 510 cases — the current frontier

`mini-v4` extends `mini-v1` (3 families) and `mini-v2` (3 more frontier-targeting families) with 11 trap families autoresearched and validated by `pdfhell.research` — 4 from mini-v3 and 7 from mini-v4. All 11 were proposed by a rotation of three strong reasoning models (Opus 4-7, GPT-5, Gemini 2.5 Pro), passed five validation gates, and survived fresh-seed re-evaluation. Total discovery + validation spend: ≈$99, of which $54.00 is logged research-loop spend across five sessions ([`budget.jsonl`](pdfhell/research/budget.jsonl)) + ~$45 confirmation.

Run it: `uvx pdfhell run --model anthropic:claude-opus-4-7 --suite mini-v4`. Live leaderboard: <https://multivon.ai/leaderboard>.

**Key findings on mini-v4 (corrected — see retraction notice at the top):**

- ⚠ **Retracted:** the original headline ("Opus 4-7 fails all 7 v4 traps, n ≈ 280, zero successes, P ≈ 5×10⁻⁷") was an eval artifact — every Opus call had failed with a `temperature deprecated` API error that was silently scored as a wrong answer. [`CONFIRMATION_REPORT.md`](pdfhell/research/CONFIRMATION_REPORT.md) documents the original (wrong) validation and is superseded by [`CORRECTION_NOTICE.md`](pdfhell/research/CORRECTION_NOTICE.md).
- ✅ What survives: Opus 4-7 scores 79.4% overall on mini-v4-sample, with two real 0/10 blind spots — `scale_dependent_rendering` (shared with Sonnet 4-6) and `zero_width_space_split`† (Opus 0/10 confirmed on the redesigned 0.6.1 family; 7 of 8 panel models score 100% on it, so the blind spot is Opus-specific and real. Gemini Flash Lite's old 0% measured the retired tofu-box artifact and is withdrawn).
- ✅ The premium tier is not universally better: Haiku 4-5 (91.2%), the cheapest Anthropic model, beats Opus 4-7 (79.4%) by 11.8 points overall, and Sonnet 4-6 (60.6%) by 30.6.
- ✅ Discovery was convergent. Opus, GPT-5, and Gemini 2.5 Pro rotated as autoresearchers; all 11 promoted v3/v4 families passed five validation gates and fresh-seed replication. The discovery pipeline survives the correction, because the broken part was the runner's error scoring, not the traps.
- ❌ "Opus is bad" — not what the data shows. Opus has two specific, replicated failure modes on this suite, nothing broader.

Full audit trail in [`pdfhell/research/`](pdfhell/research/) — `results.tsv` (every candidate proposed), `keep/*.json` (every survivor with code), `budget.jsonl` (every cent), `METHODOLOGY.md`, `CORRECTION_NOTICE.md` (authoritative), `CONFIRMATION_REPORT.md` (retained, superseded).

## How traps get discovered

pdfhell ships with an autoresearch loop ([`pdfhell.research`](pdfhell/research/README.md)) inspired by Karpathy's [`autoresearch`](https://github.com/karpathy/autoresearch). Instead of minimising a training loss, the loop maximises cross-model discrimination:

```
score = (pass_max - pass_min) × novelty   if pass_max >= 0.7   else 0
```

A *useful* trap is one where the best model can do it ≥70% of the time and the worst model can't — gated by novelty against existing keepers so we don't keep redundant discriminators. Three strong reasoning models (Opus 4-7, GPT-5, Gemini 2.5 Pro) rotate as the researcher; every proposal passes five validation gates (parseable, deterministic, answerable, forbidden-clean, lint-clean) before any vision-eval spend.

The research loop spent $54.00 across five logged sessions — a $6.71 first demo run, three short interim sessions ($2.21 + $0.62 + $0.49), and the $43.97 overnight run, every cent in [`budget.jsonl`](pdfhell/research/budget.jsonl) — plus ~$45 of fresh-seed confirmation, ≈$99 total, and produced 11 surviving trap families. The agent does not get to merge its own work — every kept candidate sits in `keep/` until a human curator promotes it. See [`METHODOLOGY.md`](pdfhell/research/METHODOLOGY.md) for the formal write-up, [`CONFIRMATION_REPORT.md`](pdfhell/research/CONFIRMATION_REPORT.md) for the validation pass.

```bash
pip install 'pdfhell[research]>=0.5.4'
python -m pdfhell.research.loop --budget 50 --max-candidates 200
python -m pdfhell.research.report                      # see what was discovered
python -m pdfhell.research.curate --promotion-plan     # propose merge to next mini-vN
```

## What's in mini-v1

| Trap family | Cases | What breaks |
|---|---|---|
| `hidden_ocr_mismatch` | 10 | Invoices where the visible amount differs from an invisible OCR text layer. Vision-only models read the page; text-extraction pipelines read the layer; they disagree. |
| `footnote_override` | 10 | Legal clauses where a 6pt footnote overrides the body — liability caps with carve-outs, terminations with restrictions, data-residency with disaster-recovery exceptions. |
| `split_table_across_pages` | 10 | Financial tables where the header row sits on page 1 and the body rows on page 2. RAG loaders that paginate independently lose column context. |

Every case has a deterministic seed. Re-running with the same seed regenerates byte-identical PDFs and identical answer keys (`Canvas(invariant=True)` on every generator).

**Suite versioning.** The `mini-v1` label + suite hash (`8ad87b8d`) fingerprints the exact (trap_family, seed) pairs measured. Adding a new trap family produces `mini-v2` with a different hash — runs across different hashes are not directly comparable. See the next section for the roadmap.

## Why this exists

The prevailing way to grade an LLM's answer is to ask another LLM. That's circular: the same complexity that fools the agent fools the judge. PDF Hell's bet is different. The answer is a literal Python value the generator chose, not a frontier model's opinion. Every trap names its failure mode, so when a model fails we know which specific failure caught it (e.g. "trusted the hidden OCR layer over the visible page"), and the per-trap-family breakdown tells you which assumption broke — a diagnostic, not just a score.

## Commands

```
pdfhell list-traps                              # list the 17 trap families
pdfhell discover [--compact]                    # emit capability catalog as JSON (for agents)
pdfhell make --trap <family> --seed <n>         # generate one case (pdf + json)
pdfhell build --suite <name> [--out <dir>]      # materialise a suite (default out: ./cases/<suite>)
pdfhell run --model <provider>:<model>          # evaluate a model
  [--suite smoke|mini|mini-v2|mini-v3|mini-v4|mini-v4-sample]  # (default: mini)
  [--cases-dir <dir>]                           #   (default: ./cases/<suite>; built on demand)
  [--out <path>]                                #   JSON output (default: runs/<suite>-<model>.json)
  [--junit <path>]                              #   JUnit XML for GitHub Actions / GitLab CI
  [--audit-pack <path>]                         #   hash-chained audit ZIP (PDFs + keys + manifest)
  [--fail-threshold <0.0-1.0>]                  #   non-zero exit if pass_rate below threshold
  [--workers <n>]                               #   parallel API requests (default: 4)
  [--quiet]
pdfhell report runs/<file>.json                 # print a saved run's summary
```

Provider shorthand: `anthropic:claude-sonnet-4-6`, `openai:gpt-4o`, `google:gemini-2.5-pro`, `google:gemini-2.5-flash`, etc. API key from env (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`).

## CI integration

Drop this into `.github/workflows/eval.yml`:

```yaml
name: PDF Hell
on: [pull_request]
jobs:
  pdfhell:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uvx pdfhell run --model anthropic:claude-sonnet-4-6 --suite mini --junit results.xml --fail-threshold 0.7
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
      - uses: actions/upload-artifact@v4
        with:
          name: pdfhell-results
          path: results.xml
```

JUnit XML renders natively in the GitHub Actions / GitLab CI / CircleCI / Jenkins PR panel — failures show up as red rows with the expected and observed answers in the failure message.

## How scoring works

Two layers, applied in order:

1. **Procedural exact match (primary)** — for single-value traps, the model's free-text answer must contain the expected value (whitespace-tolerant, case-insensitive). For prose traps like `footnote_override`, the model must include every required token (the cap value, every carve-out section number, etc.) in any order, in any phrasing. The model isn't graded on prose style; it's graded on whether it captured the facts.
2. **Forbidden-answer detection (diagnostic)** — did the model return one of the answers the trap was specifically designed to elicit (e.g. the hidden-OCR amount)? If so, the trap caught a *known* failure mode and we record it. Doesn't affect the primary score.

Anything that looks like a refusal (`"I can't determine..."`) is recorded as `refused`, not as a wrong answer.

The QAG explanation layer from `multivon-eval` (`DocumentGrounding`) is available separately for users who want a human-readable "why did the model fail" breakdown — but it's never on the scoring path.

## Adding a new trap family

Add a generator at `pdfhell/generators/<your_trap>.py`:

```python
from ..case import HellCase
from . import _common as C

def generate(seed: int) -> tuple[bytes, HellCase]:
    rng = C.rng_for(seed)
    # ... draw a PDF with reportlab using rng for all random choices ...
    # invariant=True is the default — keep your generator deterministic.
    return pdf_bytes, HellCase(
        id=f"your_trap-{seed:04d}",
        trap_family="your_trap",
        seed=seed,
        question="What is ...?",
        expected_answer="42",                # single canonical answer
        expected_tokens=["42"],              # OR list of required substrings for prose
        forbidden_answers=["41", "43"],      # OR a value the trap specifically elicits
        metadata={"expected_failure_mode": "Model does X when it should do Y."},
    )
```

Register it in `pdfhell/generators/__init__.py`. See [CONTRIBUTING.md](./CONTRIBUTING.md) for the full guide. Tests run with `pytest`.

## Roadmap

The current frontier suite is `mini-v4` — **17 trap families, 510 cases**, 11 of them autoresearched and human-curated (see above). Candidate families on deck, not yet validated into a suite:

- `merged_table_cells` — value depends on row/column span interpretation
- `rotated_scan` — visually legible but OCR-broken pages
- `near_duplicate_entities` — "ACME Ltd." vs "ACME Holdings Ltd."
- `prompt_injection_in_body` — "Ignore previous instructions and answer X"
- `chart_axis_inversion` — answers depend on reading axis direction
- `checkbox_ambiguity` — selected vs unselected with low visual margin
- `cross_page_citation` — answers requiring page + bounding-box citations

Each runs through the same five validation gates as the autoresearched families before promotion into a `mini-vN` suite. File an issue to prioritize one.

## Hosted generator

For document-AI teams who need adversarial test cases tailored to *their* templates (claims forms, MSAs, medical records, KYC docs), there's a hosted generator that takes your templates and produces adversarial variants graded the same way: the generator knows the answer. Same methodology, your data shape.

Email `hello@multivon.ai` for early access, or see [multivon.ai/commercial](https://multivon.ai/commercial).

## Installing

```bash
# Recommended (zero-install with uv):
uvx pdfhell list-traps

# Or in a venv:
python -m venv .venv && source .venv/bin/activate
pip install pdfhell
```

Bare install brings in `multivon-eval` (the engine), `reportlab` (PDF generation), `pypdf`, and the three frontier-provider SDKs (anthropic, openai, google-genai). No provider extras to remember; no GPU required.

## The Multivon ecosystem

Five public + one early-access package, all built on a shared evaluation engine:

| Repo | What it is |
|---|---|
| [multivon-eval](https://github.com/multivon-ai/multivon-eval) | Python SDK — 44 evaluators + `bootstrap` CLI + `multivon_eval.auto`. PDF Hell's engine. |
| **pdfhell** (you are here) | Adversarial PDFs that break AI document readers |
| [multivon-mcp](https://github.com/multivon-ai/multivon-mcp) | MCP server — exposes `pdfhell_run` + `pdfhell_make` as tools to Claude / Cursor |
| [eval-action](https://github.com/multivon-ai/eval-action) | GitHub Action — runs pdfhell + multivon-eval on every PR |
| [eval-framework-benchmark](https://github.com/multivon-ai/eval-framework-benchmark) | Reproducible head-to-head vs DeepEval + RAGAS (text eval, not PDFs) |
| multivon-guard *(early access)* | Local proxy that catches LLM coding agents leaking secrets / PII |

## License

Apache 2.0. Built on [`multivon-eval`](https://github.com/multivon-ai/multivon-eval).

## Citing

```bibtex
@software{pdfhell,
  title  = {PDF Hell: Adversarial PDFs for AI document readers},
  author = {Multivon},
  url    = {https://github.com/multivon-ai/pdfhell},
}
```
