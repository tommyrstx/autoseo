# Claude weekly report (`scripts/claude_report.py`)

## 1. What problem it solves
Six modules produce dozens of findings every week, and someone still has to decide what matters most. This step gives Claude a compact summary of all six results and asks for what a senior SEO would post on a Monday: the three things to fix first, why, and how.

## 2. What goes in and what comes out
- **In:** the six JSON results in `outputs/latest/`, cut down to headlines, KPIs, the top issues, what is new, and the details that explain the "why" (losing queries for decay, competing pages for cannibalisation). About 2,000 tokens.
- **Out:** a short Slack-formatted report, saved to `outputs/latest/ai_report.json`, added to the GitHub job summary, posted to Slack and shown at the top of the dashboard.

## 3. How it decides
- **The numbers come from code, not from Claude.** The Python modules fetch the data and apply the rules. Claude only reads the results and writes. The instructions tell it to use only the numbers given and never to invent figures.
- It ranks priorities by likely impact on clicks, not by how many issues a module found.
- **Optional:** without the `ANTHROPIC_API_KEY` secret it skips quietly, and Slack gets the plain content decay alert instead.
- **Safe failure:** in the workflow, this step can fail without blocking the results or the dashboard.
- **Settings** (in `config.yml`, under `claude_report`): model `claude-opus-5-5`, effort `medium`, and at most 15 issues per module.
- **Safety fallback:** if the model declines a request for policy reasons, the API automatically retries on a fallback model.

## 4. The three most important lines

```python
if not os.environ.get("ANTHROPIC_API_KEY"):
```
Makes the AI step optional, the same way Slack is optional.

```python
data = compact_results()
```
Sends Claude a small summary, not the raw files. That keeps the cost at pennies and the answer focused.

```python
- Use only the numbers in the data. Never invent figures, pages or causes.
```
(in the instructions) The guard rail that keeps the report trustworthy: Claude explains the data, it does not make any up.

## 5. Interview question
**"Why not let Claude scrape the data itself?"**
Because the numbers must be exact and repeatable. Official APIs called by code give the same answer every time; an AI browsing pages does not, and scraping Semrush's interface breaks its terms. So code collects, rules check, and Claude does the part that needs judgement: prioritising and explaining. A next step would be giving Claude the APIs as tools (for example through Semrush's MCP server) so it can dig deeper into a problem it spots.

## Cost
Each run sends about 2,000 to 3,000 tokens in and gets about 1,000 to 4,000 out (including Claude's thinking). At Claude Opus 5.5 prices ($4 per million input tokens, $20 per million output tokens) that is roughly **$0.02 to $0.09 a week**, under **$0.40 a month**. It is billed through an Anthropic API account (pay as you go), not a Claude.ai subscription.
