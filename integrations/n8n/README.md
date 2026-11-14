# ULTRON n8n Bridge Status workflow

This starter workflow reads ULTRON's authenticated Bridge status endpoint. It is deliberately read-only: it does not create missions, call tools, or change ULTRON state. It can be run manually and is scheduled every five minutes after activation.

## Import and configure

1. Import `ultron-bridge-status.json` into n8n.
2. In **Set ULTRON URL**, replace the placeholder with the base URL of ULTRON that n8n can reach. Use a trusted HTTPS URL; `localhost` from n8n points to the n8n host, not necessarily your Windows PC. Do not expose the API directly to the public internet without TLS and access controls.
3. Create an n8n **Header Auth** credential named `ULTRON Bridge Read Only`. Set header name to `Authorization` and value to `Bearer <ULTRON bridge token>`. Store the secret in n8n's credential vault; do not paste it into the workflow JSON or chat.
4. Issue a dedicated ULTRON Bridge token for an `OPERATOR` client with only `bridge:status:read`. Do not use an owner token. If your version cannot assign a narrow scope, stop and use an approved token-management path before connecting.
5. Select that credential on **Read ULTRON Bridge Status**, run **Manual Test**, then activate the workflow if the result is correct.

The workflow calls only `GET /api/v1/bridge/status`. ULTRON's Bridge API authenticates with an `Authorization: Bearer` header and enforces token scopes. Keep the URL private and use a private network or authenticated HTTPS tunnel. The response includes project metadata and provider configured/not-configured flags; it does not include provider secrets.

## Troubleshooting

- **401**: the Header Auth credential is missing or the Bridge token is invalid, expired, or revoked.
- **403**: the token lacks `bridge:status:read` or its client is inactive.
- **Connection timeout**: n8n cannot route to the ULTRON base URL. A URL that works on the Windows machine may not work from n8n Cloud.
- **404**: verify that the base URL is the ULTRON API host and includes no `/api/v1` suffix; the workflow appends the endpoint path.

This is an integration template, not a live connection. The n8n instance URL, reachable ULTRON HTTPS URL, and a newly issued Bridge token must be configured in their respective systems.
