# Why colonies no longer repeat a floor plan

ANTIVIUM is a 2D, real-time display model inspired by several ant species, not a species reconstruction. New colonies have a saved seed. Workers excavate only reachable faces and make connected tunnels by digging one segment at a time. Soft soil varies across space, and branch direction, chamber spacing, profiles, and sizes vary across seeds. The next dig uses recent activity, soil and available space, travel distance, and colony needs instead of a fixed sequence of tiers. The first shaft leads to a wider shallow nest: fresh soil on the flanks tends to win before deeper exploratory branches.

## One fixed map

The farm is a fixed map (808 × 473 world units, the device's 606 × 355 view at zoom 0.75), and the default view always shows all of it. Tunnels and rooms can never leave the map, so the camera never zooms out; in the browser you can still look closer with + and go back with Whole farm. From the fourth dig on, a quarter of the candidate branches start from anywhere in the nest and head toward a random point of soil, and every candidate scores higher the more free soil surrounds its end. The nest therefore fills the whole frame evenly, in about four weeks, instead of running out in a few long branches. When no branch fits any more (from about day 17–19), the colony renews itself: up to four workers at a time carry soil from the mound down to an old dead end, its walls close in load by load, the empty tunnel behind it is filled back to the nearest room or fork, and a new branch is dug wherever it now fits. That keeps about five new digs a day going for as long as the farm lives, with the map staying full. The nursery is never closed, a branch only shuts once no worker is in it or on the way through, and seeds stored in a closed pantry are lost. The queen has her own drawing, over twice a worker's length with a banded abdomen and a white rim, and a nursery at least 60 units wide, so she is easy to pick out. A day counter (day 1 is the first 24 hours) stays in the top right.

## Research behind the design

- [Tschinkel, Florida harvester ant nest architecture](https://pmc.ncbi.nlm.nih.gov/articles/PMC528881/): excavation and casting reveal sloping shafts and flatter chambers with size and spacing that vary by depth. Larger nests can have looping chambers. ANTIVIUM borrows the overall forms, not the exact species geometry.
- [Monaenkova et al., collective subsurface excavation](https://pubmed.ncbi.nlm.nih.gov/25954041/): fire-ant nest construction is influenced by local interactions and substrate mechanics. ANTIVIUM approximates varied soil and reinforced dig fronts; it does not simulate actual sand mechanics or claim that one moisture level works for all species.
- [Pielström & Roces, sequential soil transport](https://pmc.ncbi.nlm.nih.gov/articles/PMC3574050/): studied how excavated soil transfer and clustered deposits influenced where leaf-cutting ants dug. ANTIVIUM simplifies this into coordinated hauling and recent activity along a tunnel, not a simulated pheromone field.


## The opening, the mound and the heaps

- A new colony starts spread out along the surface. Two workers fit below at first (one digs while the other carries), then one more for every three segments dug. The rest pace the surface and come back for a turn, and a digger that has carried its load up hands its turn on. A colony of six all works below after roughly half a day. The queen strolls to one side until her nursery is dug.
- The mound over the entrance is a dome whose size follows the soil dug out. It stops growing at 92 units wide and about 17 high, around day 23, so it never dominates the view. Real spoil would make a far larger pile; this is a display choice.
- Seeds, brood and soil settle in loose, uneven heaps. Foragers collect from the seed heap beside the mound.

## The slow-burn clock

- The clock advances while the colony is open and running. A hidden, paused, or closed tab does not simulate unseen time. No fast-forward control is exposed.
- A work unit is a 65–135 second scoop cycle plus slower loaded travel and short breaks. Several pellets (3.5 times the original count, so the fixed map fills over about four weeks) must be taken away before a visible tunnel segment or room opens. These are display tuning values informed by observations, not measurements of a particular harvester colony. Workers independently pause, inspect tunnels, collect seeds, and carry brood.
- The model uses 2, 3, and 3 active days for egg, larva, and pupa. This 8-day curve is deliberately much faster than real ants (a month or more) so the colony visibly grows on a desk; it is a display choice, not a species- or temperature-specific value. Harvester-ant founding experiments followed brood over weeks ([Anderson et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC1569181/)). Predation, nutrition, death, chemical signaling and temperature-dependent development are not yet modeled. Live worker count is capped for the desk display.
- Colony geometry, ongoing work, and the simulation clock continue from the existing browser save. A pre-update job finishes its next scoop on the new clock rather than completing instantly.
