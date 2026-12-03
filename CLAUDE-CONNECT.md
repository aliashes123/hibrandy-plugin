# Brandy in Claude

The Brandy plugin gives Claude eleven skills. Eight work locally with no account. Three account workflows read a connected Brandy workspace through a connection at `https://hibrandy.com/mcp`. Full, current steps: https://hibrandy.com/docs/assistants

## Install the plugin in Claude Code

Extract `hibrandy-claude-0.3.0.zip` to a folder you keep. Its root contains `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `skills/` and `assets/`. It has no hooks.

Try it for one session:

```powershell
claude --plugin-dir "D:\Brandy\hibrandy-claude"
```

Or validate, register the folder as a local marketplace and install:

```powershell
claude plugin validate "D:\Brandy\hibrandy-claude"
claude plugin marketplace add "D:\Brandy\hibrandy-claude"
claude plugin install hibrandy@hibrandy
```

Start a fresh session and run `/hibrandy:technical-audit` with a file or two. All eleven skills should appear and nothing should ask you to sign in. The local audit tool needs Python 3.11 or newer; without Python the skills review files you supply.

## Connect your Brandy workspace

Read only by default (scope `campaigns:read`). On the Brandy approval page you can also tick **Also allow changes** (scope `campaigns:write`, brand owners and admins only). Your assistant can then add, pause or resume prompts, add or remove competitors, set the analysis schedule and start an analysis; before an analysis starts it shows the credits it uses and asks you to agree. Billing, plans and account settings stay in the Brandy dashboard.

**Claude Code**

```powershell
claude mcp add --transport http --scope user hibrandy https://hibrandy.com/mcp
```

Then type `/mcp`, choose **hibrandy** and sign in.

**Claude on the web or desktop** (plans with custom connectors): open **Settings, Connectors**, add a custom connector named Brandy with the URL `https://hibrandy.com/mcp`, then choose **Connect**.

Your browser opens a Brandy page. Sign in with Google or with email and password, check the account shown and choose **Allow this connection**. Never paste passwords, tokens, cookies or payment details into chat.

Try: "List my Brandy brands and when data was last collected." or "Which websites are cited most in AI answers about my brand this month?"

## Disconnect

```powershell
claude mcp remove hibrandy --scope user
```

On the web or desktop, remove the Brandy connector under **Settings, Connectors**. Disconnecting never deletes workspace data. Connecting never starts collection, schedules, emails or publishing.

See [user workflows](USER-GUIDE.md). Claude Code references: [plugin commands](https://code.claude.com/docs/en/plugins/cli-reference), [local marketplaces](https://code.claude.com/docs/en/plugin-marketplaces), [HTTP MCP and authentication](https://code.claude.com/docs/en/mcp).
