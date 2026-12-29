# The daily 3D shorts: three a day, each start to finish in one sitting

Operator, 2026-11-28, after the lava short spent 90 hours without a video: *"fix whatever is broken and make this into
a fully autonomous system that produces a new 3d video in a timely manner like at the very least 1 a day."*

What was broken was never the render (about two hours on twenty free runners). It was that every shot was three
hundred lines of hand-written Blender, found wrong one forty-minute judge round at a time, in a loop whose only exit
was a pass from a panel that tops out near 78 against a bar of 70. A daily short is made differently:

| | legacy story | daily story (`"pipeline": "daily"` in script.json) |
|---|---|---|
| the place | a set built by hand | a BUILT place from the kit: `s.room(...)`, or `s.sky` + `s.ground` + `s.kit("house")` (never a photograph: operator 2026-11-28) |
| the props | modelled by hand | scanned models placed by where they are on the screen |
| a shot | 200-400 lines | about 15 lines of `store/director.py` |
| a look at it | 5 minutes | 20 seconds (`QUICK=1`) |
| the checks | 22 strict gates, any one stops the build | all still measured and printed; none stops the build |
| the exit | a panel pass | the day's video renders (`data3d_ship.yml`); the operator's yes posts it |

Nothing here posts. `data3d_upload.yml` on main posts, on the operator's word, through the showrunner gate.

## A Data EXPLAINER, grounded: the point is to explain stuff (operator, 2026-12-04)

*"Did we forget this is supposed to be a data explainer channel ... the reason they're so hard to get into is there's
no what, when, where, why, how, who. Like, men drove their pickup truck into a card shop. Okay, like, are they real
men? When did this happen? ... there's just no soul, pathos, ethos, information"*, then: *"not everything needs to be
like the old 2D channel where it's all pure data ... but our stories are getting very ungrounded ... someone crashing a
pickup truck into a shop to steal cars, that type of shit is just not anywhere close to what this is supposed to be."*

So a topic is a QUESTION about the real world that real data answers, told through one real event as its face:
not "a crew robbed trains" but "why is hail getting bigger?", with the Texas storm that smashed a town's cars as the
picture. Every candidate and every script from `GROUNDED_SINCE` (2026-12-05) carries:

