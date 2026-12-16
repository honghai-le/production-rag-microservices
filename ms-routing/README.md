# ms-routing

Sends each labeled query from `ms-query-translator` to a scenario: RAG, fixed answer, clarify, small talk, refuse or handoff. It is plain code that reads a versioned policy file: the model labels the query, and the policy decides where it goes.

> **Template:** the structure, contract and configuration are in place. The logic is still `TODO`.

## Contract

This is an internal gRPC service, called by ms-chatbot. The contract is [`rag.routing.v1.RoutingService/Route`](../protos/rag/routing/v1/routing.proto).

```bash
# The user context comes from the verified token in ms-chatbot, never from a model.
grpcurl -plaintext -H 'x-request-id: it_123' -d '{
  "interaction_id": "it_123",
  "user": {"user_id": "u_1", "tenant": "acme", "roles": ["staff"]},
  "queries": [{"query": "What is the refund policy for annual plans?", "label": "knowledge_question", "language": "en"}]
}' localhost:50051 rag.routing.v1.RoutingService/Route
```

```json
{
  "decisions": [
    {"query": "What is the refund policy for annual plans?", "label": "knowledge_question",
     "scenario": "SCENARIO_RAG", "reasonCode": "label.knowledge_question"}
  ],
  "policyVersion": "2026-12-16.1"
}
```

The label is sent as text, not as the translator's enum, so this contract does not depend on the translator's.

## Policy: checked in order, first match wins

| Order | Check | Scenario |
|---|---|---|
| 1 | Emergency stop: the label or topic is switched off | `STOPPED` (a fixed notice and a handoff offer) |
| 2 | Mandatory handoff: the label is `needs_human`, or a handoff keyword matches | `HANDOFF` |
| 3 | An approved fixed answer matches and is still valid | `FIXED_ANSWER` (no model call) |
| 4 | Fallback by label: `chitchat`, `out_of_scope`, `unclear` | `CHITCHAT`, `REFUSE`, `CLARIFY` |
| 5 | The label is `knowledge_question` or `about_attachment` | `RAG` |

Rules:

- A model's label can only make a route safer. It never overrides a mandatory rule.
- An unknown label goes to `CLARIFY`.
- Every decision carries `reason_code` and `policy_version`. ms-chatbot logs them with the `interaction_id`.

The policy lives in [`policy/policy.yaml`](policy/policy.yaml), versioned in Git. In AWS it is deployed through AWS AppConfig, so a change rolls out gradually and rolls back in one step, without a redeploy. If a reload fails, the service keeps the last good policy. If it has never loaded one, `Route` fails (`UNAVAILABLE`, or `FAILED_PRECONDITION` for an invalid policy) and ms-chatbot hands off instead of guessing a route.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | gRPC reflection is turned off in `production` |
| `AWS_REGION` | `us-east-1` | AppConfig Region |
| `GRPC_PORT`, `GRPC_MAX_CONCURRENT_RPCS`, `GRPC_MAX_MESSAGE_BYTES`, `GRPC_SHUTDOWN_GRACE_SECONDS` | `50051`, `200`, 4 MiB, `20` | gRPC server |
| `POLICY_SOURCE` | `file` | `file` or `appconfig` |
| `POLICY_FILE` | `policy/policy.yaml` | Path when `POLICY_SOURCE=file` |
| `APPCONFIG_APPLICATION`, `APPCONFIG_ENVIRONMENT`, `APPCONFIG_PROFILE` | `rag`, `dev`, `routing-policy` | AppConfig identifiers when `POLICY_SOURCE=appconfig` |
| `POLICY_REFRESH_SECONDS` | `60` | How often the policy is reloaded |

## Layout

```
server.py                    starts the gRPC server
policy/policy.yaml           the routing policy (versioned)
src/
├── configs/settings.py
├── domains/                 Scenario, UserContext, LabeledQuery, RoutingDecision, Policy and the ordered checks
├── applications/            RouteQueries use case, PolicySource port, DTOs, errors
├── infrastructures/policies/  YAML and AppConfig loaders, the parser, a refreshing source that keeps the last good policy
└── presenters/grpc/         server, servicer, error mapping, metadata, health check
generated/                   gRPC code generated from protos/ (not committed)
tests/                       grpc/, unit/
```

## Run and deploy

```bash
docker build --platform linux/arm64 -f ms-routing/Dockerfile -t ms-routing .   # from the repository root
```

It runs on ECS Fargate behind ECS Service Connect as `routing:50051` ([`Dockerfile`](Dockerfile), [`template.yaml`](template.yaml)).
