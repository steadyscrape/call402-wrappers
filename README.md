# Call402 wrappers

Thin Python wrappers so [LangChain](https://www.langchain.com/) and [CrewAI](https://www.crewai.com/) agents can call [Call402](https://call402.dev) tools through the existing REST routes and x402 payment flow. No extra platform and no extra logic. The packages hold no wallet and no keys. The caller signs payment with their own wallet. Empty or invalid calls are not charged.

| Package | Install |
|---|---|
| [`langchain-call402`](./langchain-call402) | `pip install "git+https://github.com/steadyscrape/call402-wrappers.git#subdirectory=langchain-call402"` |
| [`crewai-call402`](./crewai-call402) | `pip install "git+https://github.com/steadyscrape/call402-wrappers.git#subdirectory=crewai-call402"` |

Each README has a worked example. A one-file skill for coding agents (Claude Code, Cursor, Codex, and similar) is in [`SKILL.md`](./SKILL.md); drop it into the agent's skills folder to teach it how to pay and call the 19 tools. Prices are the live Call402 prices. See https://call402.dev and https://api.call402.dev/v1/pricing.

Operated by SteadyScrape S.R.L. (Costa Rica). [Terms](https://call402.dev/terms) · [Privacy](https://call402.dev/privacy)

MIT license.
