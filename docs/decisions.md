# Decisions

One entry per decision, newest last. Format: decision, why, consequence.

## D-001 (2026-11-23): The website is its own project

Decision: MicroBridge's website lives in its own public repo, micro-bridge-site: a static Astro 7 site with one page, a pad drawing that plays an example, a social card, a sitemap and a 404 page. No analytics and no third-party scripts.
Why: The owner wanted a real site for the launch posts, in the family of their portfolio and Astrion but plainer. Keeping it apart from the app repo keeps the app's history and CI about the app.
Consequence: Every claim on the page comes from the MicroBridge README, so the README changes first. The site/ folder and Site workflow in the micro-bridge repo are now redundant; whether to remove them is a decision for that repo.
Rejected: Turning on GitHub Pages for the micro-bridge repo's site/ folder: it would tie the site to the app repo and its pushes.
By: claude

## D-002 (2026-11-23): Host on Cloudflare as static files at microbridge.philopateer.dev

Decision: The site deploys with `bun run deploy` (astro build, then wrangler deploy) as a Cloudflare Worker that has static assets only and no code. wrangler.jsonc attaches microbridge.philopateer.dev as a custom domain, turns off the workers.dev and preview addresses, and serves dist/404.html for unknown paths.
Why: philopateer.dev's DNS is already on Cloudflare, and a custom domain on a Worker makes Cloudflare create the DNS record and certificate itself. Cloudflare has folded Pages into Workers: Wrangler 4.166 hands every pages command to its Workers flow.
Consequence: Deploys run from this Mac with the owner's Wrangler sign-in, which only has account and zone read plus Workers scripts and routes (no DNS, KV or D1). There is no deploy on push yet. Wrangler's auto-setup must not run: it adds the @astrojs/cloudflare server adapter and rewrites astro.config.mjs, tsconfig.json and package.json. A wrangler.jsonc in the repo stops it.
Rejected: Cloudflare Pages direct upload (now routed to Workers by Wrangler); the @astrojs/cloudflare adapter (a server the site does not need); Vercel (a second host when DNS is on Cloudflare); GitHub Pages from the app repo.
By: claude

## D-003 (2026-11-23): Draw the pad after the real one, in our own drawing

Decision: The hero drawing follows the Codex Micro as OpenAI's Supply Co. product page shows it: a frosted case, a plate with four screws, clear Agent Keys lit from below, white command keys with line icons, a dial with a slanted top, the stick in a dashed square and a flat touch sensor. It is our own CSS and SVG. Clicks say what a key does, the example carries on 8 s after the last click, and it never turns every key off.
Why: The owner disliked the first drawing: a grey box that went dark after a click and told the reader they had done it wrong. They asked for it to match the pad's look on the Supply Co. site.
Consequence: The social card shows the same drawing, so `bun run images` re-renders public/og.png after a change. The Codex key gets a send arrow, not the Codex logo. Keys size from the space the pad gets (a container query), so it fits any column.
Rejected: Using the Supply Co. product images (not ours to publish); a still picture with no clicks; no drawing at all.
By: claude

## D-004 (2026-12-23): The install part is six steps, with the restart inside step 5

Decision: The page says six steps instead of six commands. A line above step 1 lists what you need (macOS 14, Swift 6, the pad on USB and on its first layer, xcode-select --install). Step 3 warns that the first build takes about 2 minutes and prints nothing. Step 5 names both switches and gives the restart command, with its own Copy button, for a pad that is still dark. Step 6 ends on a key turning blue.
Why: A review on 2026-12-23 found that a new user could do all six commands and still have a dark pad: the prerequisites, the quiet build, the switches and the restart were missing or in small print. The owner said to fix it and put it live.
Consequence: The restart is worded as a remedy, not a step everyone needs: the README says to do it if the pad stays dark, and nobody has shown it is always needed. If the README changes that, change step 5 too.
Rejected: A seventh step for the restart: it would tell everyone to run something only some may need.
By: claude

## D-005 (2026-12-23): Say the limits where the promise is made

