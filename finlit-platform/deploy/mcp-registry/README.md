# Official MCP Registry entry

**On hold since 21 Dec 2026:** the server answers administrators only until its plan is decided (the owner, task #905). The entry was still active on
22 Dec 2026. Do not publish a new version. To withdraw it when the owner says so: steps 1, 2 and 4 below, sign in (step 5's `login`), then
`mcp-publisher status --status deleted --message "Closed for now" com.finlitventures/finlit 1.0.0`, which hides it from the default lists
(`deprecated` keeps it visible with a warning; `active` brings it back), then step 6. Not run yet.

`server.json` lists FinLit's AI-assistant connector (`https://finlitventures.com/mcp`) in the official MCP Registry
(`registry.modelcontextprotocol.io`) as `com.finlitventures/finlit` (task #678, S10). Other MCP directories (PulseMCP,
Glama and others) read their lists from this registry.

## Proof that the domain is ours

The registry checks `https://finlitventures.com/.well-known/mcp-registry-auth` (file:
`frontend/public/.well-known/mcp-registry-auth`). It holds one line, `v=MCPv1; k=ed25519; p=<public key>`. A public
key is not a secret.

The matching private key was used once to sign in and publish, then deleted. It is not stored anywhere: not in the repo,
not on the server and not in GitHub settings.

## Publishing a new version

Do this when the tool list, the title or the description changes, or when `protocol.SERVER_VERSION` moves.

1. Make a new key pair on your own computer:
   `openssl genpkey -algorithm Ed25519 -out key.pem`
2. Put the new public key line in `frontend/public/.well-known/mcp-registry-auth`:
   `echo "v=MCPv1; k=ed25519; p=$(openssl pkey -in key.pem -pubout -outform DER | tail -c 32 | base64)"`
3. Raise `version` in `server.json`. It must match `SERVER_VERSION` in `backend/finlit/mcp/protocol.py`, and the
   registry refuses a version it already has.
4. Merge, and wait until the new file is live (`curl https://finlitventures.com/.well-known/mcp-registry-auth`).
5. Get `mcp-publisher` from the registry's GitHub releases, then, from this folder:
   `mcp-publisher login http --domain finlitventures.com --private-key "$(openssl pkey -in key.pem -noout -text | grep -A3 'priv:' | tail -n +2 | tr -d ' :\n')"`,
   `mcp-publisher validate` and `mcp-publisher publish`.
6. Delete `key.pem` and run `mcp-publisher logout`.
7. Check the entry: `curl "https://registry.modelcontextprotocol.io/v0.1/servers?search=com.finlitventures/finlit"`.

`backend/tests/test_mcp_registry_678.py` checks that the entry stays valid (name, lengths, address, version) and that
the proof file is one well-formed line served as plain text.