- **the question** it answers, a HOW as often as a why (operator, of the first batch: *"some of those maybe should
  have been hows"*: "How does a highway explode?" beats "Why did a Texas highway explode?"), and **the finding**: the measured fact it teaches, with its number and
  its yardstick (what normal is), from a named publisher (NOAA, USGS, the CDC, a university study, a government
  agency). One number a beat, said as a size the viewer can see, the rest in words ("it nearly doubled").
- **who, what, when, where and why.** The first two lines say who (real people, named or plainly described), what
  happened, when (a month or season and year) and where (a city, state or country). The middle says why it happens or
  how it works. The close says what it means for the viewer, then the question.
- **soul**: a real person the viewer can feel for (the farmer, the family, the pilot), not a faceless "someone".

No topic is banned by name (operator, same night: *"we don't need to do anything crazy like, oh, block crime, block
heist ... It's to explain stuff to people"*): any story passes when it EXPLAINS something. A new stake, `you` (it
changes the viewer's own life), joins the others. The stranger now scores
LEARN (do I know something true about the world, with a number, and the five Ws?) and code takes nothing under
`MIN_LEARN`. `story_gate.py` holds the script to `context` and `data` in code and asks its cold readers to name all
five Ws and what they learned. `tests/test_data3d_a_short_is_grounded.py`.

## The run, in order (about three hours, most of it the render)

0. **The scoreboard first, every run (operator, 2026-12-03: *"we need to be sure we're frequently checking the
   analytics ... on every video we post every day ... it's very clear what types of videos get views and what types
   don't"*).** `git fetch origin main`, then `python tools/data3d/daily/scoreboard.py <(git show
   origin/main:state/analytics_explainer/latest.json) <(git show origin/main:state/explainer_posted_log.json) --write`
   and commit `daily/scoreboard.json`. Read every row: each 3D short posted, its views at its age, how many of the
   people shown it chose to watch, HIT / STALLED / FLOP against the 3D median. Before writing a batch, name in the
   batch's `note` which posted short each candidate is most like and how that one did; a candidate most like a FLOP
   is not written. The stranger in step 1 is shown the same scoreboard (`pick.evidence`). A short that flops gets one
   line in project memory (`data-3d-scoreboard`) saying what it was and the likely reason, so no later run repeats it.
1. **Topic: a batch, and a stranger picks (`daily/pick.py`, 2026-11-30).** The operator, of a short the judge passed
   at 91: *"What's picking these topics? ... at the end of the day, it's still a video about tumbleweeds."* The run
   that thinks of a topic never chooses it. Search the web for what happened THIS year or the last two, and write
   at least ten candidates to `daily/picks/<date>.json` (shape in `pick.py`). Read `daily/topic_seeds.json` first:
   from 2026-12-06 (second batch) every topic is a WHY about a real thing you can SEE getting bigger, stranger or worse, answered by
   science (operator, 2026-12-06: *"why is hail getting bigger? That's a good idea"*; scams, prices, tips and gadgets
   are out), and the stranger refuses one under `MIN_WHY`. Each is an EXPLAINER (a `question`, the
   `data` finding with its source, the five Ws in `w5`; see the section above) told as a true STORY (someone wants
   something, a turn, a payoff), each with a `stake` for the viewer (`threat`, `money`, `villain`, `extreme` or `you`: a
   curiosity about a plant, an animal or an object has none), the one picture a viewer would describe (`seen`), and a
   source. None already in `daily/used.json`, no history. Push `.github/triggers/data3d_pick` (`date=<date>`, a new
   `rev=`); in about three minutes `preview-renders:data3d/picks/<date>/pick.json` holds a blind brain's ranking,
   read as a scrolling stranger who is not told whose videos they are: would they stop, would they send it to a
   friend and with what message, could they say "so what". Code takes the best of those it would stop for. Copy that
   file to `daily/picks/<date>.pick.json` and make `order[0]`; take a later one in `order` only when the kit cannot
   stage the first, and say why. `ok: false` means none was worth stopping for: write a new batch, twice at most,
   then make the best of the last ranking. The script records it: `"pick": {"date": "<date>", "id": "<candidate id>", "why": "<the
   stranger's words>", "why_not_first": ""}`; the ship run refuses a daily story without one. Every claim in the
   lines needs a source with the sentence that says it.
2. **Script.** `stories/<slug>/script.json`: `pipeline: daily`, `title`, `voice`, five `lines` (about 15-20 spoken
   words each, a hook that names the thing, each line because-of or but the one before, a question to end),
   `links`, `sources`, `sets` (one place name per line, all different), `draft_windows`, and from 2026-12-05
   `context` (`who`/`what`/`when`/`where`/`why`, each the words of the lines that say it; the first four in lines 1-2)
   and `data` (`finding`, `source`: one of the sources' urls). Copy `stories/spacejunk`. Then
   `python tools/data3d/store/story_gate.py judge <slug>` before any shot.

   **The brief comes before the lines** (operator, 2026-12-12: *"the scripts are still pretty weak"*, of jellyfish,
   pozzuoli and kipnuk, all the same shape: the headline, the headline again with a date, two facts, "Would you
   ...?"). From `STORY_SINCE` the script carries `brief`: `belief` (what a viewer assumes), `surprise` (what is really
   true), `question` (the ONE thing the opening leaves them waiting to find out), `payoff` and `payoff_line` (the line
   that answers it: the last or the one before, never line 1 or 2), and `hooks` (five DIFFERENT hook concepts: a
   threat, a paradox, a before/after, a person's loss, a misconception; line 1 is the best TRUE one). And `learns`:
   one entry per line, what the viewer knows after it that they did not before; two the same is a repeat. Line 2 is
   never line 1 again with a date: the when and where ride inside new information ("Last August the pink swarm got
   into the cooling water"). The cold readers now name the loop, the line that answers it, any line that only repeats
   another, and whether the closing question could end any video ("Would you swim in it?"), and each of those fails
   the story. The playbook this follows is `data_learning/STORY_FIRST_SCRIPT_PLAYBOOK.md` on main, sections 4-5.
   `tests/test_data3d_a_story_opens_a_loop.py`.
3. **Places.** One BUILT place per line, each different from the others and from every place in `daily/used.json`.
   The operator, 2026-11-28, of photographed backgrounds: *"It looks so weird just having random real-life
   backgrounds in there."* `s.place` is retired and raises. Indoors: `s.room(floor=, tint=, window=, hole=)` (scanned
   floor, painted walls, skirting, cornice, a window the sun comes through) dressed with scanned furniture
   (`s.model(id, at=(x, y, 0))`). Outdoors: `s.sky(preset, sun_az)` (a pure sky, it only lights), `s.ground(kind)`,
   `s.kit("house", loc=, wall=, roof=)`, `s.kit("road", ...)`, scanned shrubs, tables, lamps. Vary floor, wall colour,
   furniture, sky and layout so no two places look alike. New models and textures come through `model <id>` /
   `texture <id>` lines in `.github/triggers/data3d_assets` (the session's proxy refuses Poly Haven; the workflow
   reaches it), then `git fetch origin data3d-assets && git archive FETCH_HEAD polyhaven | tar -x -C cache`.
4. **Shots.** `stories/<slug>/shots.py` with `store/director.py`. The grammar that passes (280 verdicts audited
   2026-11-27): HE does the thing (s.handle) or it happens to him; one locked lens; three props at most; the event beside him, big.
   Look at each: `STORY=<slug> SHOT=n QUICK=1 KEYS=4 python -I store/shots.py /tmp/out 6 30` (four stills, 20 s).
   **Then MEASURE each: `STORY=<slug> SHOT=n PHYS=1 python -I store/shots.py /tmp/out 6 30` (about 4 minutes; exit 0
   is a pass). Once the voice exists, measure with `NARR=<narration.json>` too (`gh run download <run> -n narration`): the
   ship's check times every shot to the voice, and a move keyed near the end of a 6 s test shot is cut off in a 5.4 s
   one (firestorm, 2026-12-08: two shots passed at 6 s and failed the ship).** caaleb, 2026-12-04, of the day's shorts: *"props were constantly going through each other and data was
   freaking [like] the exorcist"*. The ship workflow used to render with every measured check reporting and nothing
   stopping, so the checks named all of it in the log and the video went out anyway. Now `data3d_ship.yml`'s
   `physical` job runs exactly this, STRICT, before a frame renders: CLIPPING (him through anything), PROPS (a moving
   thing through any solid thing; `s.touch = ("a:b",)` names a pair a story puts INTO each other on purpose, like a
   man inside a pipe in a wall), ANATOMY, TWITCH (whip, FLUID, REACH) and STEADY. What it fails on, and the fix that
   works: a hand job beyond his reach (REACH: bring the thing to him, a world point within ~0.8 of his arm, never 45 cm
   behind his hand line); anything on the floor (he cannot bend: raise it to hand height); an emote word as a body
   act mid-shot ("alarmed" swings his arms: use ("face", "alarmed")); a thing he holds at "chest" (sinks into his coat:
   use "show"); a prop that rotates into the wall it is hinged on (swing it away from the wall).
   **Stage to HIS size, measured** (card shop rebuild, same day): his arm is 0.19 m, his coat 0.12 m round, and his
   head is 0.46 m across and starts AT his shoulders (shoulder 0.48 m, head 0.53-0.88 m). So the only working space is
   a thin shell: beside him at his side, or low in front (below 0.47 m, or his forearm goes into his chin). A tub,
   a box over ~0.16 m, anything big HELD in front of him sits in his coat. What works: build
   the set AROUND him (a desk in FRONT of him, its near edge just off the coat, a button low at his hand; a door at
   his SIDE, where a tool reaches it; turn the set about his hand, `Matrix.Rotation` + a pivot empty, rather than
   turning him); give him a TOOL to reach (a crowbar's claw, not his hand, meets the door); a small thing held by its
   INNER side so it sits out beyond his hand; a big thing moved by a MACHINE he starts (a button and a turntable), or
   thrown (two objects: the one in his hand hides at the release, its twin flies). A sledge swings in the plane of
   his arm, out at his side, never overhead. `s.handle(..., both=False)` for anything one hand holds, or the
   both-hands carry puts it in his belly. Every walk (`step`) jerks his whole body: avoid it; fall the door AWAY.
   Measure against the REAL narration timing: `NARR=<narration.json>` (from `gh run download <run> -n narration`).
   The showrunner held the first daily short (spacejunk, 44) mainly as `decorative_mascot`: Data stood beside the
   event. In every beat HE does the thing or it happens TO him (he catches it, carries it, dodges it), and every prop
   is the story's own, never set dressing. The second (built world, 57) was held for the same thing, because the
   director had no verb that put his hand on a thing. It has one now, so use it in most beats:
   `s.handle(thing, [(0.0, "chest"), (0.35, "show"), (0.7, "low")], side="R", back=None)` and he carries the
   thing on his palm through those points ("chest", "show", "up", "out", "low", or a world point within his reach
   such as a table top), called BEFORE `s.act(...)`; then `s.happens(..., moves=[thing])`. A beat where he only
   looks, shrugs and reacts is the defect. Fix what the stills show. Two looks a shot, three at most; a shot that still fails loses its hardest element.
   **Then a STRANGER looks (`daily/look.py`, 2026-11-29).** You know what every prop is meant to be, so your own eye
   passes a white blob as a hailstone: the hailstone short was rendered in full twice in one night (52, then 65) for
   defects its stills already showed. Push `.github/triggers/data3d_look` (`story=<slug>`, a new `rev=`); in about
   ten minutes `preview-renders:data3d/<slug>/look/look.json` holds the showrunner's own read of four stills a shot:
   what it sees, whether each thing the line names is visible, what it READS AS, whether the size reads, and a fix.
   Fix every problem it names and look again, three looks at most, BEFORE step 5. **Copy each `look.json` to
   `stories/<slug>/look.json`: from stories picked 2026-12-06 (but firestorm and brainplastic) the ship run REFUSES to render without a clean look at
   the current shots, or the third look (`ship.look_owed`; operator, 2026-12-06, of the plastic-brain short: "the
   scripts and animations still need work the next video better be better" — it rendered on the session's own eye,
   with a hammer that never struck and comparisons that never showed their difference).** What the picture must hold, learned
   the hard way: the thing the story is about is the biggest prop in the frame and never behind his hand; a size is
   shown against a familiar thing in the same still, both at the same scale-up (he is a cartoon: at true size a
   pineapple reads as an egg, so scale the story's props about 2x together); a made prop has a real surface (bump,
   colour variation, parts), never one smooth colour; the director now GIVES every hand-built flat surface one at done(), and every hand-built part of an `s.happens` event a shape of its own (`store/surface.py`; operator, 2026-12-16, of the ice lake: "the house in the background is like ultra detailed and the main thing the ice block in the sky looks like 6 white polygons"), so build the hero from its plain colour and a name that says what it is (ice, clay, rock, steel, wood, concrete) and let it be dressed; a hero still has to be the richest thing in the frame, so prefer `s.real` when a real model of it exists; what the line says happens is seen happening. In shot 1 his face and the prop stay below the top 28% of the frame (the hook text is laid there). A number on a prop is dark ink on a light band, clear of his head at every still and inside the frame. Nothing is held at his mouth. Two things a line compares stand side by side for the whole beat.
5. **Render.** Push `.github/triggers/data3d_ship` with `story=<slug>` and a new `rev=`, as a commit of its own with
   the message exactly `data3d ship: <slug>`. It voices, renders every shot, assembles, and puts `data3d_short.mp4`
   on the `preview-renders` branch under `data3d/<slug>/`. THREE A DAY (operator, 2026-12-02: *"we need to be
   pushing out like 3 of these a day"*): the run starts at 7:17, 15:17 and 23:17 Central, and each start begins a
   new video beside whatever is still rendering. The commit message is the render's lane: a new push for the same
   story replaces its render, a push for another story renders beside it. Stagger ship pushes by about an hour so
   three renders are not all on the twenty runners at once.
6. **Deliver, at the target.** The judge ships at 70; the operator does not (2026-12-01, of the 70 jet short:
   "that's mid ... it's a video, but it's not great"). The run writes `deliver.json` beside the verdict
   (`ship.deliver`, target `ship.TARGET`): under the target, reshoot the shots the judge's `fixes` name
   (`reshoot=`, `reuse_run=`, `polish=<n>`), `ship.POLISH` rounds at most, then bring the best take with its score.
   The usual cause of a mid score is that the story's CLAIM is not on screen: what the hook line says (upside
   down, buried, the size of a pineapple) must be unmistakable in shot 1's stills and must HAPPEN on screen once.
   Watch the finished video's contact sheet yourself. Bring the operator the finished video in the
   thread, nothing before it. Add the slug, its places and its gags to `daily/used.json`.

## Direct every beat (operator, 2026-12-12: *"our film brain sucks ... every scene should feel like it was directed by a real director"*)

Not more checks: a way of making each shot. Before any shot code, write the beat as a director would, in the shot's
docstring, in this order:

1. **The feeling** the beat must land: dread, danger, mystery, wonder, loss, resolve or epic. It is also the beat's
   music (`score` in script.json, one mood per line; repeat a mood to keep the cue, change it only where the story
   turns; `story/score.py` crossfades the cues).
2. **The technique that delivers that feeling**, chosen for this beat, never a default. The camera may well hold
   still; *"don't force a camera movement when one isn't needed"*. The vocabulary (`store/director.py`):
   - scale: open semi-close on Data and pull way back to reveal what he stands next to: `s.reveal(t0, t1, tight=)`
   - dread: a slow push, or the world swelling behind him: `s.push`, `s.dolly_zoom(t0, t1, k)`
   - discovery: the focus pulls from him to what he has seen: `s.rack(t0, t1, to)`
   - cause to effect: from his hands, rise to what they set off: `s.crane(t0, t1, rise, look=)`
   - depth in a still place: a slow arc: `s.orbit(t0, t1, deg)`
   - power, menace: a low lens with the thing over him (`cam_h` low, the event high in frame), held
   - impact: `s.shake` on the hit, nothing before it
3. **Blocking in layers**: something in the foreground (leaves, a rail, a fence post soft at the frame edge), Data and
   the action in the middle, the place deep behind; the event where the eye goes, Data's look leading to it.
4. **Light with a reason**: a sky and sun that say the time and the mood (low warm sun, cold overcast, a lamp in the
   dark), the key light from the side, never flat front light.
5. **Performance**: Data does the work of the beat with his hands and body; the face changes once, on the turn.
6. **The cut into the next beat**: what the last frame hands to the next one (a match of shape, motion or colour).

The places are built from real scanned models (Poly Haven, fetched through `.github/triggers/data3d_assets`), not
spheres and boxes; a tree is a tree model, a jungle is many of them close-packed with plants at their feet.

## His hands do the event (operator, 2026-12-19: *"[Data] just stands there while things happen around him ... he's always standing in the same spot ... he feels like he's not part of the thing"*)

Six videos in a row were held for the same reason (`decorative_mascot`): Data beside the event holding something that
"does nothing". Restaging late never fixed it. It is decided at the SCRIPT stage, in this order:

1. **The hero object is at least Data-sized.** A story whose cause fits in a pocket (a vape, a battery, a tick, a
   pill) is a speck at phone size; seven outside looks of the vape-truck story read it as a marker, a bottle, a stick.
   Pick the story whose thing he can put two hands on: a blade, a gate, a wall, a boulder, a wreck.
2. **Each of the five beats is a DIFFERENT visible event.** One payoff picture is used once (three shots that end in
   "trash on fire" is one shot told three times). Write the five events before the five lines.
3. **Each beat names its verb.** The event cannot happen unless his hands do it:

   | verb | what he does | call |
   |---|---|---|
   | walk in | he arrives at the thing from elsewhere in the frame | `s.enter((right, away), t1)` |
   | cross | he goes to a second place | `s.go((right, away), t0, t1)` |
   | push | both hands on it, it travels as far as he walks | `s.shove(o, (right, away), t0, t1)` |
   | carry | it rides between his hands as he walks; the move sizes its own grip (he holds the near end of its sides, its middle at palm height), so build the load at any height, about 0.2 wide | `s.haul(o, (right, away), t0, t1)` |
   | shove a thing that stands fast | both hands on it, he steps into it and it does not travel (the tree he shakes); key what the shove does from t1 | `s.lean(o, t0, t1, r=trunk radius)` |
   | throw the handle | the handle on the machine's OWN flank goes down in his hand | `s.lever(handle, t0)` |
   | wind | his hand rides the rim of a wheel that is joined to what it drives | `s.crank(wheel, t0, t1)` |
   | lift, set down, hold up | the thing rides his palm(s) | `s.handle(o, keys)` |
   | press | a seated button dips under his hand | `s.press(o, [t])` |

   A hand that leaves a MARK (a wiped stripe, a drawn line): take the path from the hand itself, never from
   `s.hand_point` guesses. `s.handle` an empty through the sweep, read its world position on every frame of the
   shot (`range(D._F(s.T(0)), D._F(s.T(1)) + 1)`: a shot's frames are NOT 1..NF, the story runs on one timeline),
   and key the mark to grow along it (stories/yellowcity shot 2).

   A walk-in should END the moment the hand job starts reaching (enter `t1` about 0.1 before the job's `t0` in a
   long shot): an arm that hangs for a second and then lifts passes through his coat for a frame.

   **A coat of something on the whole world** (pollen, ash, dust, snow): `FX._snowed(material, col=FX.POLLEN,
   lo=..., lie=2.2)` on every material in the scene (stories/yellowcity `coat()`). `lie` is for big flat grounds:
   it lays the coat in blown drifts in world space with a grain of its own, so a street is never one flat sheet.
   What pours off a thing like smoke is `FX.smoke_column` in that colour with keys that hold (yellowcity `haze()`),
   not a `dust_puff`, which is gone in three seconds.

   **A coat is only a colour. What the story is ABOUT needs depth** (three outside looks of the pollen story,
   2026-12-20: "stained concrete", "yellow paint on wood", "no thickness, no powder"). Where he touches it, lay
   `FX.powder(name, centre, (across, deep), yaw, thick)`: a real heaped layer with a lit edge. A blade or a tyre
   takes a strip out of it with `FX.powder_cut(layer, cutter)` (key the cutter to grow behind the blade); a finger
   writes in it with `FX.powder_write(layer, "WORD", origin, across, up, size, width, f0, f1)` or draws any line
   with `FX.powder_trace`. Leave the thing UNDER the layer its own colour (skip it in the coat) so the cut shows
   red paint or dark road, not more yellow. Name the layer with "dust". A word on a surface has to be shot from
   above (cam_h about 1.9 over a bonnet) and stretched into the depth (`up` times 2) or it reads as a scuff.
   **What lies ON a thing is grown FROM that thing** (operator, 2026-12-21, of a powder slab laid on a car: "flat
   sheets sitting on a car that wasn't necessarily flat ... glitching into the walls ... when Data wrote his name
   into it, it was unreadable ... you could tell he's going to touch this thing because it looks completely
   different than everything else"). `FX.coating(name, obj, thick, fine=(point, radius))` copies every face of the
   scan that looks up and lifts it along its own normal, thinning to nothing at the border: pollen, snow, ash, dust,
   frost on a car, a bin, a roof. It cannot float or cut through. `FX.coating_write(layer, "WORD", ...)` /
   `coating_trace` press a line to BELOW the surface, so the thing's own paint shows in the furrow and the word
   reads. `FX.powder` (a flat heaped layer) is for flat ground only, never for an object. And the thing he works is a
   scanned model (a wheelie bin, not a blue board): a hand-built slab among scans is the tell.

   **The lens is chosen, not locked** (same message: "we frame stuff like a kid copy and pasting assets onto a blank
   page"). `s.hero(lens=50, fstop=2.8)` stands the camera back: the houses and trees behind him are big and close and
   fall soft, the sky is a strip. 24 mm at f/11 is a small figure on a wide flat ground under half a frame of sky.
   After changing the lens re-check EMPTY and FLOOR and set `cam_h` between them (about 0.65 to 0.8 at 50 mm). A
   shot that has something to reveal starts level and cranes up onto it: `s.crane(t0, t1, rise, look=point, to=point,
   k=0.35)` (without `look` the frame drifts off him). Park real things behind the reveal frame, not bare ground.

   **These are DEFAULTS now, not things to remember** (operator, 2026-12-21: "what did we fix in the system to make
   stuff like this never happen again ... get that shit fixed"). `s.hero()` with no lens is 50 mm at f/2.8 from 0.7
   high (a script pins the old wide lens with `"lens": 24`). `s.real(kind, coat=True)` grows a coat on a model, and
   `FX.powder(..., on=obj)` becomes that coat instead of a slab. A hand-built shape handed to `s.shove`, `s.lean` or
   `s.haul` is swapped for the scanned model its NAME says it is (name the stand-in for what it is: "yard trash bin",
   "garden fence"; the log prints `SWAP`, or `HANDBUILT` when the catalogue has no such model, which is the cue to
   find one with assets/ovfind.py before the shot is kept).

   **A gas does not read at phone size; a billow does.** Four looks called `smoke_column` and `dust_puff` "a faint
   haze behind the tree", "weather", "a camera filter". `FX.billow(name, sources, drift, f0, f1, n, size, life, col)`
   is lit puffs born one after another AT the source points, swelling as they drift: pollen off a tree, exhaust off a
   tailpipe (grey `col`), dust off a blade. Parent its root to a thing that travels (set the frame to 1 first) and the
   cloud trails it. Keep the tree small enough to fit the frame with him (a 2.9 m spruce), not a 12 m trunk.
   A cloud has to LEAVE FROM its source: several small columns on the branches, inside the frame (the frame is
   only about 1.5 wide at his depth), never one big column near the tree.

   Each verb places the thing at his hands itself (`s.bring`), so there is no hunt for the spot.
   `stories/handson` is the proving ground: one verb a shot, all five pass the physical checks. Run it after any
   change to the hand code in `director.py` or `character.py`
   (`STORY=handson SHOT=n PHYS=1 python -I shots.py OUT 6 30`).
4. **A control beside the action is a pole that does nothing.** A lever on a post, a button box, a valve on a stand:
   every look read them that way. The handle is ON the thing that changes, and the change happens right beside it.
5. **The lens lets the move show.** `s.follow(k)` at 1.0 cancels his walk on screen; use 0.5 to 0.75 so he and the
   thing visibly cross the frame. He starts and ends a shot in different places.

## The first second (operator, 2026-12-02: "everyone swipes away")

Measured on the channel's own analytics (`python tools/data3d/daily/opening.py report <analytics_explainer/latest.json>
<explainer_posted_log.json>`): every 3D short stalled at the feed's first test batch, about 1,000 views, because more
than half of the people it was shown to swiped in the first second (engaged share 0.36-0.47). Those who stayed
watched to the end. The first frames of all seven recent 3D shorts were the same picture: Data standing in the middle
facing the lens, holding a small prop, under 25-30 words of text, the event small or behind him, nothing moving.
So, held by `daily/opening.py check` in the ship run:

- **`hook_text`**: at most six words on screen at frame one, big ("A SHIP CRASHED INTO HIS GARDEN"). The full first
  line is only spoken, and captioned below like every other line.
- **The first spoken line is at most 14 words**, the most extreme true thing first ("A cargo ship sailed into a
  sleeping man's garden").
- **The video opens COLD** (`story/assemble.py`): its first 1.3 s is the most violent moment of the whole video (the
  frames with the most motion inside the climax shot the author names as `cold_open_shot` in script.json, required), then shot 1 picks up. So make sure the
  video HAS a violent moment: the event happening big and close, not a sign about it.
- **Shot 1 is the event, not Data presenting it.** The thing the story is about fills the frame and is moving in the
  first second; Data is in it (hit by it, gripping it, running from it), off-centre, never standing square to the lens
  holding a token of it.
- **Pick for the first frame** (`daily/pick.py`): the stranger is asked whether one frame of the video, sound off,
  would stop their thumb.

## Props live in the world (operator, 2026-12-03)

Of the gold bars short: *"look at how data interacts with any prop or how the gold moves and exist in the world."* A
drawer of gold rode in front of his belly on one hidden palm, bars flew one by one off a counter with nobody touching
them, and a tray of gold sat on a car door. So:

- **A thing he carries is in his hands.** `s.handle` now carries anything wider than `CARRY_W` across the lens in BOTH
  hands, one on each side at its middle height (`both=` forces it either way). A one-handed palm under a wide thing
  reads as the thing floating.
- **Nothing moves by itself.** A prop moves only because a hand carries or pushes it, a machine visibly drives it, or it
  falls (`s.fall`). Never `s.move` a loose prop through the air on its own: bars that slide "into the box" need a
  hand (his or another person's) or a chute that is in the picture.
- **Everything rests on something.** A prop that is not in a hand sits ON a surface you can see (a table top, the
  ground, a seat), never on the edge of a car door or in the air beside him.

## One gag once, and the judge reads high (operator, 2026-12-02)

Of the fake video call short, which the judge scored 96: *"it's definitely not a 96, but it's probably like a 80
... that gag only is good once, maybe twice ... not very exciting or retention worthy ... maybe more of the story
we picked. Or maybe ... how we chose to show some of this stuff."* Four of its five shots showed a face coming off a
machine head. The judge scores each shot for whether it reads and whether he does it; it does not see that the
video tells one visual joke five times. So:

- **Five beats are five different EVENTS.** Before any shot is written, write one line a beat saying what a viewer
  would see happen, and no two may be the same kind of thing (a reveal, a count, a fall, a chase, a build). A reveal
  is used once, twice at most. `look.py` now lists `repeats` across the whole video and is not ok with any.
- **Pick the story for its pictures.** A story that is one twist ("they were all fake") has one picture. In the
  pick batch, `seen` must be a story whose beats are different spectacles; take a later one in `order` when the
  first is one twist retold, and say so in `why_not_first`.
- **The judge's number is about 15 high against the operator's eye.** A 96 was his 80, an 87 would be his low 70s.
  Clearing `ship.TARGET` is the floor to bring a take, never a reason to call it great.
- **A fixed thing stays seated.** A button, lever, key or plunger is pressed with `s.press(thing, [times])`: it
  dips and his hand travels. `s.handle` is only for a thing he carries. *"The button sticks to his hand ... it
  looks really weird."*
- **A place is recognised at a glance.** The vault room "doesn't look like a bank vault": build the thing that
  names the place big and whole (a full round door with its wheel, bars, deposit boxes), not a dark hole in a wall.

## Rules that stay (the operator's, all still in force)

Data is the approved model, never rebuilt. The world is BUILT in 3D, never a photograph, never clay or glossy. Every beat is in its own place;
no set, prop gag or background is reused across videos. Props he is near match the place's look (no "Scooby-Doo
effect"): scanned models or plain real materials, never toy boxes. No hold on a still picture: give him something to
do every second or so (`s.act`). Always look at stills before a full render. Posting waits for the operator.

## The caption never covers what the shot is about (2026-12-21)

caaleb, of the name Data wrote in the pollen: "unreadable"; the rebuilt cut then laid a caption across it. Nobody
places a caption by hand. Every shot keeps a list of what a viewer has to SEE (`director.SUBJECTS`): what the lens
cranes or racks to, what his hands shove, lean on or carry, anything written with `FX.coating_write` /
`FX.powder_write`, and anything a story names with `s.subject(point_or_object)`. `store/shots.py` measures where
those and his face sit on screen over the shot and stamps `caps=low` or `caps=high` into every frame's metadata;
`story/assemble.py` captions each line in the band its own frames name (the first line stays low, under the hook).
The log line is `CAPTIONS shot N: ...`.

## Smoke is a volume, never a ball (2026-12-21)

Two judges and caaleb named the pollen clouds as "cartoon balls" / "pom-poms". `FX.billow` puffs are now volumes
(`billow_mat`): thick at the heart, gone well inside their own outline, broken by noise, lit and shaded by the sun.
Same call, same arguments; grey `col` is exhaust. They cost about four times a surface puff to render, so give a
cloud the sources it needs and no more.

## A street is below its kerbs

A road laid above its pavement leaves an open seam the lens reads as a black line across the frame. The road deck
sits under the pavement top, and the pavement block's own side is the kerb. Ground pollen (`coat(ground=1.12)`) is
one blanket, not blotches that show the asphalt.

## The director frames the shot; a story does not type camera numbers (2026-12-21)

Operator, of yellowcity: *"our framing sucks ... We need to be framing stuff like a movie director. And right now, we
frame stuff like a kid copy and pasting assets onto a blank page ... I've said this so many times, and you've never
fixed it"*, then *"what did we fix in the system to make stuff like this never happen again"*. So a shot says only
`s.hero(u=, height=, yaw=)` and builds its set; `Shot.done()` does the rest, for every story:

- **The lens finds its own height** (`_balance`). With no `cam_h`, it measures the ground share (the FLOOR check's
  own rays) and the sky share once the set stands, comes down while the dirt is winning, and raises the far land
  while bare sky is, keeping his face where it was framed. Read its `BALANCE` line. Passing `cam_h` turns this off:
  do that only for a shot that looks down onto a surface he works (a name written on a bonnet).
- **The world does not end in a ruled line** (`FX.far_land` + `FX.far_trees`). Every outdoor shot gets a ring of
  hills beyond the set with scanned trees standing on them. `"far_land": false` in the script for a sea or a plain.
- **The near ground is not a blank strip** (`_foreground`). Real stones lie between the lens and him, clear of his
  path. Made ground (anything named street, road, pavement, floor, deck, ice) is left clean; `"foreground": false`.
- **A set is dressed in heaps, not three props** (`FX.heap`): mounds of copies of scanned things, sharing meshes.
- **A liquid on the ground is a spill** (`FX.spill`), never a disc or a slab. Grow it by keying its x/y scale.

What still fails EMPTY after all that is usually the event itself (a white steam cloud is a smooth region): make the
burst smaller or thinner (`FX.billow(dense=)`), never raise the limit. trashgeyser is the story built this way with
no per-shot camera number; copy its `dump()` for how a place is dressed.

## What is underground is cut open; heat is a glow with a heart; a blast throws things (2026-12-21)

The stranger's look failed the landfill story twice for the same reasons: *"the inside of the hill is never shown"*,
*"smooth featureless blob ... no trash in it"*, *"Data stands calmly beside all of it in the same dirt yard"*.

- **`FX.cutaway(protos, rt, fh, f0, H, rise=True)`**: the ground cut open as a wall of buried scanned things behind
  him (or, without `rise`, a face dropping away at his feet). Wrap the set's own height function in its `zfn`.
  `P(r, z)` is a point on the face. A cold-open shot keeps his face low in the frame, so put the wall BEHIND him.
- **`FX.ember(..., normal="wall", yaw=yc)`**: heat or gas seen in a face or on the ground. It has a hot heart and no
  edge. Never an emissive flat shape (it reads as a coloured cutout).
- **`FX.fling(protos, origin, f0, f1)`**: what an eruption throws. A cloud alone is a smudge; give the blast a light
  colour against a dark set, and aim it into the frame.
- **`FX.membrane`**: a cover or liner that swells. **`FX.spill`**: a liquid on the ground.
- **He reacts**: `s.act([(t, "look", point), (t + 0.08, "alarmed")])` at the event, the whole-body emotion, not only
  `"face"`. Every shot needs him to travel or turn (BODY), so keep a walk-in from the side.
- **`s.far_clear = [(x, y, r)]`** keeps the director's far trees off the story's own far landmark;
  **`s.foreground = False`** for a shot with no ground in front of him.

## The event moves him: `"recoil"` (2026-12-22)

Every look and the preview judge of trashgeyser said the same thing of the blast: "Data stands rigid in profile and
hardly reacts while garbage rains around him ... give him a physical reaction". `s.act([(t, "recoil", (dx, dy))])`
knocks him back that far on his heels (lens frame: +x right, +y away), body alarmed and held to the cut, never
turning away from what hit him. His hands must be free first: `s.lever(o, t0, until=share)` lets go of the handle
(without `until` he holds it down to the end), and a haul or shove has to have ended. Arms-up is opt-in (a fifth
item, `(t, "recoil", (dx, dy), None, True)`): from the lever stance the raise brushed his coat for a frame. What
measured as a twitch on the way here: a walk (it turned him and whipped his head), the emote let go inside the shot,
and the arms at full pace.

Two things the second trashgeyser render taught (69, down from 74, 2026-12-23): a recoil of 0.4 m from a hero at
u=0.3 put him "against the left edge, partly cropped", so keep it to about 0.15 m unless the lens follows him; and a
cold open cut from a shot that does not SHOW the hook's words (the underground glow under "erupted like a volcano")
reads as a bait and switch. The cold open is the event the title names.

## The opening is its own shot: `cold_open_shot: 1` (2026-12-25)

A cold open cut from a later shot is footage the viewer sees twice. Both judges of trashgeyser said so: cut from the
ending, "the payoff shares the hook's shot"; cut from the middle, "the hook promises a volcano and shows a reused
underground glow". When the first line IS the event (most "why did X happen" stories), stage shot 1 so the event is
already happening on frame one (start the effect before the shot: `t0` below zero for a billow, a frame below 1 for
`FX.fling`) and set `"cold_open_shot": 1`. `opening.py` accepts it and `assemble.py` cuts nothing in. Keep 3 to 5 for a
story whose first line is quiet.

## A heap has a body (2026-12-25)

`FX.heap` builds the mound itself (packed earth to just under the skin, `core="mud"`) and lays the things on it. Without
it a tall heap of few things was a shell with daylight under it ("hangs in mid-air in an arch"). `core=None` when the
heap already sits on a hill made for it.

## Thawed or soaked ground is mud, not a pond: `FX.mire` (2026-12-26)

A stranger's look at a house sinking into meltwater said "the ground reads as a pond, so the house looks flooded,
not sinking into the ground". Water (`FX.water`) is for rivers, lakes and floods. Ground that has gone soft is
`FX.mire(centre, r, level)`: a sheet of the scanned mud itself, darker, lumpy and wet enough to shine. Lay it in a
hollow of the set's ground and key its `location.z` up so it wells up and spreads, or key a thing's z down through
it so the thing is swallowed. Name it in `caused()`: the thaw moves it, not a hand.
`FX.cutaway(..., bed=(lo, hi))` sets how deep the fill sits in the face; ice blocks at the default stood proud and
read as "chunks hanging in mid-air", `bed=(-0.34, -0.14)` beds them.

## The ground meets his feet (2026-12-27)

Data stands at height 0 wherever he goes, and a story's ground rolls, slumps and is cut. The judge said of three
renders "his feet hover above their shadow". `Shot.done()` now levels the story's own still ground under his whole
path (`_ground_feet`: flat within 0.32 m, easing back to the story's shape by 0.8 m) and logs `GROUNDED <shot>`.
A story needs nothing: give the ground whatever relief it wants. A keyed sheet (rising mud, water) is left alone,
so keep its level at or under 0 where he stands, or let it rise over his shoes on purpose.

## The lens can stand inside and look out: `s.through` (2026-12-27)

`hero()` frames every shot on Data's face, so a picture that is about what an OPENING shows of him could not be made
(three looks and three judges asked for "his knees past the kitchen window, seen from inside"). Now:
`s.room(..., window=(x0, x1), sill=(low, high), z=-0.68)` builds a room whose floor is below his ground (a sunk house, a
cellar) with the window where the story needs it, and `s.through(at, look, lens=40)` puts the lens at a world point
aimed at another; the director then leaves it alone (no balancing, stones or moves). Still call `hero()` and give him
his walk. Lessons from the first one (tiltinghouses shot 2): a lens ABOVE the window looking down shows only dirt (FLOOR
fails); put it at sill height looking level so the land and the neighbours show behind his legs, and let the window HEAD
crop him. A plastered wall reads as a blank card (EMPTY): use a plank texture, light it (lamp 150), stand scanned things
on the sill. Give the story's ground a `cut` that drops it under the room, or mud fills the kitchen.

## The video loops, and the opening shows who it is about (caaleb, 2026-12-27)

**The ending loops.** *"let's just start being one of those channels that does like and that's why at the end. So like
perfectly loop to the beginning"*, then *"maybe not always, that's why, but whatever fits the loop."* A story picked
from 2026-12-27 on (or with `"ending": "loop"`) has NO comment question: its last line is left open and runs straight
into line 1 as one sentence ("...and that is why" + "Wilson Twitchell's house is sinking"). `clock.looped` is the one
rule; `story_gate` refuses a last line ending on "?" and asks every cold reader `loops` (last line then line 1, read
aloud, one sentence or it fails); `story/assemble.py` ends the cut on the last word with no held frame and no fade.
Write line 1 and the last line TOGETHER. Stage the last shot so its final frame can cut to shot 1's first.

**The opening shows who the first line names.** *"who the fuck is this Wendell Twitchell? ... show him, or our version
of him, whatever, right away ... This is Wendell Twitchell, and his house is sinking ... maybe even show his house
behind him sinking right away ... Add some ethos"*, and *"I don't want you to we're always going to open with a
person's face. No, it's just, like, the concept."* When line 1 names a person, they are IN the first frame, close,
looking at us, with the event already happening behind them, and the line introduces them ("This is ..., and ...").
`s.person(name, at, yaw, skin=, coat=, size=)` is that person: a second character of Data's own kind, who takes
`look_at`, `perform`, `walk_to`, `turn_to`. For the close version put the lens on them with `s.through` and let Data do
the event behind. When line 1 names a place or a thing, the same idea holds with no person: that thing fills the
first frame, doing what the line says. It is a concept, not a rule to open on a face.

## The subject is the star, and the lens cuts every two seconds (caaleb, 2026-12-28)

caaleb sent a 3D military explainer reel (2.8M plays in ten hours) and said "Why can't our stuff look like this".
What it does that ours did not: the thing the story is about is large and moving in nearly every frame with no host
beside it; the world is only sky, far land and one or two excellent models, seen from the air, so nothing cheap is
ever near the lens; about forty set-ups in 89 seconds, one a phrase; diagram set-ups (a lineup for scale, the thing
seen through); a short yellow label naming what is on screen and captions with the key word yellow; a last line
that runs into the first. `stories/kilauea` is the first story made that way. The parts:

- `s.cuts([(share, at, look, dict(lens=, fstop=, to=, look_to=)), ...])` (director): several lens set-ups inside one
  shot, each drifting from `at` to `to`. One shot is still one spoken line. A line gets two or three set-ups: the
  subject from far, the diagram, and Data where he watches from. Pass `fstop=22` on a set-up close on Data, or the
  land behind him blurs into one flat region and EMPTY fails.
- The frame checks still hold in every set-up. A sky with nothing in it is bare: put the subject's plume, the crater
  wall or cloud in the top of the frame (`s.sky("evening", strength=0.34)` has cloud; "blue_hour" is one smooth
  sheet). An overhead set-up is all ground, so it is at most a third of its shot.
- A story builds its own far land when the director's tree hills are wrong for the place:
  `FX.far_land(..., name="far land ...")` (any object named "far land" stops the director adding its own).
- `FX.lava_fountain(until=seconds)`: a fountain that cuts out throws nothing after it; what is in the air lands.
- A diagram stands IN the world: the ground cut open with the chamber and pipe (`section()` in the story), three
  statues stacked beside the fountain for scale, a bottle as tall as the slice. Scanned models at any size:
  `s.real(kind, height=metres / D.U)`.
- script.json `labels`: one list a line of `[from, to, "text"]` (shares of the line's window), drawn yellow at the
  top; none on line 1, where the hook title is. `keys`: one list a line of the words to turn yellow in the captions.
- Data still walks into every shot (BODY), and he never stands inside a fountain's or a plume's volume (CLIPPING
  measures the gas box: keep a vent `w + 0.54 h` clear of him).

### What the first outside look of a reel-format story taught (kilauea, 2026-12-29)

- **The kit's keys are in SECONDS, the director's are shares.** `FX.lava_fountain(keys=)`, `FX.steam(keys=)` take
  seconds; `s.glow`, `s.cuts`, `s.act` take shares of the shot. A story that writes shares into the kit gets a
  fountain that dies half a second in (kilauea's `KS(s, keys)` converts).
- **A fountain's keys only THIN it.** To make it stand taller or drop like a tap, key its jet's z scale and its
  location together (kilauea's `fountain(surge=)`); `lava_fountain(core=(0.05, 0.2))` breaks the white mass at the
  vent into strands when it is seen from far off beside something for scale (the default read as "a glowing cup").
- **Steam and smoke count as a smooth, bare region.** Filling an empty sky with more plumes makes EMPTY worse; turn
  the lens onto textured ground or rock instead.
- **Data in front, the event behind him, across the picture**: he is 0.56 m tall and the subject is tens of metres;
  the only set-up that shows both is the lens a couple of metres from him with the thing far behind. Work out the
  angle to him and to the thing from the lens (a 28 mm lens sees about 20 degrees each side in 9:16).
- **A thing he carries while he walks in fails ANATOMY** (the hand point is taken from a body mid-turn). Six tries
  at a hand-held bottle failed; `s.lean` on a thing that stands (a bottle taller than he is) passed first time.
- The look wants the line's own picture ("like a tap", "shaken bottle", "drains", "fills back up") SEEN, and Data
  doing something in it; a lake that scales down is "a plate shrinking", a funnel pit it sinks and turns in drains.
