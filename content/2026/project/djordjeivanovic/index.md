---
title: "Showtime: ask a question, get a minute-long animated explainer"
date: 2026-12-06
authors: ["Djordje Ivanovic"]
summary: "Showtime is a Claude Code plugin that turns a \"why\" question into a narrated, minute-long pixel-art film drawn entirely in code. I made 107 films with it, then compared it with Claude Code without the plugin and with three online video tools."
tags: ["agent-design", "agent-harness", "evaluation", "video-generation"]
cover: "fig03_covers.webp"
coverAlt: "Twelve film covers: owl, octopus, chameleon, zebra, giraffe, rubber ducks, Saturn, Neptune, move 37, Yugo, roller coaster, Pisa, each labelled with its length in seconds."
coverCaption: "Twelve of the 107 films Showtime made, each with its own world and hero (46.5 to 75.0 s)."
toc: true
draft: false
---

*CS2680 final project, product track. Code, data and every number's source:
[github.com/djordjeivanovic11/cs2680-showtime](https://github.com/djordjeivanovic11/cs2680-showtime).*

<img src="fig00_shrimp_frame.webp" alt="A finished frame from the pistol-shrimp film: a lit pixel-art shrimp beside a glowing bubble, with the live number 1,170 in the top corner and the label 'bubble'." width="300">

*One frame from the pistol-shrimp film ("why is this shrimp hotter than lava?"), 31 seconds in. The number in the
corner reads 1,170 °C, how hot lava is when it leaves Kilauea (USGS). Seconds later it climbs to the film's
answer: the collapsing bubble reaches at least 4,700 °C (Lohse, Schmitz and Versluis, Nature, 2001).*

Every pixel in that frame was made with JavaScript. Claude Code wrote the code, and my renderer drew the frame from
it. A video is a series of still pictures shown quickly: these films run at 60 frames a second, so a one-minute film is
3,600 frames. Claude Code doesn't write code for each frame. It writes one scene function for each part of the film,
and that function answers one question: "what does the picture look like at time t?" The renderer asks it for every
frame (t = 0, then 1/60 of a second, then 2/60, and so on) and saves each answer. The frame above is the answer for
t = 31.0 seconds. Add a narrator and music, and you have the film.

Because each frame depends only on its time, the renderer can also keep the frames it has already drawn. When I change
one scene, only that scene's frames are drawn again, and the rest come from this cache. A first render takes one to
three hours, but a render that reuses cached frames took a median of 24.5 minutes, so fixing a film is quick.

Showtime is a Claude Code plugin that does all of this, starting from a single question. You give it a "why" question, such as "why can owls turn their
heads 270 degrees?". It gives back a vertical film of about a minute with a narrator, music, and one exact number that
has a written source. In about four weeks I made 107 finished films with it for my channel, Why Arcade. All are
1080x1920 at 60 frames a second, from 46.5 to 75.0 seconds long (median 69.6). Four are on YouTube:
[cats landing on their feet](https://www.youtube.com/watch?v=Nrpfcp1nNeM),
[the shrimp](https://www.youtube.com/watch?v=BQVAE3Nx33A),
[America's cheapest car](https://www.youtube.com/watch?v=_9D2WFgEEjw) and
[GTA's cops](https://www.youtube.com/watch?v=jS1HIhGK70k). The rest are at [whyarcade.com](https://whyarcade.com).

To test whether the plugin helps, I gave Claude Code the same task, a one-minute film answering a "why" question, in
three setups. Only what Claude Code had to work with changed:

1. **Plugin:** Claude Code with the plugin installed.
2. **Long prompt:** no plugin, but a 691-word prompt that describes the plugin's method in writing.
3. **Short prompt:** no plugin and no extra instructions, only the task itself.

I also gave the same question to three online video tools: Fliki, Pictory and HeyGen. In short:

- **Only the plugin makes the whole film**: narration, music, the brand design and sourced numbers. None of the online
  tools made the film I asked for, and their pictures are far worse. Two only imitate the pixel look with flat 8-bit
  sprites (HeyGen, Pictory), the third drops it for a smooth cartoon (Fliki), and HeyGen's film changes style from
  shot to shot. The two films I could download were 36 and 40 seconds long, at 720x1280, with a watermark.
- **On the pictures, I think the plugin's films are the best by a distance**: brighter, more 3D, better looking and
  more engaging. Ten friends agreed when I showed them the films side by side at a birthday gathering on 6 December,
  the same evening I gave a poster made with the plugin as a birthday present. The long prompt comes closest, because it copies the plugin's method, and its frames
  are nearly as good. To me its films are still less entertaining: slower, less snappy, with less texture and colour
  in each frame. I think the gap comes from what a prompt can't carry: the plugin's skills for holding attention, for
  timing the picture against the words and sound, and for on-screen words that sound human. In a full film the plugin
  also writes the script and adds the narration and music, which no setup in this test had.
- **A model judging still frames saw a tie.** To test frame quality on its own, I also had a model grade stills from
  every film without telling it which setup made which. Scoring one film at a time, it gave the three setups about the
  same marks. Shown the films side by side, it ranked the plugin's last, and its reason was a dark band at the bottom
  of every frame. The plugin draws that band on purpose: on Instagram, TikTok and YouTube the bottom of a vertical
  video is covered by the account name, the follow button, the caption and the sound's title, and the band keeps that
  text readable. On a sheet of stills it looks like a broken frame. With the band cut off every film, the judge ranked
  the plugin's films best on average.

The sections follow the course's eight questions, from the gap to how I used AI.

The same kit draws more than films. For two friends' birthday on 6 December I asked Claude Code, with the plugin, for a
24 x 36 inch poster of them as roommates in the same lit pixel style: one dunking, one clearing a high-jump bar over a
track painted with statistics formulas, and friends cheering from the porch. It took about two hours of work over
two evenings, and it is the present the ten friends saw that evening (Figure 1).

![A tall poster in lit 3D pixel art: under the title 'Fiona & Clara, the best roommates, almost surely', one roommate
dunks a basketball and the other arches backwards over a high-jump bar above a running track covered in statistics
formulas, with friends cheering from a picnic table and a porch.](fig24_gift_poster.webp "Figure 1. A birthday present drawn by the same renderer, in about two hours of work over two evenings. The names and address on it are changed for this post.")

## 1. The problem and the gap

I wanted short explainers that people send to each other: one question, one surprising number with a real source,
and a minute of animation in a look that's recognisably mine. I also wanted to make them often enough to run a
channel. Hand animation can't do that on a student budget. By published price guides, a freelance minute costs
<span>$</span>1,000 to <span>$</span>8,000, and a studio's median quote is <span>$</span>9,680 and six to nine weeks. The tools that exist make other kinds
of video (Table 1).

| Tool | What it makes | How the picture is made | Fits this task? |
|---|---|---|---|
| **Showtime (this project)** | a narrated 60 s vertical film from a question, in lit 3D pixel art, with a sourced number | its own renderer: 3D shapes described by maths formulas (distance functions), lit and shaded as pixel art, every frame drawn by code | yes |
| [Fliki](https://fliki.ai/features/explainer-video-maker), [Pictory](https://pictory.ai/pictory-features/script-to-video), InVideo AI | a video from a script or topic | matches the script to stock footage, images or stock animation, adds an AI voice and captions | no: it can't draw how a thing works, and every channel using it shares the same stock |
| Veo 3.1, Kling, Runway | 8 to 10 s generated clips | an AI video model generates the pixels | no: the hero changes between clips, words come out misspelled, nothing is sourced, <span>$</span>7.20 to <span>$</span>24 a minute per attempt |
| [HyperFrames](https://www.heygen.com/docs/hyperframes-overview) (HeyGen), with a coding agent | motion graphics: titles, transitions, product intros | an agent writes HTML/CSS/JS, a headless browser records it | no: web-style graphics, not lit 3D worlds with creatures, and no research step |
| Remotion, Motion Canvas | anything you program | React or TypeScript frameworks; you write every scene | no: a framework, not a film maker |
| Code2Video, TheoremExplainAgent (research) | horizontal maths lectures | agents write Manim code for diagrams and equations | no: lectures about theorems, not short films |

*Table 1. What exists, from the vendors' own pages and the papers.*

No tool goes from a question to a finished, narrated, animated film in one consistent style, drawn by code, with a
source behind its number. To check that, I ran the three closest tools, Fliki, Pictory and HeyGen, on one of my
questions (Section 4). The other fair competitor is the agent itself: what Claude Code makes when you ask it for the
same film without my plugin. That comparison is the main experiment in this post.

## 2. The design: how code becomes a video

Claude Code writes three kinds of plain text file into the film's folder. From there on, only code runs (Figure 2).

1. **A ledger**, `research/ledger.md`: every number in the film with its source. The shrimp's number is row L1, "the
   bubble reaches at least 5,000 K at the point of collapse" (about 4,700 °C), from Lohse, Schmitz and Versluis,
   *Nature* 413 (2001). The 107 films have at least 1,041 ledger rows.
2. **A beat sheet**, `short.js`: the film split into moments, in order. I call each moment a beat. Each beat has a few
   words to show on screen and one line for the narrator to say. The median film has 12 beats.
3. **Scenes**: JavaScript functions that draw the picture for any time `t`.

![The Showtime pipeline in two bands: Claude Code writes the question, ledger, script and scene files; code then
plans the timing, draws 360x640 frames in worker threads, scales them up with vector text and encodes the
MP4.](fig01_pipeline.webp "Figure 2. The whole pipeline. The top band is what Claude Code writes. The bottom band is code only, and the same files always give the same frames.")

### Where the AI sits

The plugin is the setup Claude Code works inside while it writes those three files. Left alone, a model making film
after film drifts into habits; at one point eleven films ended on the same spoken line. So the plugin gives it:

- **Skills**: method files for each job (research, on-screen words, the narrator, building the world, sound). Claude
  Code loads one when a stage needs it. My private working copy, the studio, has 31; the public plugin ships 21.
- **Hooks**: commands Claude Code runs at set moments. For example, when Claude saves a beat sheet, a hook checks
  the on-screen words and the narrator's personality and shows Claude the warnings.
- **Checks**: free local scripts for the timing plan, the rule that a frame depends only on its time (below),
  machine-sounding words, platform rules and the narrator's personality.
- **A kit and example films**: the renderer, lighting, shapes, the brand layer and five finished films to copy from.
- **A reviewer and me**: a fresh Claude session looks at each render and lists fixes. I approve any spending, watch
  every film and approve every post.

The rest of this section is the renderer: the code that turns the three files into a video.

### Beats instead of seconds

This is the shrimp film's fifth beat:

```js
{ id: "b5", beats: 12, plate: ["bubble"],
  say: "The bubble swells, then the sea crushes it. That bang is the bubble, not the claw." }
```

`plate` is the words on screen and `say` is the narrator's line. `beats: 12` is the beat's length, counted in beats
of the music: this film's music has 98 beats a minute, so b5 lasts about 7.3 seconds, from 28.8 s to 36.1 s. Scenes
never name a second; they ask for "the start of b5".

A planner turns beats into seconds only after the narrator's lines are recorded. It measures each recording. If a
line would run into the next beat, it lengthens its beat by whole beats of music. b5's line is 6.44 s long and fits,
so b5 didn't grow. The result, `audio/timing.json`, is the one clock that the scenes, the words and the sound mixer
all read. 103 of the 107 finished films land within 0.1 s of their planned length.

### A frame is a function of its time

A scene is a function of a drawing surface `g` and a time `t`. This call draws beat b5:

```js
reefShot(g, t, { camera: swellCam(t), objects: [shrimp(slowPose(t)), ...fx.objects],
                 spheres: fx.spheres, rays: 0.2 });
```

Everything in it is computed from `t`. `swellCam(t)` puts the camera 9.8 units from the shrimp at the start of b5 and
eases it in to 9.0 over three seconds. `slowPose(t)` poses the body and claw, and `fx` holds the bubble. Figure 3
puts the three files next to the frame they make.

![Three code excerpts on the left, the ledger row, the b5 beat from short.js and the reefShot call from the scene
file, beside the finished frame at t = 31.0 s on the right.](fig15_code_to_frame.webp "Figure 3. The three text files behind one frame: the word “bubble”, the number 1,170 and the camera all come from these lines.")

The renderer draws frame f at t = f / 60, so frame 1,860 is t = 31.0 s. The rule I hold the code to is that the
picture depends on `t` and nothing else. Film code may not read the clock or call `Math.random`. Anything that should
look random comes from a seeded hash, which gives the same "random" value every time. A lint script flags any call
that breaks the rule.

Because of it, I can draw any frame alone and check it without rendering the film, and frames can be drawn in any
order, on any core. The rule is also what makes the cache from the opening safe: each run of frames from one scene is
stored under a fingerprint of the code it depends on, so a stored frame is reused only while none of that code has
changed. Motion comes free too: nothing says "move the camera a
little each frame"; each frame works out where things are at its own `t`.

### Drawing one frame

The picture is drawn on a 360x640 canvas, a plain array of colours in Node, with no browser or graphics card.

The 3D shapes are not made of triangles, the way most 3D graphics are. Each is a *signed distance function*: given a
point, it returns how far that point is from the shape's surface (positive outside, negative inside). A sphere is one
line:

```js
const sdSphere = (x, y, z, r) => sqrt(x*x + y*y + z*z) - r;
```

The shrimp is dozens of such pieces (capsules, cones, ellipsoids) blended into one body. To draw it, the renderer
sends a ray from the camera through each pixel. At each point on the ray it asks the function how far the nearest
surface is, and steps that far. Since nothing is closer than that distance in any direction, the step can never pass
through a surface. When the distance gets close to zero, the ray has hit the shrimp. Figure 4 shows the shrimp as one
of these functions. It also means a coding agent can build creatures: a body is a few dozen lines of maths it can
write and revise, with no modelling tool.

![Left: the shrimp's distance field drawn as teal contour bands around an orange silhouette. Right: the same shrimp
lit, side-on, on a dark background. Above both, the one-line sphere distance function.](fig16_distance_to_3d.webp "Figure 4. The shrimp as a distance function. Left: each band outside the body is 0.2 units further from its surface. Right: the same function lit.")

The frame is then built up in layers, the way a painter works, one pass at a time (Figure 5). Each pass adds one
thing the eye uses to read a 3D scene:

1. **Depth and surface direction.** The ray hits tell each pixel how far away its surface is and which way it faces.
   Nothing is visible yet, but every later pass needs these two numbers.
2. **Flat colour.** Each surface gets its base colour: the shrimp's shell, the water, the sea floor. On its own this looks
   like a sticker sheet, flat and without depth.
3. **Key light and sky light.** The key light is the main light, like the sun. Surfaces facing it are bright and
   surfaces turned away are dark, and that change across a shape is what makes it look round. The sky light is the
   soft light from the whole sky above and the ground below, so the dark side is never pitch black.
4. **Shadows.** From each point a second ray goes toward the light and checks whether anything blocks it, and the
   points in crevices get darker too. Shadows tie objects to the ground and to each other, so you can tell where
   things are.
5. **Three shades.** All of that light is rounded to three levels, light, middle and dark, the way a pixel artist
   shades by hand. This is the step that turns smooth 3D into pixel art.
6. **Shine, rim light and glow.** Shine is the small bright highlight that tells you a surface is wet or glossy. Rim
   light is a thin bright edge along a shape's outline, which lifts the hero off the background. Glow is for things
   that give off their own light, such as the bubble or a lit window.
7. **Fog and outline.** Fog fades distant things into a haze, which pushes them back and makes the scene feel deep.
   An outline one pixel wide, a darker tint of the surface, traces each shape's edges as in hand-drawn pixel art, so
   shapes stay readable on a small phone screen.
8. **Light rays, bloom and colour grade.** Light rays are visible beams through the water or air. Bloom lets the
   brightest spots bleed a soft glow into the pixels around them, the way a camera sees bright light. The colour grade
   pulls the whole frame toward one hue, so each film has its own mood and its colours belong together.

Throughout, a fixed 8x8 dither pattern, a checkerboard-like mix of two neighbouring shades, softens the seams
between shades without blurring the pixels.

Finally the canvas is scaled up exactly three times to 1080x1920, each pixel becoming a crisp 3x3 block. The words,
the live number and the brand mark (a question mark whose dot is a vermilion square) are drawn on top at full
resolution as vector type, so the word "bubble" on screen is sharp while the shrimp behind it is pixel art.

The brand layer also darkens the bottom of every frame. Instagram, TikTok and YouTube print the caption, account
name and sound title over the bottom of a vertical video. The plugin puts a dark band there so their white text stays
readable, and keeps the film's own words above it. This band matters in the results.

![How one frame is made, in seven stages: depth, surface normals, flat colour, light in three shades, shine fog
and outline, rays bloom and grade, then the 3x upscale with vector text.](fig02_one_frame.webp "Figure 5. The frame from the top of this post, pass by pass. Panels 1 to 6 are the 360x640 canvas; panel 7 is the 1080x1920 output.")

### From frames to a film

The renderer hands out chunks of 150 frames to worker threads, one per core. Each worker draws its frames and pipes
them to its own ffmpeg process, and a last ffmpeg pass joins the chunks and adds the sound. The sound comes from
ElevenLabs, a service that generates voices and music from text. The narrator is the same ElevenLabs voice, Annika,
in every film. The music was generated by ElevenLabs in 45 films and composed in code or taken from a library in the
rest. A mixer lays voice, music and effects on the beat clock and lowers the music under the voice. The renderer
refuses to encode without the mix, so no film comes out without sound. Figure 6 shows the shrimp film over a minute.

![Eight finished frames of the pistol-shrimp film in two rows, each labelled with its time, frame number and beat,
from t = 0.3 s to t = 62.0 s; the frame at t = 31.0 s is outlined.](fig18_frames_over_time.webp "Figure 6. One film over time. The number in the corner climbs from 1,170 to 4,700 and its label changes from “lava” to “inside the bubble”; the outlined frame is the one taken apart above.")

## 3. How I evaluated it

I ran three evaluations, each for a different question (Table 2). The picture test is the main one, because it
checks what a film plugin is for: does Claude Code make a better film with it than without it?

Some costs below are given "at API prices". Claude Code ran on my flat monthly plan, so those figures are what the
same usage would cost at Anthropic's list prices for the API, not what I paid.

| | Picture test | Script test | The 107 films |
|---|---|---|---|
| **Question** | Does the plugin make better films? | Does it make the facts more accurate? | What does it cost, how long does it take, does it work at volume? |
| **Baselines** | Claude Code with a long prompt; Claude Code with the task alone; Fliki, Pictory and HeyGen on the boomerang question | the plugin with layers removed; Claude Code alone | AI video and hand animation, by published price |
| **Workload** | 3 new questions x 3 setups x 2 runs = 18 films, plus 3 tool films | 6 new questions x 5 setups x 3 runs = 90 scripts | every film I made, 12 to 30 November |
| **Metrics** | film made at spec; cost and time; 1-5 scores and side-by-side ranks from a model judge; my own viewing | numbers wrong or unsupported per script, judged against an answer key | paid cost per film, render time, same frame twice (determinism), numbers in the ledger, views |
| **Protocol** | plan and predictions written before the first run; judge sees random ids, never the setup | plan written before the first run; grader sees sheets without the setup | records left by the renderer, ElevenLabs and Claude Code logs; Instagram's API |

*Table 2. The three evaluations. Each one's plan, prompts, logs and data are in the repository.*

### The picture test

I gave the same model (Claude Opus 5.5, on its high reasoning setting) the same task in three setups. The task: a
vertical film of about 60 seconds, 1080x1920 at 60 fps, "pixel art that feels 3D", drawn entirely in code, with one
sourced number on screen. I asked for the picture only, with no voice or music, so the setups compete on the picture.
Every session had the same tools, a <span>$</span>30 cap and 150 minutes. None had API keys, so no session could generate voice
or music.

- **Plugin**: a project made by the plugin's setup command, with the plugin loaded.
- **Long prompt**: an empty folder, and the task plus a 691-word prompt that writes out the plugin's method (the
  renderer, distance-function 3D, the light passes, dither, the upscale, the beat sheet, the quality rules). It's the
  strongest baseline I could write without the plugin.
- **Short prompt**: an empty folder and the task alone, which is what most people would type.

The questions were ones none of my films had covered: why a boomerang comes back, why spiders don't stick to their
own webs, and why traffic jams appear from nowhere. The 18 runs went overnight, 5 December 22:32 to 6 December 02:42,
in a shuffled order. Each film then got a random id and a contact sheet: a grid of eight stills taken from 5% to 93%
of the film. The films were judged three ways:

1. **Scores.** A fresh Claude session, shown one film's contact sheet and never the setup, scored it 1-5 on four
   items: looks like lit 3D pixel art, shapes read correctly, explains the question, would post it.
2. **Ranks.** Those scores came back bunched, so I added a side-by-side judgement. The three films for one question
   were shown together in a shuffled order and ranked best to worst. Each group was judged twice, with the order
   rotated. That is 12 judgements per setup (3 questions x 2 runs x 2 orders).
3. **My viewing.** I watched all 18 side by side, knowing the setups.

### The online tools

The three closest tools generate a video from a prompt, so I gave each the boomerang question as a prompt: Fliki,
Pictory and HeyGen's Video Agent. I ran them in a browser on their free plans. The prompt was detailed: it spelled out
the look and the six story moments, the closest these tools have to the long prompt. I accepted every default and
edited nothing. The same model judge then scored their stills and ranked them side by side with the three Claude Code
boomerang films.

### The script test

This was my first evaluation, written before the picture test. It asks whether the plugin's rules make the numbers
more accurate. Five setups each wrote the ledger and beat sheet for six new questions, three times each:

- **Full**: the plugin as built.
- **No hooks** and **No checks**: the plugin with one layer removed.
- **Bare**: the drawing kit and one example film, without the skills, hooks or checks.
- **Alone**: plain Claude Code in an empty folder, with a prompt that states the rules.

A fresh Claude session then fact-checked every claim against an answer key: the correct figures and their sources
for each question. It saw the sheets without the setup.

### The by-hand baseline

The course's second product baseline is the task done by hand, timed. Here that means a person drawing and animating
a lit 3D pixel-art film frame by frame. That takes a trained animator, and I can't draw: timing my own attempt would
measure my drawing, not the workflow. So the by-hand baseline is what professionals charge, from the published prices
in Section 1.

## 4. Results

**At a glance.** The picture test compares pictures only, since only the plugin was able to add voice and music. The
whole film, with narration, music and sources, is shown by the 107 films and by the comparison with the online tools
(Table 4).

### Which setup made the best films?

All 18 runs made a playable film at the right size, frame rate and length. Figures 7 to 9 show the first run for each
question. Each row is one film, shown by four of the eight stills on its contact sheet (5%, 30%, 55% and 80% of the
way through). Read across a row to follow one film, and down a column to compare the setups at the same moment.

![The boomerang question: three rows (plugin, long prompt, short prompt), four stills each at 5, 30, 55 and 80% of
the film.](fig21_compare_boomerang.webp "Figure 7. Why does a boomerang come back? Rows: plugin, long prompt, short prompt. Look at the light and depth on the boomerang, and at the plugin's dark band at the bottom, which the platforms' captions cover.")

![The spider question: three rows (plugin, long prompt, short prompt), four stills each.](fig21_compare_spider.webp "Figure 8. Why don't spiders stick to their own webs? Same rows.")

![The traffic question: three rows (plugin, long prompt, short prompt), four stills each.](fig21_compare_traffic.webp "Figure 9. Why do traffic jams appear from nowhere? Same rows. All 18 contact sheets: eval/video/ratings/sheets/.")

The same films in motion, side by side (left to right: plugin, long prompt, short prompt), as small silent copies. Click a picture to play it:

[![The boomerang films side by side, left to right plugin, long prompt, short prompt; click to play](picture_test_boomerang.webp "Why does a boomerang come back? Left to right: plugin, long prompt, short prompt. Click to play the video.")](https://github.com/djordjeivanovic11/cs2680-showtime/blob/main/blog/media/picture_test_boomerang.mp4)

[![The spider films side by side, left to right plugin, long prompt, short prompt; click to play](picture_test_spider.webp "Why don't spiders stick to their own webs? Left to right: plugin, long prompt, short prompt. Click to play the video.")](https://github.com/djordjeivanovic11/cs2680-showtime/blob/main/blog/media/picture_test_spider.mp4)

[![The traffic films side by side, left to right plugin, long prompt, short prompt; click to play](picture_test_traffic.webp "Why do traffic jams appear from nowhere? Left to right: plugin, long prompt, short prompt. Click to play the video.")](https://github.com/djordjeivanovic11/cs2680-showtime/blob/main/blog/media/picture_test_traffic.mp4)

The second run of each question is in [the second runs](https://github.com/djordjeivanovic11/cs2680-showtime/tree/main/blog/media), and [`eval/video/compare.html`](https://github.com/djordjeivanovic11/cs2680-showtime/blob/main/eval/video/compare.html) shows all six groups with
every film's scores, ranks and the judge's notes.

Table 3 has every number. Read it in three blocks: what each run made and cost, what the model judge said, and what
people said.

| Per setup | Plugin | Long prompt | Short prompt |
|---|---|---|---|
| Films at spec (1080x1920, 60 fps, 45-75 s) | 6 of 6 | 6 of 6 | 6 of 6 |
| Cost per run (at API prices, mean, range) | <span>$</span>8.41 (<span>$</span>6.49-12.46) | <span>$</span>7.77 (<span>$</span>4.28-11.88; 5 logged) | <span>$</span>3.70 (<span>$</span>2.75-4.49) |
| Minutes per run (median, range) | 55.0 (41-66) | 61.4 (42-150) | 22.6 (19-28) |
| Model, 1-5: looks like lit 3D pixel art | 3.50 ± 0.55 | 3.83 ± 0.41 | 3.83 ± 0.41 |
| Model, 1-5: shapes and anatomy read correctly | 3.17 ± 0.41 | 3.17 ± 0.75 | 3.17 ± 0.41 |
| Model, 1-5: explains the question | 3.50 ± 0.55 | 3.33 ± 0.52 | 3.67 ± 0.52 |
| Model, 1-5: would post as it is | 2.67 ± 0.52 | 2.83 ± 0.41 | 2.67 ± 0.52 |
| Model, side by side as rendered: mean rank (1 = best) | 2.83 ± 0.39 | 1.42 ± 0.51 | 1.75 ± 0.75 |
| Model, side by side, bottom band cut: mean rank | 1.58 ± 0.67 | 2.17 ± 0.94 | 2.25 ± 0.75 |
| My view, watching all 18 (setups known) | best light and colour | close behind | weakest by a wide margin |
| Ten friends, watching side by side: picked as best | 10 of 10 | 0 of 10 | 0 of 10 |

*Table 3. The picture test, 18 runs. ± is one standard deviation, over six films for scores and twelve judgements
for ranks. The plugin and long-prompt runs each took about an hour and <span>$</span>8, about twice the short prompt. One
long-prompt run hit the 150-minute cap after saving its film, so its cost wasn't logged. Model rows: a fresh Claude
session shown stills only, never the setup.*

**One film at a time, the model judge saw a tie.** It gave nearly every film a 3 or a 4 on every item. On "would
post" the setups are within 0.2 of each other. It rated the short prompt's look as high as the long prompt's (3.83),
which I don't see in motion. Scores on a 1-5 scale tend to bunch in the middle, which is why I added the side-by-side
judgement.

**Side by side, one design choice decided it.** As rendered, the judge ranked the plugin's films last in 10 of 12
judgements and first in none. Its reason every time was the dark band at the bottom of the frame (Figure 10, third
panel). On a phone that band sits under the platform's text; on a contact sheet it looks like a broken frame. So I
cut the bottom 360 pixels from every film in all three setups, roughly what a viewer sees once the platform's text
covers it, and asked again. Now the plugin's films came first in 6 of 12 judgements, with the best mean rank (1.58,
against 2.17 and 2.25). Both rankings were added after the main measures and rest on 12 judgements per setup, so I
treat them as exploratory.

![Four stills: a short-prompt caption cut off mid-word, boxed in red; a long-prompt boomerang passing through a
rabbit's head, boxed; a plugin still with the dark band at the bottom boxed; the same plugin still with the band
cut off.](fig22_defects.webp "Figure 10. The faults the side-by-side judge named most, one example each (boxed in red), and the crop check: the same plugin still with its bottom band removed.")

**What I and ten friends see.** The plugin's films have the best light and colour. They have lit, shaded shapes with
rim light and glow, one main hue per film, crisp type set apart from the picture, and the same brand design in every
film (the question mark with its square, and a live counter in the corner). The long-prompt films come close, and
that's expected. The long prompt is the plugin's method written out, 691 words I could only write because I had built
the plugin. Someone without it would have to work out how to describe that look themselves, so the long prompt is the
best case for going without the plugin, not the usual one. The short-prompt films, from the task alone, look much
worse to me: flatter light, blockier shapes and captions that break. Ten friends agreed. At a birthday gathering on
6 December they watched the three setups' films side by side, on a page that named each setup and played the plugin's film first,
and all ten picked the plugin's.

The judge's notes, read across all 18 films, show what each setup gets wrong (Figure 10):

- **Short prompt**: captions in boxes that cut words off mid-word ("comes back t", "into a circ") or stay empty, and
  long captions where the task asked for a few words. Every short-prompt session wrote one Python program and rendered
  it, with no source file or plan.
- **Long prompt**: parts passing through each other (a boomerang through a creature's head, cars merging in a queue)
  and captions over busy backgrounds. These sessions wrote a ledger and a beat sheet first, as the prompt told them to.
- **Plugin**: the bottom band, and small labels that the picture runs through.

Against the predictions I wrote before the runs:

- I predicted the no-plugin setups would miss the spec in some runs. All 18 runs met it.
- I predicted the plugin would score highest on the 3D look and on "would post". I see that; the model judge didn't.
- I predicted the plugin would rank first for most questions. As rendered it was first in none; with the band cut,
  in half.
- I predicted the long prompt would beat the short one. Side by side as rendered it did (mean rank 1.42 against
  1.75), and I agree; the one-at-a-time scores tied them.

### Against the online tools

The plugin made the film the prompt asked for; none of the three online tools did. The prompt listed concrete
requirements, so Table 4 checks each one and Figure 11 lets you compare by eye.

![Four rows of four stills at 5, 30, 55 and 80% of each film: the plugin's boomerang film, then HeyGen, Pictory and
Fliki on the same question.](fig23_tools_boomerang.webp "Figure 11. The boomerang question: the plugin's film (first run) above the three online tools' films, at the same four moments. Compare the plugin's lit 3D boomerang with the tools' flat sprites and smooth cartoon. At 80% the plugin's counter is still climbing toward the 238 m record. Pictory's stills are screenshots of its preview, since the free plan wouldn't export the video.")

| What the prompt asked for | Plugin | HeyGen | Pictory | Fliki |
|---|---|---|---|---|
| 55 to 65 seconds, vertical | yes: 59.5 s, 1080x1920, 60 fps | no: 36 s (a 60 s run hit the free limit), 720x1280, 25 fps | unknown: no download | no: 40 s, 720x1280, 30 fps |
| Lit, shaded 3D shapes shown as crisp pixels | yes | partly: flat 8-bit sprites, some voxel shots | no: flat 8-bit sprites | no: smooth cartoon 3D, no pixels |
| The same boomerang and thrower throughout | yes | no: the style changes from shot to shot | yes | no: a glider plane stands in for the wing |
| Short words, readable, never cut off | yes | yes | caught mid-reveal in the stills | no: "SPINN", "hits faster air than" |
| One exact number, with its source on screen | yes: the record throw, Manuel Schütz, 1999, and the physics source (Hunt, Cambridge, 2001) | number (238 m), no source in its stills | number (427.2 m), no source in its stills | no number |
| A clean film to post | yes | watermark | no download on the free plan | watermark |
| Model judge, 1-5: 3D pixel look / shapes / explains / would post | 3 / 3 / 4 / 2 | 3 / 2 / 3 / 2 | 3 / 3 / 2 / 2 | 1 / 2 / 2 / 1 |

*Table 4. The boomerang question, requirement by requirement, from the prompt and each film's stills. The plugin's
film is the picture test's first run, which was made without voice or music; Fliki and HeyGen added both. Details and
stills: [`eval/video/tools/`](https://github.com/djordjeivanovic11/cs2680-showtime/tree/main/eval/video/tools/).*

The gap is this wide because the plugin draws every shape in code, as distance functions lit by its own renderer
(Section 2). So the same lit boomerang can appear in every shot, from any angle and at full resolution, and the
number on screen has a ledger behind it. The tools' films show what they lack: the boomerang changes style between
shots or gives way to a plane, the 3D look is missing or flat, and none puts a source next to its number.

The model judge scored the plugin's film at or above every tool on every item. It also ranked all six boomerang films
side by side (the three tools and the three Claude Code films), in two orders, as rendered and with the bottom band
cut. That gives four judgements in which the plugin can beat each tool, 12 in all. The plugin came out ahead in 9 of
the 12: ahead of Fliki every time, which the judge put last in every judgement. It ranked the short-prompt Claude
Code film first. Across all three questions, though, the short prompt averaged a worse rank than the long prompt as
rendered, and than the plugin with the band cut (Table 3).

Watching all six in motion, I think the plugin's film is the best by a distance: brighter, more 3D, better looking and
more engaging, with the same designed type and live counter as every film on the channel. The model saw only stills.
It called the plugin's look "smooth 3D with light dithering", and it read one still, taken while the distance counter
was still climbing (237 m), as a mismatch with the 238 m record. I would post none of the three tools' films.

### The plugin doesn't change the facts

| Per script (mean over 18) | Full | No hooks | No checks | Bare | Alone |
|---|---|---|---|---|---|
| Cost (at API prices) | <span>$</span>2.20 | <span>$</span>2.38 | <span>$</span>2.15 | <span>$</span>1.87 | <span>$</span>0.19 |
| Beats | 17.3 | 16.6 | 17.2 | 12.7 | 9.6 |
| Numbers wrong in value, unit or thing counted | 0.11 | 0.11 | 0.22 | 0.11 | 0.11 |
| Numbers no source supports | 1.06 | 0.94 | 1.28 | 0.83 | 0.56 |

*Table 5. The script test: 90 runs, 18 per setup. Graded by Claude Opus 5.5, the same model that wrote the scripts,
not by people.*

Wrong numbers were rare in every setup: twelve in all 90 scripts, and Full, Bare and Alone tied at 0.11 per script
(Table 5). Alone had fewer unsupported numbers (0.56 against 1.06), within the noise, and cost about a twelfth as
much. Shown pairs of scripts, a model judge found Alone's clearer than Full's in all 18 pairs, yet picked Full's as
the one it would rather watch in 16 of 18. I should have expected this. The facts come from the same searches with or
without the plugin, and what the plugin changes is the film.

### What a film costs and how long it takes

The median film needed <span>$</span>0.28 of inputs that cost money per film: the narrator's voice (<span>$</span>0.07, logged) and the
computer time to render it (<span>$</span>0.20, estimated at cloud rates). With music generated by ElevenLabs it came to about
<span>$</span>0.45. Claude Code ran on my <span>$</span>100 a month plan, a flat fee whatever the number of films. Across the 107 films the
middle half cost <span>$</span>0.26 to <span>$</span>0.46, and the most expensive <span>$</span>1.25. Figure 12 compares the routes.

![Cost of one 60-second video by route, on a log scale.](fig05_cost_per_video.webp "Figure 12. Cost of one minute of video by route, log scale; bar = central value, line = low and high estimate. Showtime's bar is logged voice credits plus estimated music and render; every other route is from published prices.")

The flat plan hides the model's share. At API prices, the Claude Code sessions for the films come to <span>$</span>2,295. The
median film had <span>$</span>5.35 charged directly to it, far more than the voice, music and render together. (A session counts
toward a film when at least 60% of its mentions of films name that film.) The median film took 42 minutes of agent
work spread over 3.1 hours. I typed fewer than two prompts per finished film, because batch sessions worked on many
films at once. Most of the time goes to rendering: three films rendered from scratch took 67.5 to 194.5 minutes,
almost all of it drawing frames. Films that reused cached frames took a median 24.5 minutes.

### Does it work at volume?

- **The same frame twice.** On five films I drew 20 frames each in Node's main thread, then again in a fresh worker in
  reverse order, and hashed them. All 100 pairs matched byte for byte, on one machine. The browser preview I use for
  scrubbing differed from the renderer on 11 of 20 frames for one film; finished films never come from the preview.
- **Numbers in the ledger.** Every film that gives its answer as a number has it in its ledger with a source, 102 of
  102. That shows the number is written down, not that the source backs it. A reviewer session that read 85 films
  against their ledgers found four number faults that had reached finished films, which I fixed and checked.
- **People watched.** By 17 November five Reels had 10,156 views from 8,867 accounts, about 2,000 each, with no paid
  promotion, on an account with 8 followers. Two-thirds to three-quarters of viewers stayed past three seconds, and the
  median film was watched for 36% of its length.

### Where Showtime fell short of the alternatives

- Pictures, as a model judged them from stills: the plugin's films didn't score above Claude Code with a long prompt,
  and side by side as rendered they came last, because of the bottom band.
- Cost and speed: the plugin runs cost about the same as the long prompt and took about as long. Against the short
  prompt they cost twice as much and took twice as long.
- Scripts, against Alone: Full had more unsupported numbers (within the noise), cost about twelve times as much, and
  the judge found Alone's scripts clearer.
- Price per video against the online tools: by published price, Fliki (<span>$</span>0.16 a video) is cheaper than the plugin's
  <span>$</span>0.45 and Pictory (<span>$</span>0.48) about the same, though neither made the film asked for (Table 4). A render from scratch
  takes one to three hours.
- Against HeyGen, side by side: the plugin placed ahead of HeyGen in only 2 of 4 head-to-head judgements.
- Range and audience: it draws one look, lit pixel art. Viewers watched a median 36% of each film, and the five Reels
  drew 7 shares.
- Its own checks: on today's rules none of the 112 beat sheets (the 107 finished films plus 5 unfinished ones) passes
  every check, mostly because two checks arrived after nearly every film was made.

## 5. Limitations and threats to validity

- **Who judged the pictures.** The model judge saw stills, not motion. I saw motion but knew the setups, and I would
  know the plugin's look even without labels. Viewers who don't know the setups haven't rated them yet.
- **Choices made after seeing data.** The side-by-side ranking and the crop check were added after the first scores
  came back. The crop was chosen after reading the judge's reasons: it removes the one flaw specific to the plugin. It
  also hides any words the other setups put in that area, which a platform's text would cover too.
- **The baseline depends on me.** The long prompt is my description of my own method; another author's prompt could do
  better or worse.
- **Small samples.** Three questions with two runs each in the picture test, six in the script test. Wrong numbers were
  too rare to separate setups.
- **Model grading.** The script test was planned as 54 runs graded by people; it became 90 runs graded by a model. Its
  answer keys were drafted by a model after the runs began (hashed before any grading), and the grader is from the
  same family as the writers.
- **The online tools ran once, on free plans.** One question, one run each, on free plans (watermarks, length limits,
  and 720x1280 exports where there was an export at all). HeyGen made 36 seconds after its free limit stopped a
  60-second run. Paid plans might do better. Hand animation and AI video models are compared by published prices.
- **One machine.** The same-frame test ran on one machine and one Node version. Costs and times miss the sessions on
  the cloud render machines.

## 6. Which goal I reached, and what changed

Showtime is not the project I proposed. My proposal was a computer-use tool; I dropped it early for this one because
this was far more fun. So I never wrote goal tiers for Showtime, and Table 6 gives the tiers I would have set at the
start, written now. I expected a flat 2D tool: an agent writing code for 8-bit explainers, sprites on a flat
background, like the left of Figure 13. I didn't expect to get the look of 3D, or to learn how a renderer works on the
way.

![Left: the shrimp moment drawn as flat 8-bit pixel art. Right: the same moment from the real film, lit 3D pixel
art.](fig19_flat_vs_lit.webp "Figure 13. The same moment twice. Left: a flat 8-bit version drawn for this post (scripts/eightbit_shrimp.mjs), the look I set out to make. Right: frame 1,860 of the real film.")

| Tier | What I would have proposed | Reached? |
|---|---|---|
| 75% | An agent that turns a "why" question into a short flat 2D 8-bit video: sprites, on-screen words, one sourced number, music, all drawn by code | Yes. Flat sprites are still in the kit for walking characters and props |
| 100% | The same with the look of 3D: lit, shaded shapes with depth, anatomy that reads correctly, the same frame every time | Yes, except fine human detail: hands bent the wrong way and a thumb passed through a coin, so hands got their own rules (reference photos, a frame-by-frame check). Creatures come out right from a reference photo |
| 125% | Run a real channel with it: films at volume, posted on real platforms, a website, real viewers | Yes: 107 films, Reels on Instagram, films on YouTube, [whyarcade.com](https://whyarcade.com) |

*Table 6. The goal tiers, written in hindsight. I reached all three.*

## 7. Links

- **Code, data and evaluation:** [github.com/djordjeivanovic11/cs2680-showtime](https://github.com/djordjeivanovic11/cs2680-showtime).
  A fresh clone passed `npm ci`, 365 tests and the determinism check on 5 December. The picture test is in
  [`eval/video/`](https://github.com/djordjeivanovic11/cs2680-showtime/tree/main/eval/video/): the plan, both prompts, every run's session log and the code it wrote, the key, the scores,
  `compare.html`, and the online tools' stills and prompt in [`eval/video/tools/`](https://github.com/djordjeivanovic11/cs2680-showtime/tree/main/eval/video/tools/).
- **The films:** [whyarcade.com](https://whyarcade.com), [@whyarcade](https://www.instagram.com/whyarcade/) on
  Instagram, and the four YouTube links at the top.
- **Where the channel runs:** Why Arcade runs from a separate private repository, the studio, because it holds API
  keys, account logins and the posting tools. This public repository is cut from it.
- **Render one yourself**, with no API key (the full rubber-ducks film took 9 minutes on my laptop):

```bash
git clone https://github.com/djordjeivanovic11/cs2680-showtime.git
cd cs2680-showtime/pixel-studio && npm ci
mkdir ../demo-project && cd ../demo-project && git init
node ../pixel-studio/scripts/init.mjs --examples
node toolkits/pixel-space/render/render.mjs films/why-arcade/rubber-ducks --no-remote
```

- **Every number in this post** traces to a file or command in the repository: [`REPO.md`](https://github.com/djordjeivanovic11/cs2680-showtime/blob/main/REPO.md) lists them. To re-run the
  analysis from the repo root: `python3 -I scripts/summarize.py`,
  `python3 -I eval/summarize_ablation.py` and `python3 -I eval/video/analyze_video.py`. The catalogue numbers were
  harvested from the private studio, so re-running the harvest itself needs the studio's films.

## 8. How I used AI

**What I delegated.** Claude Code wrote most of the code and first drafts of the text: the renderer, the drawing kit,
every film's ledger, beat sheet and scenes, the skill files, checks and hooks, the figure scripts, and first drafts of
this post and the poster. ElevenLabs made the voice and some music. A second coding agent set up the cloud render
machines. In the experiments, Claude sessions made the films and scripts, drafted the answer keys, fact-checked
the scripts and judged the films.

**What I did myself.** I designed the setup (which skills exist, when hooks fire, what a film must pass), set the
quality bar, wrote down each experiment's plan before its first run, wrote the long prompt, watched the films, deleted
weak ones and approved every post. Most rules in the skills came from me watching a film and saying what was wrong.

**Where it helped.** About 85 of the 107 films were finished in three days on a render pool, a set of rented cloud
machines rendering films in parallel. I couldn't have written that much scene code, research and checking by hand in
a semester.

**Where it misled me, and how I caught it.**

- **It called films finished that I wouldn't post.** Its first film was dull and drawn in crude "programmer art"
  pixels. Later it made films in an illustrated, hand-drawn look, which I threw out in favour of lit pixel art. I only
  caught both by watching the renders myself.
- **It drew bodies wrong.** Hands bent backwards, a thumb passed through a coin, and an elephant's ear sat behind its
  leg instead of in front. I found these by stepping through the film frame by frame, and each fix became a rule in
  the skills so it wouldn't happen again.
- **It put wrong numbers in finished films.** Four films went out with a number that didn't match its source. A
  separate reviewer session, checking films against their ledgers, caught them, and I checked each fix.
- **Its reviews were too generous.** In an overnight review of 85 films, a reviewer session marked 26 as ready to
  post, but only 11 of those had no serious problem left open. I didn't notice until I counted for this post.
- **It overclaimed and described things wrongly.** The first draft of this post it wrote was built around a question
  my experiments never tested, and a summary it wrote said the renderer was built on HTML when it actually draws into
  a plain array of pixels in Node. Checking its text against the code and the data exposed both.
- **It made a mistake in the experiment.** The plain-Claude setup was supposed to run with nothing of mine loaded,
  using Claude Code's "safe mode". In the first trial run, safe mode still loaded one of my plugins. A check at the
  start of each run caught it, and I threw that run away and re-ran it with every plugin switched off.
- **A model judge misread a design choice.** The side-by-side judge treated the dark band at the bottom of the plugin's
  frames as a broken frame, when it is there on purpose for the platforms' captions. Its written notes gave this away,
  and re-ranking the films with the band cut off tested it.

**What it cost.** Claude Code ran on my <span>$</span>100 a month plan, nothing extra per film. At API prices the logs show about
<span>$</span>5,400 of usage across all logged days, <span>$</span>2,295 of it for the films. ElevenLabs used about <span>$</span>9 of credits for narration
and <span>$</span>3 to <span>$</span>10 for music at list price. The script test used <span>$</span>158 of usage at API prices and <span>$</span>18 for fact-checking,
and the picture test <span>$</span>112 for its 17 logged runs, all on the same plan. The online tools ran on their free plans, for
<span>$</span>0.

## What it adds up to

A one-minute animated explainer doesn't have to be drawn by hand or generated by an AI video model. It can be a
folder of three kinds of text file: a ledger that lists every number with its source, a beat sheet with the words to
show and say, and scene code that draws the picture for any moment. A renderer turns that folder into a narrated film.
Four choices make it work. Each frame depends only on its time, so any frame can be checked on its own and reused
from the cache. The narrator's recorded voice sets the timing. The picture is drawn small and scaled up, so it stays
pixel art. The words are drawn on top at full resolution, so they stay sharp. With Claude Code writing the files, I
made 107 films in four weeks. Each cost a median of <span>$</span>0.28 for the voice and the rendering, on top of a flat <span>$</span>100 a
month for Claude Code.

Would I use the plugin? Yes. It's the only setup that makes the whole film: voice, music, the channel's look, a
source for every number, and room for each platform's captions. On the pictures, I and ten friends liked its films
best. The closest rival is Claude Code with a long prompt that copies the plugin's method; Claude Code with only the
task makes much weaker films. The online tools got the look, the resolution and the length wrong, and Pictory
wouldn't let me download its film at all. A model judging still frames saw no difference until I cut off the
plugin's bottom band. So the next test is strangers who don't know which setup made which film, rating them blind.

<img src="qr-whyarcade.webp" alt="QR code that opens https://whyarcade.com" width="160">

*Scan to open [whyarcade.com](https://whyarcade.com).*
