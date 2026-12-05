"""One place that calls Claude. Every agent goes through `Model.call`, which returns parsed JSON (the API's
structured outputs guarantee it matches the schema), token usage, cost and time.

Dry run (`dry_run=True`, or no `anthropic` package installed and dry run asked for): nothing is sent; the
prompt is recorded and its input tokens are estimated as characters / 4. That estimate is only for planning
the cost of a paid run; real runs record the exact counts the API returns.
"""
import json
import os
import time

# Published first-party prices, USD per million tokens (input, output), as listed in the Anthropic model
# table cached 2026-11-03. Thinking tokens are billed as output.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}

DEFAULT_MODEL = os.environ.get("OJRAG_MODEL", "claude-opus-5-5")


class Ledger:
    """Every call made in one question: agent, model, tokens, cost, ms. Summed for METRICS.md."""

    def __init__(self):
        self.calls = []

    def add(self, **kw):
        self.calls.append(kw)

    def totals(self):
        return {
            "calls": len(self.calls),
            "input_tokens": sum(c["input_tokens"] for c in self.calls),
            "output_tokens": sum(c["output_tokens"] for c in self.calls),
            "cost_usd": round(sum(c["cost_usd"] for c in self.calls), 6),
            "model_ms": round(sum(c["ms"] for c in self.calls), 1),
            "estimated": any(c.get("estimated") for c in self.calls),
        }


class Model:
    def __init__(self, name=DEFAULT_MODEL, dry_run=False):
        self.name = name
        self.dry_run = dry_run
        self._client = None
        if not dry_run:
            try:
                import anthropic
            except ImportError:
                raise SystemExit('Answering needs the Anthropic SDK: pip install "oj-rag[model]", then set '
                                 'ANTHROPIC_API_KEY. Search, tables, sql and --dry-run work without it.')
            self._client = anthropic.Anthropic()

    def call(self, agent, system, user, schema, effort, ledger, max_tokens=16000):
        if self.dry_run:
            est_in = (len(system) + len(user) + len(json.dumps(schema))) // 4
            ledger.add(agent=agent, model=self.name, input_tokens=est_in, output_tokens=0, cost_usd=0.0,
                       ms=0.0, estimated=True, prompt_chars=len(system) + len(user))
            return None
        t = time.perf_counter()
        resp = self._client.messages.create(
            model=self.name,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        )
        ms = (time.perf_counter() - t) * 1000
        pin, pout = PRICES.get(self.name, (0.0, 0.0))
        cost = resp.usage.input_tokens * pin / 1e6 + resp.usage.output_tokens * pout / 1e6
        ledger.add(agent=agent, model=self.name, input_tokens=resp.usage.input_tokens,
                   output_tokens=resp.usage.output_tokens, cost_usd=cost, ms=ms, estimated=False,
                   stop_reason=resp.stop_reason, priced=self.name in PRICES)
        if resp.stop_reason == "refusal":
            return {"_refused": True}
        if resp.stop_reason == "max_tokens":
            return {"_cut_off": True}
        text = next(b.text for b in resp.content if b.type == "text")
        return json.loads(text)
