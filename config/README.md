# config

Configuration shared by more than one service. Each YAML file has a `version`, which the services return with every decision, so a log line always says which scope, FAQ and policy were in force. (The `version` in `feature-flags.json` is the AppConfig format version; each response says which planner ran in `modelId` and `promptVersion` instead.)

| File | What it holds | Read by | In AWS |
|---|---|---|---|
| [`scope.yaml`](scope.yaml) | The assistant's purpose, covered topics and refused topics | ms-query-translator (topic labels), ms-routing and ms-orchestrator (refused topics, prompts) | AppConfig profile `assistant-scope` |
| [`faq.yaml`](faq.yaml) | Approved fixed answers, each with a UUID | ms-query-translator and ms-orchestrator (questions only), ms-retriever (answers) | Bundled in the images for now; a database later |
| [`sites.yaml`](sites.yaml) | The websites the browser may open (each `read_only` or `interactive`), the sensitive actions and how each is handled, protected fields, asset domains | ms-site-interaction-mcp | AppConfig profile `browser-sites`; the browser's DNS allowlist is built from the file at deploy |
| [`policy.yaml`](policy.yaml) | The routing rules: emergency stop, hard handoffs, signals, priorities, queues, the clarify limit, the action of each label | ms-routing and ms-orchestrator (the same rules for both planning paths) | AppConfig profile `routing-policy` |
| [`feature-flags.json`](feature-flags.json) | The starting values of the feature flags. Today one: `orchestrator_agent_planner` (on: agent planner, off: single planner) | ms-orchestrator, on every turn | AppConfig feature-flag profile `feature-flags` |

`policy.yaml` was ms-routing's own file until ms-orchestrator came. It lives here so that a turn gets the same decision whichever planning path ms-chatbot uses.

## How the services get them

- **Docker images** copy `config/` into `/app/config/` (the images are built from the repository root). With `SCOPE_SOURCE=file`, `POLICY_SOURCE=file`, `FAQ_SOURCE=file` or `SITE_POLICY_SOURCE=file`, a service reads the bundled copy.
- **AWS AppConfig** serves `scope.yaml`, `policy.yaml` and `sites.yaml` as freeform YAML profiles, and `feature-flags.json` as a feature-flag profile. The services poll them every `CONFIG_REFRESH_SECONDS` and keep the last good version when a reload fails. A service that has never loaded the files it needs refuses to start.
- **The FAQ** is read from the bundled file until it moves to a database. Only the FAQ source adapters (ms-query-translator, ms-orchestrator) and the `FaqStore` adapter in ms-retriever change then.

## Changing them

- Change them only through a pull request. CI re-runs the golden set, including near misses for each FAQ entry, because a new topic or a new wording changes how questions are labeled.
- Never change a topic id or an FAQ id in place: add a new one and remove the old one.
- A site added to `sites.yaml` needs a deploy, not only an AppConfig change: the browser's DNS allowlist is built from the file.
- Feature flags are the exception to "only through a pull request": switch them in AppConfig (console or CLI), which rolls the change out with the linear deployment strategy and needs no image. The file holds the starting values; a deploy that changes it rolls them out again. Locally there is no flag: `PLANNER_STRATEGY` picks the planner.
- During a rollout the translator and ms-retriever can briefly hold different FAQ versions. An id that ms-retriever does not know is a miss, and ms-chatbot searches the knowledge base instead.
