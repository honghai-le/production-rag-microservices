# config

Configuration shared by more than one service. Each file has a `version`, which the services return with every decision, so a log line always says which scope and which FAQ were in force.

| File | What it holds | Read by | In AWS |
|---|---|---|---|
| [`scope.yaml`](scope.yaml) | The assistant's purpose, covered topics and refused topics | ms-query-translator (topic labels), ms-routing (refused topics, reasoning prompt) | AppConfig profile `assistant-scope` |
| [`faq.yaml`](faq.yaml) | Approved fixed answers, each with a UUID | ms-query-translator (questions only), ms-retriever (answers) | Bundled in the images for now; a database later |

ms-routing's own rules stay in [`ms-routing/policy/policy.yaml`](../ms-routing/policy/policy.yaml): they belong to one service.

## How the services get them

- **Docker images** copy `config/` into `/app/config/` (the images are built from the repository root). With `SCOPE_SOURCE=file` or `FAQ_SOURCE=file`, a service reads the bundled copy.
- **AWS AppConfig** serves `scope.yaml` as a freeform YAML profile. The services poll it every `CONFIG_REFRESH_SECONDS` and keep the last good version when a reload fails. A service that has never loaded a scope refuses to start.
- **The FAQ** is read from the bundled file until it moves to a database. Only the `FaqSource` adapter in ms-query-translator and the `FaqStore` adapter in ms-retriever change then.

## Changing them

- Change them only through a pull request. CI re-runs the golden set, including near misses for each FAQ entry, because a new topic or a new wording changes how questions are labeled.
- Never change a topic id or an FAQ id in place: add a new one and remove the old one.
- During a rollout the translator and ms-retriever can briefly hold different FAQ versions. An id that ms-retriever does not know is a miss, and ms-chatbot searches the knowledge base instead.
