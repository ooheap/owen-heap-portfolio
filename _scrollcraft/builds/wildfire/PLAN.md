# PLAN: wildfire story

## Grammar: Field report (new grammar)

A documentary-style data story. The page alternates two kinds of section with
hard cuts: **plates** (photographic, layered, at most two lines of type, the
"footage") and **evidence spreads** (dark ground, a chart in its own column, a
prose column beside it, the "graphics and narration").

- **Forbids:** type laid over a chart; a chart laid over a photograph; `scrub`
  video (there is no footage, and the evidence is the motion); `pan` rails;
  `magnet` and `spotlight`; continuous `drift` (each section paints its own
  ground); invented numbers (every figure on the page comes from `data.json`).
- **Nav:** a margin *slate*: chapter names listed down the left edge on desktop,
  the current one lit, each a jump link. On phones it collapses to a one-line
  slate at the top showing the current chapter.
- **Hero:** a layered photographic plate (far sky and ridges, the title, burned
  snags in front of the title, ember atmosphere), a short pin.
- **Close:** end credits. Takeaway, sources and method roll as credits, the CTA
  is a line in the credits ("Read the methods"), and the last screen holds.

Why not the eight defined grammars:
- *Filmic one-shot*: no footage, and the user asked for distinct scenes.
- *Chaptered editorial*: closest relative, but it forbids media above the fold
  and the user asked for a cinematic, photographic open.
- *Live surface*: this is not a product.
- *Continuous world*: the user chose distinct scenes.
- *Typographic poster*: the evidence is charts and maps, not a sentence.
- *Gallery*: not a range of objects.
- *Split stage*: only the peak is a two-sided comparison, not the whole page.
- *Rhythmic cutlist*: wrong energy for a reflective data story.

## Signature move

**Stake your call, then burn through the forecast.** Before the peak the visitor
sets their own guess for 2026's acres with a slider. In the peak, the model's
forecast map sits on a canvas over the real map; scrolling advances a burn
front (noise threshold with a glowing ember edge) that eats the forecast away
and exposes what actually burned. A ruler then places three marks: your call,
the model's 8.2M, reality's 5.7M.

## Fingerprint gate

Registry is empty: first build, nothing to clear.

## Score

| # | Act | Device | Span | Why this one |
|---|---|---|---|---|
| 1 | Cold open | `pin` + layered `parallax` planes | 1.6 | Depth: the snags overtake the title |
| 2 | Scale | `flow` + `count` | flow | One real number landing |
| 3 | Trend | `reveal` (wipe right) on a full-width SVG chart | flow | Years arriving in order is the point |
| 4 | Season | `parallax` plate + `flow` chart | flow | Unease from a photograph, then evidence |
| 5 | Where | `pin` with decade layers on cues | 2.0 | The map fills under your hand |
| 6 | Why | `flow` + `count` (correlations) + `reveal` skill bars | flow | The surprise lands as numbers |
| 7 | Spring 2026 | `parallax` plate + slider (flow) | flow | Authored quiet, the visitor commits |
| 8 | **2026 reveal (peak)** | `pin` + bespoke burn canvas | 3.2 | Largest span, the signature move |
| 9 | Credits | `flow`, holds | flow | Resolution |

Families used: pin, parallax, flow/in, count, reveal, bespoke canvas. No family
twice in a row at the act level. Peak span 3.2 is the largest by a clear margin
(next is 2.0).

## Revision: layered plates (user request mid-build)

The user asked for more images built as foreground / text / background. Three
plates now carry the hero's depth treatment, each made from Gemini edits (a
black-and-white matte plus a clean plate with the foreground removed), with the
headline placed between the planes in open sky or open ground:

- **Hero**: ridge plate, title, burned snags, embers.
- **Season** (act 4): smoke and far ridge, dark-ink headline in the sky, oak hillside in front.
- **Credits** (act 9): misty burned forest, headline between the trunks, near trunks in front.

The snowpack plate (act 7) stays a single plane: Gemini would not separate its
slope from the range behind it, and a flat plate suits the page's authored quiet.
On phones the hero snag layer is cropped twice so a trunk frames each edge and
nothing crosses the title.
