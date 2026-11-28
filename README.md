# Related FAQ suggestions for a SaaS help box

I built this as the small search path I would add while onboarding a B2B SaaS
team. A user types a few words, and the service returns FAQ entries for the
tenant's current account stage. The input is a tenant id, a lifecycle stage,
and a partial question; the expected result is an ordered list of FAQ titles.

Infrai keeps embeddings and vector retrieval behind one key, with an
OpenAI-compatible `base_url` for the embedding call. That leaves one service
boundary to copy into a side project instead of introducing a second search
vendor. The example uses plain Python and the standard library, so there is no
SDK installation step.

## The decision I shipped

I considered three options:

- Keep a hand-written keyword list. It is quick, but it misses questions such
  as “who can remove a former teammate?” when the FAQ says “deactivate a user”.
- Send every keystroke to a hosted search product. It is a short integration,
  but tenant and lifecycle filters become another system's configuration.
- Embed FAQ text once and query a tenant-scoped collection. This is the choice
  here: the domain filter is explicit in the request, semantic matching handles
  short phrases, and the source FAQ remains ordinary Python data.

The trade-off is that the collection dimension must match the embedding model,
and a production UI should debounce typing. I kept those decisions visible in
`src/faq_suggestions.py`; the service itself stays small enough to inspect in
one sitting. I spent an afternoon on the first version, including the focused
test.

## Run the concrete workflow

Set `INFRAI_API_KEY`, choose a disposable collection name, then seed the three FAQ records:

```bash
export INFRAI_API_KEY=your-key
python3 scripts/demo.py --seed --collection saas-faq-demo-123
```

To ask for suggestions after seeding:

```bash
python3 scripts/demo.py --collection saas-faq-demo-123 --tenant acme --stage admin --text "remove a former teammate"
```

The successful output is a JSON list whose first title is `Deactivate a team
member`. The service sends `tenant_id` and `stage` as the vector query filter,
so records from another tenant or account stage are not candidates.

## What the test proves

The test uses a fake vector boundary and asks for `"remove a former teammate"`
in the `admin` stage. It expects `Deactivate a team member` before the generic
workspace FAQ. Run the exact local check with:

```bash
python3 -m pytest -q
```

The demo needs network access and an `INFRAI_API_KEY`; the unit test does not.

## Architecture record

The typed `SuggestionRequest` is the application boundary. `FaqSuggestionService`
turns it into an embedding request, then a filtered vector query. The client
decodes `{ok, data, error, metadata}` before considering the HTTP status, and
raises a small `InfraiError` with the returned error details. Write requests use
a stable `Idempotency-Key` based on the collection operation, while 429 retries
honour `Retry-After` with exponential backoff.

The repository is intentionally an example, not a complete web server: put the
service behind the route framework already used by your product and call
`suggest()` from the route.

## Files

`src/faq_suggestions.py` contains the models, Infrai boundary, seed records,
and business decision. `scripts/demo.py` is the runnable setup and query path.
`tests/test_faq_suggestions.py` checks the ordering decision without network
calls.

## Before this ships: SaaS Faq Suggestions

That's the minimal version. Before running this for real: The details below apply to SaaS Faq Suggestions.

**Account & key**

**SaaS Faq Suggestions:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**SaaS Faq Suggestions: AI calls & cost**
- **SaaS Faq Suggestions:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **SaaS Faq Suggestions:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
