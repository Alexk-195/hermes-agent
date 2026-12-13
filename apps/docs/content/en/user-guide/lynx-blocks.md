---
sidebar_label: "Lynx Blocks additions"
title: "Lynx Blocks additions"
description: "Settings and behaviour added by the lynx-blocks branch: the OpenRouter flex service tier"
---

# Lynx Blocks additions

Features of the `lynx-blocks` branch that Hermes itself does not ship. Choose the speed values
`normal | fast | priority | ultrafast | flex | auto | cold` for `agent.service_tier` as described in
[Configuration](./configuration.mdx); this page covers `flex`.

## Flex tier on OpenRouter

`agent.service_tier: flex` is the opposite trade-off: lower price, lower processing priority. It applies only to the `openrouter` provider (base URL `openrouter.ai`) and sends top-level `service_tier: "flex"` on every main-model request; other providers never receive it, and it is not part of `/fast` or the speed pickers.

```yaml
agent:
  service_tier: flex
provider_routing:
  only: [primeintellect]    # optional: pin the provider; flex is chosen by service_tier
```

- Hermes asks OpenRouter's public `/api/v1/models/<id>/endpoints` whether the model has a flex endpoint (cached 24 h under `HERMES_HOME/cache`). A model without one is sent no tier; when the lookup fails, flex is sent anyway and logged once (OpenRouter then routes at the standard price).
- OpenRouter tries flex endpoints first and falls back only to endpoints priced at or below them on both input and output. When the flex endpoint is the cheapest for its model there is no fallback, so a flex capacity error comes back; Hermes treats it like any 429/502/503 and retries with backoff.
- The served tier comes back as top-level `service_tier` in the response. For a request served on flex, Hermes books the `usage.cost` OpenRouter reports (billing follows the endpoint that served it); no flex prices are built in.
