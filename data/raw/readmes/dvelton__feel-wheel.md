# Feel Wheel

**A vocabulary for steering AI by feel.**

[Try the interactive demo](https://dvelton.github.io/feel-wheel/) · [View the taxonomy](src/data.js) · [Contribute a term](CONTRIBUTING.md)

![Feel Wheel interactive demo](assets/feel-wheel.png)

More creative work is being directed through vibes: vibe coding, vibe writing, vibe design. We often know when an agent's work feels wrong before we know how to explain why or say what we want instead.

Feel Wheel helps turn that instinct into direction. Start with a broad family, refine it into a precise term, compare the ways it can miss, and export practical instructions an AI agent can follow.

## Use it

1. Open the [Pages demo](https://dvelton.github.io/feel-wheel/).
2. Explore the wheel or search for a word such as `premium`, `human`, `smug`, or `sparse`.
3. Blend up to three terms and adjust their weight.
4. Add qualities the result should avoid.
5. Choose Writing, Interface, Code, or Image.
6. Copy or download the generated `FEEL.md`.

Nothing needs to be installed. The demo has no account, analytics, backend, package download, external font, or runtime dependency. Selections are stored in the browser's local storage unless you reset them.

## What makes the vocabulary useful

Each of the 48 precise terms includes:

- A plain-English definition
- Concrete direction for writing, interfaces, code, and images
- A named overshoot and undershoot
- Search terms for vague requests and common failure modes
- Five calibration values: warmth, energy, density, formality, and novelty

The failure language is deliberate. `Assured` can overshoot into `Smug`. `Minimal` can become `Sterile`. `Cheeky` can become `Try-hard`. Naming the miss gives an agent something more useful than "make it better."

## How it works

The inner ring contains eight broad families: Clear, Warm, Bold, Calm, Playful, Serious, Lush, and Strange. The middle ring narrows each family into three directions. The outer ring contains the precise terms you can select.

Feel Wheel combines the selected terms and translates their shared characteristics into domain-specific instructions. The result remains readable and editable. It is a starting point for judgment, not a claim that taste can be reduced to a score.

## Run it locally

The simplest option is the hosted Pages demo. To run the same files locally, use the web server included with Python:

```bash
python3 -m http.server 8000
```

Then visit `http://localhost:8000`.

The repository also includes dependency-free checks for contributors:

```bash
make test
```

That command uses built-in Node.js modules and an installed Chrome or Chromium browser. It validates the taxonomy, exercises the compiler, drives the main browser flow, and builds the exact static artifact published to GitHub Pages.

## The original spark

This project began with a feelings-wheel image and a question: if a wheel can help someone move from a broad emotion to a more precise word, could a similar tool help people express the nuances of the vibe they want from an AI agent?

<p align="center">
  <img src="assets/original-feelings-wheel.jpg" width="360" alt="The feelings wheel image that inspired Feel Wheel">
</p>

The project gives a direct nod to the feelings-wheel tradition, especially Gloria Willcox's 1982 article, ["The Feeling Wheel"](https://doi.org/10.1177/036215378201200411), which described a tool for moving from broad feeling categories to more specific emotional vocabulary.

## Project principles

- Human judgment stays in charge. The wheel helps articulate taste; it does not determine it.
- Examples and exclusions matter as much as adjectives.
- Directions should produce observable choices, not decorative prompt language.
- The core project remains readable, forkable, and usable without a package manager.
- Accessibility and keyboard use are part of the main interface.

## Repository structure

| Path | Purpose |
| --- | --- |
| `index.html` and `styles.css` | The complete static interface |
| `src/data.js` | Original taxonomy and domain-specific direction |
| `src/model.js` | Search, blending, URL state, preview, and `FEEL.md` compilation |
| `src/app.js` | Browser interaction and accessible SVG wheel |
| `tests/` | Unit and direct-browser user-flow tests |
| `scripts/` | Static server, validation, and Pages artifact builder |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). New terms need a distinct meaning, identifiable failure modes, and useful direction across all four domains.

## License

Feel Wheel is available under the [MIT License](LICENSE).

