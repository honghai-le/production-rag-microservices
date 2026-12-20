# ms-site-interaction-mcp

An MCP server that lets an agent use a browser on a fixed list of websites. It follows the FastMCP
style and the `ms_template` layout. The tools are low level and work by element ref, like other
browser MCP servers: open, read, click, type and fill forms.

## Tools

| Tool | What it does |
|---|---|
| `browser_open`, `browser_close` | Start an isolated browser and get its handle; close it |
| `browser_navigate`, `browser_navigate_back`, `browser_manage_tab` | Open pages, go back, open, switch or close tabs |
| `browser_snapshot`, `browser_find` | The page as an accessibility tree with refs (`e1`, `e2`, ...) |
| `browser_get_text`, `browser_screenshot`, `browser_list_tabs` | Read the page |
| `browser_click`, `browser_hover`, `browser_type`, `browser_fill_form`, `browser_select_option`, `browser_press_key` | Act on elements by ref |
| `browser_wait_for`, `browser_handle_dialog` | Wait for text; set the answer to the next dialog |

These optional tools stay off unless `ENABLED_TOOL_TAGS` lists their tag: `browser_evaluate`
(`javascript`), `browser_console_messages` and `browser_network_requests` (`devtools`),
`browser_click_at` (`vision`) and `browser_file_upload` (`files`).

## Safety

- **Site list** (`config/sites.yaml`). A site is `read_only` (read pages, follow links) or `interactive`
  (buttons, typing, forms). Every navigation is checked, every redirect hop too, and so are pop-ups and
  tabs. A host that resolves to a private, loopback, link-local or metadata address is refused.
- **Sensitive steps.** A purchase, a message being sent, or terms being accepted needs the user's
  approval. The tool returns an MCP `input_required` result, and the client asks the user. An approval
  only covers the same action on the same element of the same page. An account change is always refused.
  A client older than protocol 2026-07-28 cannot answer mid-call, so the step is refused.
- **No secrets.** Password, code and payment fields are never typed into. The browser policy also turns
  off autofill and the password manager.
- **Untrusted content.** Page text reaches the agent inside `<website-content>`, labelled as data.
- **Isolation.** Sessions are keyed by tenant and user from the verified token, never from tool
  arguments. There are an idle timeout, an absolute cap and a per-user limit.

## Layout

```
src/domains           site policy, snapshot refs, action rules, sessions (no I/O)
src/applications      use cases and ports (BrowserPort, SessionStorePort, ...)
src/infrastructures   Playwright driver, AgentCore and local browsers, DynamoDB/memory stores, DNS
src/presenters/mcp    FastMCP server, tools, auth, confirmation round trip, middleware
```

## Runtime

- **Deployed:** browsers run in Amazon Bedrock AgentCore Browser, driven over CDP. Sessions live in
  DynamoDB with a TTL, and the server is stateless HTTP behind an internal ALB with OAuth (JWT).
- **Local:** `BROWSER_BACKEND=local` runs Chromium in this process with sessions in memory. See
  `.env.example`.
- **Approvals** are sealed with `MCP_REQUEST_STATE_KEY`, which every task must share, so a retry can
  land on any task. During a rotation `MCP_REQUEST_STATE_PREVIOUS_KEY` still opens the old ones.
- **Deploy:** the `rag-site-interaction` stack in [`infra/`](../infra). It creates the browser, its
  network allowlist, the sessions table and the key secret.

## Known limits

- The browser routes each request through the guard, which adds a little latency.
- Between tool calls a page is not watched. Tabs are checked again at the start of the next call.
- DNS is checked from the service's network, not the browser's. The network allowlist in the CDK stack
  covers the browser itself.
- Sensitive steps are recognised by their labels only.
- Parallel calls on one handle: the last write wins on refs.
