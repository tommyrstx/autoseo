# Connecting the Screaming Frog SEO Spider (option B)

The weekly run can use a real Screaming Frog crawl instead of the dummy export. Claude runs the crawl through the **SEO Spider MCP server**, and `scripts/screaming_frog_agent.py` saves the result in the SEO Spider's own export format. Nothing else in the project changes.

Based on Screaming Frog's tutorial: [How To Connect The SEO Spider MCP To Claude.ai & ChatGPT Using Cloudflare Tunnel](https://www.screamingfrog.co.uk/seo-spider/tutorials/how-to-connect-the-seo-spider-mcp-to-claude-ai-chatgpt-using-cloudflare-tunnel/).

## How it fits together

```
GitHub Actions (Monday 01:00 UTC)
  → screaming_frog_agent.py → Claude API (MCP connector)
      → https://<your-subdomain>/mcp  (Cloudflare Tunnel + Cloudflare Access)
          → SEO Spider MCP server on localhost:11435 (on a computer that is switched on)
  ← issues JSON → data/screaming_frog/*.csv → technical_audit.py → dashboard
```

## Requirements
- **A paid SEO Spider licence.** The MCP feature does not work in the free version.
- **A computer that is on during the weekly run,** with the SEO Spider open and its MCP server running. This is the one part of the project that is not cloud-only.
- **A domain on Cloudflare** for the tunnel's public address, and a Cloudflare Zero Trust account.

## Setup steps (from the tutorial)
1. **Start the MCP server.** In the SEO Spider, enable the Node.js runtime and start the MCP server. It runs on `localhost`, port **11435**, in Streamable HTTP mode.
2. **Create a tunnel.** In Cloudflare Zero Trust, create a `cloudflared` tunnel and install it as a service, so it starts with the computer.
3. **Add a public hostname.** Point a subdomain you control at `localhost:11435` with the path `/mcp`.
   > Until step 4 is done, the address is public with no login. Keep the MCP server stopped until then.
4. **Protect it with Cloudflare Access.** Create a self-hosted Access application (leave the path empty) that allows only your email. Turn on Managed OAuth, and add the Claude and ChatGPT callback URLs as allowed redirects.
5. **Connect:**
   - *Claude.ai (for ad-hoc work):* add the address as a custom connector.
   - *This project's weekly run:* add repository secrets `SF_MCP_URL` (the full `https://.../mcp` address) and `SF_MCP_TOKEN`, plus `ANTHROPIC_API_KEY`.

## To confirm before relying on the weekly run
Cloudflare Access is set up for people signing in through a browser (OAuth). The weekly run is automated, and the API's MCP connector sends a single token (`SF_MCP_TOKEN`, sent as a bearer token). Before switching it on, confirm in Cloudflare how Access can let that automated request through (for example a service token, or a policy for this one client). If that is not possible, there are two other options:
- run the crawl on demand from **Claude Desktop**, which connects to the SEO Spider directly, with no tunnel; or
- move the weekly agent to **Claude Managed Agents**, which store OAuth credentials for MCP servers.

## Safety notes (from the tutorial)
- **Review tool calls.** MCP tools can write files and run scripts on the computer, especially after crawling unfamiliar sites. The agent's instructions ask it not to change settings or write outside the SEO Spider's export folder.
- **Client agreements.** Crawl data is sent to Anthropic (or OpenAI) and passes through Cloudflare, so check client agreements first.
- **Expiring sign-ins.** Cloudflare sign-ins expire, so Claude.ai may ask you to log in again.

## If the computer is off
The workflow step is allowed to fail. The previous export stays in place, the dashboard shows its crawl date, and the rest of the run carries on.
