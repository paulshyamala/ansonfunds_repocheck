# Kanvas

Kanvas is an open source visual workspace for your AI agent, on any screen with a browser. Think of it as generative UI for your agent: connect it over MCP, then talk or type, and it shows you the chart, checklist, table, code or draft you are talking about. Use the hosted version, free to try, or run it yourself.

[Website](https://open-kanvas.ai) · [Hosted version](https://kanvas.host) · [Self-hosting](docs/operations/self-hosting.md) · [Docs](docs/README.md) · [Screenshots](https://open-kanvas.ai/#gallery) · [Contributing](CONTRIBUTING.md)

<table>
<tr>
  <td align="center" width="20%"><a href="docs/images/001.png"><img src="docs/images/thumbs/001.webp" alt="World choropleth map" width="160"></a><br>Choropleth</td>
  <td align="center" width="20%"><a href="docs/images/008.png"><img src="docs/images/thumbs/008.webp" alt="Data chart dashboard" width="160"></a><br>Data charts</td>
  <td align="center" width="20%"><a href="docs/images/024.png"><img src="docs/images/thumbs/024.webp" alt="File tree and code diff" width="160"></a><br>Code</td>
  <td align="center" width="20%"><a href="docs/images/033.png"><img src="docs/images/thumbs/033.webp" alt="Interactive checklist" width="160"></a><br>Checklist</td>
  <td align="center" width="20%"><a href="docs/images/035.png"><img src="docs/images/thumbs/035.webp" alt="Calendar schedule" width="160"></a><br>Calendar</td>
</tr>
<tr>
  <td align="center" width="20%"><a href="docs/images/040.png"><img src="docs/images/thumbs/040.webp" alt="Digital information signage" width="160"></a><br>Signage</td>
  <td align="center" width="20%"><a href="docs/images/048.png"><img src="docs/images/thumbs/048.webp" alt="Weather forecast" width="160"></a><br>Weather</td>
  <td align="center" width="20%"><a href="docs/images/067.png"><img src="docs/images/thumbs/067.webp" alt="Study flashcards" width="160"></a><br>Flashcards</td>
  <td align="center" width="20%"><a href="docs/images/096.png"><img src="docs/images/thumbs/096.webp" alt="Presentation slide" width="160"></a><br>Presentations</td>
  <td align="center" width="20%"><a href="docs/images/102.png"><img src="docs/images/thumbs/102.webp" alt="Interactive kiosk" width="160"></a><br>Kiosk</td>
</tr>
</table>

## Features

- Native templates (100+): charts, tables, code, checklists and more
- Fast: the agent sends data, not markup, so a view appears almost instantly
- Custom HTML for anything the templates do not cover
- Multi-screen sessions: phone, laptop and room display
- Accounts and access: sign-in, device approval, sharing
- Four MCP tools: `kanvas_discover` for documentation, `kanvas_operate` for reads and everyday work, `kanvas_delete` for removal, and `kanvas_share` for access and sharing, exposing 200+ operations

## Getting started

### Hosted

1. Add the connector `https://kanvas.host/mcp` to your agent.
2. Open [https://kanvas.host](https://kanvas.host) in a browser on any screen.
3. Ask your agent to show you something.

Connecting your AI app to the hosted service? The [connector guide](https://open-kanvas.ai/connector-guide) covers setup, sign-in help, examples and troubleshooting.

Developers and integrators can use the [tools and permissions reference](docs/integration/connector-setup.md) for the four tools, discovery flow and access rules.

The hosted version is free to try. Setup guides for each agent are at [https://open-kanvas.ai](https://open-kanvas.ai).

### Self-hosted

To link your own terms and privacy notice during sign-in, [configure optional policy links and acceptance recording](docs/legal-review.md). Leave all three unset to omit policy acceptance.

Follow the [self-hosting guide](docs/operations/self-hosting.md), or hand this repository to your agent and ask it to install and verify it.

## Questions and feedback

- Bugs and ideas: open an [issue](https://github.com/open-kanvas/kanvas/issues).
- Questions: use the message board built into Kanvas. On the hosted version, ask your agent to show the Kanvas message board.
- Anything else: email [kanvas@open-kanvas.ai](mailto:kanvas@open-kanvas.ai).

## License

Kanvas is open source, licensed under the Apache License 2.0. See [LICENSE](LICENSE).