Decision: The first screen says Codex Micro keypad, that you need your own, and that a tap on a terminal session brings the terminal forward but not the exact tab. The Agent Keys card says it too. Passing the pad to ChatGPT with two taps is described as something you turn on in the window (Behavior), in the ChatGPT part and in the questions.
Why: The terminal limit was only in the last question, and two taps were called out of the box although the setting is off by default (layers is empty in the default config).
Consequence: The opening text is two to three lines longer. Any new promise near the top carries its limit with it.
Rejected: Leaving the limits in the questions, where people find them after installing.
By: claude

## D-006 (2026-12-23): Phone and top bar fixes inside the same look

Decision: The top bar is solid. Install and FAQ stay in it on phones, and under 390 px the GitHub button shows only its icon. Long commands and the config example wrap instead of being cut off. The caption under the pad has room for its longest line, so nothing below it moves. The faint grey is #827f77, about 4.9 to 1.
Why: The build drops the plain backdrop-filter line and keeps only the -webkit- one, so headings showed through the bar in Chrome. Phones had no section links, two code boxes were cut off, the page moved up to 25 px during the demo, and the grey was 4.1 to 1 against a minimum of 4.5.
Consequence: A new caption for the pad must fit the room set by --lines in site.css: two lines wide, three on phones, four on the smallest. Two click captions were shortened to fit.
Rejected: Keeping a see-through bar with a fixed blur; a menu button for two links.
By: claude

## D-007 (2026-12-23): Show the pad as a picture of our own 3D model, with one light layer per key

Decision: The hero pad is no longer drawn in CSS. tools/pad holds our own 3D model of the Codex Micro and a small renderer for it. It makes the pictures the page uses: the pad unlit, everything pressed, 36 turns of the dial, and one see-through light mask per Agent Key. CSS gives each mask its session's colour. The keys are still real buttons over the picture, and the icons are still vector. The case ring stays dark, because MicroBridge lights only the six Agent Keys.
Why: The owner found the CSS drawing not clean or realistic enough. Beside the product photos it had the wrong basics: one gradient on every key, a blurry dot for a light, no thickness and no shadows that touch. A model gets the light, the shadows and the glow inside the caps right together, and flat pictures of it cost a visitor 66 KB on a sharp screen, with no 3D code.
Consequence: Changing the pad's shape means editing tools/pad/pad.metal and running tools/pad/render.sh (about 10 minutes, a Mac with Swift and uv), then bun run images for the social card. Colours, captions and the example stay in the page. The pressed keys and the dial's turns load after the page. The printed words and the Codex logo of the real pad are left out on purpose. D-003's rules for clicks still hold.
Rejected: More CSS gradients (the same flat look); a live 3D scene in the browser (hundreds of KB and a warm phone for one picture); using or tracing product photos (not ours).
By: claude

## D-008 (2026-12-23): Light the pad as a white, frosted thing in a white studio

Decision: The model's case is thinner frosted plastic that light passes through, standing on a white table that only bounced light sees (the page still sees a dark desk). The camera leans 10.5 degrees and the caps are lower, so there is a gap between the rows. Each Agent Key's light is two masks: its colour, and white for the hot middle and the shine on the cap. The lamp sits at the back of the key and fades towards the front, and a neighbour's spill steps back inside a key with its own lamp. Renders are made as two halves so the grain can be measured and taken out, and AVIF files hold 10 bits a colour. The dial's pictures are cut to the dial's outline.
Why: The first version was realistic but not clean: a gray case like concrete, fine lines in the shadows, a step where the dial's picture met the pad's, flat coloured tiles for lights, and rows that touched. The real case is white and lets light through.
Consequence: A sharp screen loads 83 KB of pad pictures first (D-007 said 66) and 114 KB after the page. tools/pad/render.sh now also needs ffmpeg and avifenc. How light turns into colour lives in tools/pad/look.py, and changing it does not need a new render.
Rejected: Brightening the old render (it turns flat white and keeps the lines); lighting the case ring in the page (MicroBridge does not light it on the real pad); 8-bit pictures with more grain (still visible at 3x).
By: claude

## D-009 (2026-12-23): Show each part with a small piece of the same pad

