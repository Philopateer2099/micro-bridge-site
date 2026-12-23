# Story

The decisions in decisions.md, retold for people as chapters, one problem each. Newest last. decisions.md is the record: agents read and cite it, not this file.

## 1. A real website for the launch

Decisions: D-001 to D-003

I wanted a real website to put in the launch posts, in the family of my portfolio and Astrion but plainer. It got a repo of its own, so the app's history stays about the app (D-001).

It lives on Cloudflare, where my DNS already is. Pages turned out to be part of Workers now, and Wrangler's auto-setup tried to turn the site into a server app. We undid that and kept plain files on a Worker that runs no code, at microbridge.philopateer.dev (D-002).

Turning point: the first drawing of the pad was a grey box that went dark after a click and told me I had clicked wrong. I hated it. We redrew it after the real pad on the product page, in our own drawing, and made every click explain its key instead (D-003).

Cost: deploys still run from my Mac, and the Download button waits on a signed release.

## 2. Six steps that end with a light

Decisions: D-004 to D-006

The site looked right, but a review found that someone new could follow every install step and still have a dark pad. What the pad needs, the quiet two-minute build, the two macOS switches and the restart were missing or in small print. Now they sit in the step where you need them, and the last step ends with a key turning blue (D-004).

Turning point: some of my own promises were too big. In a terminal, a tap brings the terminal forward, not the exact tab, and two taps for ChatGPT only work once you turn them on. The page now says so where it makes the promise (D-005).

The look stayed. On a phone, Install and FAQ are in the top bar, long commands wrap, and the page holds still while the pad plays (D-006).

Cost: the opening text is a little longer, and on the smallest phones the GitHub button is only an icon.
