# Brandy in ChatGPT and Codex

The Brandy plugin gives Codex eleven skills. Eight work locally with no account. Three account workflows read a connected Brandy workspace through a connection at `https://hibrandy.com/mcp`. Full, current steps: https://hibrandy.com/docs/assistants

## Install the plugin in Codex

Extract `hibrandy-openai-0.3.0.zip` into its own folder. The root contains `plugin.json`, `skills/`, `assets/` and `.agents/plugins/marketplace.json`. It has no hooks or credential files.

Substitute your own folder path:

```powershell
codex plugin marketplace add "D:\Brandy\hibrandy-openai"
codex plugin add hibrandy@hibrandy
codex plugin list --marketplace hibrandy --json
```

The Codex desktop app can also add the local marketplace from its plugin settings. Open a fresh chat and ask: "Use the Brandy technical-audit skill on my supplied HTML, with no account connection." The local audit tool needs Python 3.11 or newer; without Python the skills review files you supply.

## Connect your Brandy workspace

Read only by default (scope `campaigns:read`). On the Brandy approval page you can also tick **Also allow changes** (scope `campaigns:write`, brand owners and admins only). Your assistant can then add, pause or resume prompts, add or remove competitors, set the analysis schedule and start an analysis; before an analysis starts it shows the credits it uses and asks you to agree. Billing, plans and account settings stay in the Brandy dashboard. To allow changes from Codex, log in with `--scopes "campaigns:read campaigns:write"` and tick the box on the approval page.

**Codex**

```powershell
codex mcp add hibrandy --url https://hibrandy.com/mcp
codex mcp login hibrandy --scopes campaigns:read
```

The add command may start sign-in straight away; run the login command only if it does not.

**ChatGPT** (plans with developer mode): in **Settings, Apps and Connectors**, turn on developer mode, create a connector named Brandy with the URL `https://hibrandy.com/mcp` and choose OAuth.

Your browser opens a Brandy page. Sign in with Google or with email and password, check which app is asking and choose **Allow this connection**. Never paste passwords, tokens, cookies or payment details into chat.

Try: "How does my AI visibility compare with my competitors over the last 30 days?"

## Disconnect

```powershell
codex mcp logout hibrandy
codex mcp remove hibrandy
```

In ChatGPT, delete the Brandy connector from its settings. Disconnecting never deletes workspace data. Connecting never starts collection, schedules, emails or publishing.

See [user workflows](USER-GUIDE.md), [OpenAI plugin packaging](https://developers.openai.com/plugins/build/plugins) and [developer commands](https://learn.chatgpt.com/docs/developer-commands).