Decision: The light samples, the control cards, the 404 page and the how-it-works boxes use small pieces of the pad: one to six cells in a small frosted case of their own, from the same model, camera and light as the pad on top. tools/pad/parts.py lists them and renders them. The lights are baked into these pictures with the page's own colours; the icons on the keys stay vector (src/components/Part.astro). In the how-it-works drawing every link has one arrow each way. On the 404 page the key stands in a dark room.
Why: The samples still had the look of the old drawn pad, the cards were eight blocks of text, and the drawing did not show that it goes both ways.
Consequence: These pictures load as the reader gets near them: 136 KB in all, none of it needed for the top of the page. Changing a light's colour in site.css means running tools/pad/render.sh with parts too. Every picture has its size before it loads, so the page does not move.
Rejected: Square cuts out of the big picture (neighbouring keys show at the edges); the light masks of the top pad with CSS colours (a second set of masks for one small key each); a key without its case (a clear key on a dark card is hard to see).
By: claude

## D-010 (2026-12-23): Deploy in two steps, files first and page second

Decision: bun run deploy builds the site and runs scripts/deploy.mjs. It first puts the new files live beside the pages that are live now, waits until every new file has answered 15 times in a row, and then puts the new pages live with the old pages' files still there.
Why: When the new pad went live on 2026-12-23, my own check showed a broken picture. For up to 13 seconds after a deploy some of Cloudflare's servers still had the old version, so a new page could ask for a picture or a stylesheet that was not there yet: 17 of 495 requests failed. With the files sent first, 0 of 252 failed.
Consequence: A deploy takes about half a minute longer and makes two versions in Cloudflare. To go back, roll back to the version before both.
Rejected: One upload and a retry in the page (the reader still sees it break, and it needs a script on every page).
By: claude

## D-011 (2026-12-23): A small lit key is one deep colour with a small soft spot

Decision: The small key pictures (light samples, control cards, how it works) get their own light step in tools/pad/parts.py: the colour fills the cap, the white spot is small and blurred, and a cap shows only its own lamp. Slow pulse is a full blue key with two rings around it.
Why: The big pad's light, seen at 60 to 80 pixels, turned into a white blot over the round stem and washed the colour out. These samples exist to teach the colours. A pale blue key for Slow pulse looked like a faint Blue.
Consequence: The big pad keeps its own light in look.py. A new small scene gets the small look without extra work. The rings show in a still picture and with reduced motion.
Rejected: Shrinking the big pad's pictures: the stem and the wide white spot stay. A half-bright key for Slow pulse: pale, and close to Blue.
By: claude

## D-012 (2026-12-23): Window pictures at double size, with a closer crop for phones

Decision: The app window's pictures are 2160 by 1600 AVIF files with a PNG behind them. A screen up to 700 pixels wide gets its own crop: the pad with its sessions, four columns of keycaps, one command's steps. The share card uses the small-key light of D-011.
Why: At single size the pictures were soft on every modern screen, and on a phone the whole window shrank until its words could not be read. The share card is always seen small, where the big pad's light looks washed out.
Consequence: The three pictures weigh 138 KB on a desktop (404 KB before) and 58 KB on a phone. The PNG names stay, so the page that is live during a deploy keeps its pictures. A change in the app's window means taking six pictures again.
Rejected: One picture for all screens. Cropping with CSS: a phone would load the whole picture. Dropping the PNG files: the README and the old page use them.
By: claude

## D-013 (2026-12-23): The tab icon and the share icon are the app's icon: six lit keys in a white case

Decision: public/favicon.svg is the app icon's small drawing: six large keys in the lights' colours on a light case, with every edge on an even number. public/apple-touch-icon.png is the app icon's big picture, square, 180 by 180. bun run images no longer writes the touch icon. The window pictures were taken again and show the same mark beside the app's name.
Why: The owner chose the white icon for the app on 2026-12-23. The site's old icon was six small squares on black, which looked like another product, and its edges blurred at 16 pixels.
Consequence: A new app icon means new files here too: tools/pad/icon.py and tools/pad/site_icon.py make them. The renders icon.py reads (icon.raw and icon-six.raw) are not kept, so a new look starts with rendering them. The logo in the top bar and on the social card stays. A browser that has seen the site may show the old tab icon for a while.
Rejected: A dark case, and a white case on a dark tile, both shown to the owner. Making the touch icon from the tab icon, as before: the flat squares look poor at 180 pixels. A new name for the file, so browsers fetch it at once: the old name works for every page that is already live.
By: claude
