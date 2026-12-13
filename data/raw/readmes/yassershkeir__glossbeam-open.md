# Glossbeam

A Mac app that explains whatever you are reading. Select text in any app and the explanation opens right beside it. No copying, no pasting, no second tab.

<p align="center"><img src="images/demo.gif" width="720" alt="A document called Field notes. A sentence about compound interest is selected, and the answer opens beside it with a worked example. A follow-up typed into the answer, What about after 10 years?, gets its own answer underneath."></p>

This is the open edition: the whole Mac app, with nothing locked. You bring your own model.

**Don't want to build it?** The official app downloads ready to open, with the answers included: [glossbeam.com/download](https://www.glossbeam.com/download).

[Website](https://www.glossbeam.com) · [X](https://x.com/getglossbeam) · [Instagram](https://www.instagram.com/getglossbeam/) · [LinkedIn](https://www.linkedin.com/company/glossbeam/) · [Reddit](https://www.reddit.com/user/Glossbeam/)

## What it looks like

<p><img src="images/balloon-code.png" width="384" alt="The answer beside three lines of JavaScript: numbered steps, the code itself, and the result, The total value of in-stock items."></p>

Code explained step by step, with what it returns at the end.

<p><img src="images/balloon-translate.png" width="384" alt="A sentence of business French, selected, with its English translation underneath."></p>

Translate turns a selected sentence into your language.

<p><img src="images/settings-answers.png" width="500" alt="Glossbeam Settings, Answers tab: Answer with is set to My Anthropic API key, with the key saved in the Keychain, and the model (Sonnet 5.5), depth and answer style below."></p>

Settings, where you choose what answers: your Anthropic key, your OpenAI key or your ChatGPT plan.

<p><img src="images/history-map.png" width="700" alt="Glossbeam History, Map view: past answers listed on the left with their topics, and on the right a map joining answers that share a topic, such as Programming, Closures and Memory."></p>

History keeps every answer on your Mac, filed under topics; the map joins the ones that share a topic.

## What it answers with

| Choice | What you need |
|---|---|
| Your own Anthropic API key | A key from platform.claude.com |
| Your own OpenAI API key | A key from platform.openai.com |
| Your ChatGPT plan | A ChatGPT Go, Plus, Pro or Business plan ([OpenAI's list](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites)). Choose **Continue with ChatGPT**; answers count against your plan's usage |

Animated explanations are drawn by Claude only. With an OpenAI choice the animation controls step aside and say so.

Your text goes straight from your Mac to the provider you chose. There is no Glossbeam server in between, and no account to make.

## Build it

You need:

- a Mac on macOS 14 or later;
- Xcode. This release was built with Xcode 27.2 (27B52); an older Xcode may not have every API it uses;
- [XcodeGen](https://github.com/yonaskolb/XcodeGen), which makes the Xcode project from `project.yml`. This release was built with XcodeGen 2.46.0. Install it with `brew install xcodegen`, or download it from its releases page.

Then:

```sh
xcodegen generate
open Glossbeam.xcodeproj
```

Build and run the **Glossbeam** scheme. It appears in the menu bar.

Xcode's Run makes a **Debug** build. For a **Release** build, the kind you would keep in Applications:

```sh
xcodebuild -project Glossbeam.xcodeproj -scheme Glossbeam -configuration Release -derivedDataPath build
```

The app is then in `build/Build/Products/Release/Glossbeam.app`.

The first time, macOS asks for **Accessibility** permission: that is how Glossbeam reads the text you select. A build signed "to run locally" gets a new identity each time it is built, so macOS asks again after every build. To avoid that, sign with your own Apple Development identity: in `project.yml`, set `CODE_SIGN_STYLE: Automatic` and `DEVELOPMENT_TEAM` to your team, then run `xcodegen generate` again.

## Set it up

Open Settings from the menu bar icon and go to **Answers**. Under **Answer with**, choose one of the three. The menu offers the same three on a new Mac.

- **My Anthropic API key.** Create a key at platform.claude.com (Settings, then API keys), paste it into the box and press **Save**. Anthropic bills you for what you use.
- **My OpenAI API key.** Create a key at platform.openai.com (API keys), paste it and press **Save**. OpenAI bills you for what you use.
- **My ChatGPT plan.** Press **Continue with ChatGPT** and sign in in the browser. See below for what happens.

**Setup help**, under the choice, opens this README.

Glossbeam starts switched off. The first time a key is saved or the ChatGPT sign-in works, it switches itself on once and says so. After that the switch at the top of the menu is yours.

### Continue with ChatGPT

- Your browser opens OpenAI's sign-in page, at auth.openai.com.
- While you sign in, Glossbeam listens on this Mac only (127.0.0.1, one of ports 1455 to 1459) for the browser to come back, for at most five minutes. Cancel stops it.
- The first sign-in registers Glossbeam with OpenAI on that Mac, and the client ID it gets is kept in the Keychain.
- The sign-in tokens are kept in the Keychain and renewed by themselves. **Sign out** removes them from the Mac and asks OpenAI to revoke them.
- Answers count against your ChatGPT plan's usage. **Manage usage** opens ChatGPT's settings, where you can see that usage and set a limit for Glossbeam.
- This uses an OpenAI sign-in for other apps that is still in preview. OpenAI lets ChatGPT Go, Plus, Pro and Business plans share their usage with other apps (not Free, Enterprise or Edu), subject to the plan's own settings and, for a work account, its administrator's. [OpenAI's help page](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites) has the current list.

## Use it

1. Select text anywhere. The answer opens beside it.
2. Click elsewhere and the answer fades out of the way; rest the pointer on it, or press `⌃⌥B`, to bring it back.
3. Ask a follow-up in the box under the answer, or press **Simpler**, **Animate** or **Translate**.

`⌃⌥G` answers the current selection (or what you copied), even while Glossbeam is off. `⌃⌥⇧G` turns Glossbeam on and off. `⌃⌥M` moves to the next mode, and `⌃⌥T` opens a box for telling Glossbeam what you are working on.

## What is here, and what is not

Here: the Mac app, in Swift and SwiftUI, in five languages (English, Arabic, French, Spanish, German).

Not here: the hosted Glossbeam plan (answers with no key of your own) and the iPhone and iPad companion. Those are the official apps, at [glossbeam.com](https://www.glossbeam.com).

## Checks

```sh
Scripts/qa-openai-engine/run.sh
```

runs the checks for the OpenAI engine and the ChatGPT sign-in. They need no key, no network and no browser. The workflow in `.github/workflows/build.yml` runs them and builds both configurations on every push.

## Privacy

What leaves your Mac, and where it goes:

- **The text you select**, sent only when you select something (or press the send key, in the modes that wait for it). With it go the chat so far, your own instructions from Settings > Answers, and the notes you gave Glossbeam with `⌃⌥T`.
- **With Memory on** (Settings > Memory): excerpts from up to three earlier selections that relate to this one, the names of the apps they came from, short summaries of their answers, and the names of your topics. Turn Memory off and none of this is added.
- **File older answers** (Settings > Memory, or History) sends excerpts and answer summaries from up to 30 earlier answers per request, so they can be given topics.
- It all goes only to the provider you chose: `api.anthropic.com`, or `api.openai.com`. The ChatGPT sign-in also talks to `auth.openai.com`. `chatgpt.com` (Manage usage) and `github.com` (Setup help) open in your browser only when you press those links.

What stays on your Mac:

- Keys and sign-in tokens, in your Mac's Keychain.
- History, in `~/Library/Application Support/Glossbeam Open/cards.json`. It is not encrypted beyond what your Mac's own disk encryption does. Clear history in Settings > Memory deletes it.
- Password fields are never read, and the apps listed under Settings > Reading > Never read in are skipped.

## The name

"Glossbeam" and its icon belong to the Glossbeam project. If you publish a changed version, give it another name and icon, and change `PRODUCT_BUNDLE_IDENTIFIER` in `project.yml` so it doesn't collide with this one. Point `GlossbeamHelpURL` there at your own README, which is where **Setup help** in Settings leads.

## Follow Glossbeam

News, new versions and short films of it in use:

- Website: [glossbeam.com](https://www.glossbeam.com)
- X: [@getglossbeam](https://x.com/getglossbeam)
- Instagram: [@getglossbeam](https://www.instagram.com/getglossbeam/)
- LinkedIn: [Glossbeam](https://www.linkedin.com/company/glossbeam/)
- Reddit: [u/Glossbeam](https://www.reddit.com/user/Glossbeam/)

Questions: support@glossbeam.com

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) for how changes are taken, and [SECURITY.md](SECURITY.md) to report a problem privately.

## Licence

Copyright 2026 The Glossbeam Authors. Licensed under the Apache License, Version 2.0: see [LICENSE](LICENSE) and [NOTICE](NOTICE).
