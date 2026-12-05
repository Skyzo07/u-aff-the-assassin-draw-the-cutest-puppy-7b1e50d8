# Strategy — Draw the Cutest Puppy

## The judge, in order
1. How cute the puppy is at first glance.
2. Craft — composition, colour and detail.
3. Originality.
4. Fit to the theme.

Everything below is decided in that order. The image is judged pairwise
by a vision model, so the first glance is the whole game: a big face,
giant glossy eyes, and a smile that reads in under a second.

## Candidates explored (6 drafted, 4 rendered, 3 judged internally)
- **A — Golden head-on pup**: classic portrait, big eyes, red collar.
- **B — Tiny corgi**: wider head, even bigger eyes, tan eye patch, freckles.
- **C — Cream spaniel, pastel, flower**: storybook pastel; not rendered —
  the pastel palette risked a weaker first-glance punch than A/B.
- **D — Pixel-art puppy**: not rendered — blocky pixels read as "game
  sprite", not "cute puppy", and would likely lose criterion 1.
- **E — Sleepy puppy curled on a cushion**: closed happy eyes, tongue out,
  hearts. Very sweet, but closed eyes lose the glossy-eye contact.
- **F — Puppy peeking over a fence**: head + paws over a board. Charming
  story, but the board eats a third of the frame and hides the chin/body.

## Winner: G (A + B hybrid, two improvement rounds)
Rendered A, B, E, F and inspected each visually. A and B both worked, but
both had the same defects: the floppy ears were thin slivers hidden behind
the head, the head tuft read as a crown, the muzzle was built from three
overlapping ellipses with visible seams, and the paws floated detached at
the bottom edge. Round 1 (G) fixed all four: layered wide ears (dark outer
+ golden inner) that clearly frame the face, the tuft replaced by a soft
forehead light, a single seamless muzzle, and a chest for the paws to rest
on. Round 2 (G2/G3) narrowed the chest so it reads as a sitting puppy
rather than a second ball, re-seated the collar at the neck junction, and
moved the daisy to straddle the head/ear edge.

Final image: golden head-on portrait, eyes at B's oversized scale with
double catchlights, layered floppy ears, red collar + gold tag, daisy,
paws with pink toe beans on the chest, warm peach background with soft
bokeh. It wins on (1) the eyes + tongue-out smile hit instantly, (2) the
puppy fills the frame with a clean warm palette and layered detail,
(3) the daisy, layered ears and chest-paws composition are a distinctive
take rather than a generic puppy, (4) it is unambiguously a cute puppy.

## Panel
The CrowLLM panel was attempted three times (models list twice, one chat
call) and was unusable: the shared key's 10 req/min ceiling is saturated
by parallel coordinators tonight (two dropped connections, then HTTP 429).
No scores were invented; the internal visual winner stands. Full record in
the workspace `panel-results.json`.

## Engineering
- Python 3 stdlib only; hand-rolled PNG encoder with adaptive per-row
  filtering; deterministic (seeded PRNG, no time, no network).
- 1024×1024 canvas, ~6 s runtime, output ~127 KB (gate: ≤ 1 MiB).
- Verified: 3 runs byte-identical, PNG header/size/dimensions within the
  gate, image visually inspected after every round.
