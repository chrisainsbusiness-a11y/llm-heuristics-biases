# Heuristics and Biases in Claude, ChatGPT, and Grok

**Christian Ainsworth** · University of Missouri · PSYCH 4010W, Fall 2026

**[Read the paper →](https://chrisainsbusiness-a11y.github.io/llm-heuristics-biases/)**

Do large language models fall for the same thinking traps as people, and does asking them to reason step by step help? This project tested three current fast LLMs (Claude Haiku 5.5, GPT-6 Luna and Grok 4.20) on three classic tasks from the heuristics and biases literature: the Cognitive Reflection Test, risky-choice framing, and base-rate problems.

## Design

- 34 prompts: famous published items plus newly written versions with the same logic
- 2 prompts: a quick answer vs. "Let's think step by step"
- 3 models × 10 runs per cell = **2,040 responses**, collected through each company's API on December 15, 2026
- Option order counterbalanced on every framing item

## Main findings

- **CRT and Bayesian base-rate problems:** near ceiling (97% and 94% correct), with almost no humanlike intuitive errors.
- **Engineer-lawyer problems:** every model answered with the exact base rate on every trial, the opposite of human base-rate neglect.
- **Framing:** the one task where models looked human. All three chose the sure option in gain frames and shifted toward the gamble in loss frames.
- **Step-by-step prompting** reduced the framing effect for Claude and ChatGPT but more than doubled it for Grok, whose reasoning recognized the classic experiment and chose "the typical human answer."
- **Option order:** Grok's quick answers mostly picked whichever option was listed second, a position bias that counterbalancing revealed.
- **No evidence of memorization:** new versions of the problems were answered as accurately as the famous originals.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The rendered paper (what the website shows) |
| `paper.qmd` | The paper source (Quarto, APA style via [apaquarto](https://github.com/wjschne/apaquarto)) |
| `references.bib` | References |
| `items.csv` | All 34 item prompts with correct and intuitive answers |
| `scored.csv` | All 2,040 responses, automatically coded |
| `pilot_results.csv` | The 90 hand-run pilot responses |
| `analysis_full.R` | Tables, figures and regression for the full study |
| `analysis.R` | Pilot tables and figure |
| `collect.py` | Sends every item to every model through the API and logs responses |
| `score.py` | Codes each response (correct / intuitive / atypical / declined; sure / risky) |
| `fix_blanks.py` | Flags blank or cut-off responses for re-running |

## Reproducing the study

1. Get API keys from Anthropic, OpenAI and xAI and set them as the environment variables `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` and `XAI_API_KEY`.
2. `pip install anthropic openai`, then, in this folder, run `python collect.py` and `python score.py`.
3. Render the paper with Quarto 1.9 or newer and R (ggplot2, knitr, svglite): `quarto render paper.qmd`.

Model versions change over time, so new runs may not match these results exactly.
