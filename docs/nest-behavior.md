# Why colonies no longer repeat a floor plan

ANTIVIUM is a 2D, real-time display model inspired by several ant species, not a species reconstruction. New colonies have a saved seed. Workers excavate only reachable faces and make connected tunnels by digging one segment at a time. Soft soil varies across space, and branch direction, chamber spacing, profiles, and sizes vary across seeds. The next dig uses recent activity, soil and available space, travel distance, and colony needs instead of a fixed sequence of tiers. The first shaft leads to a wider shallow nest: fresh soil on the flanks tends to win before deeper exploratory branches.

## One fixed map

The farm is a fixed map (808 × 473 world units, the device's 606 × 355 view at zoom 0.75), and the default view always shows all of it. Tunnels and rooms can never leave the map, so the camera never zooms out; in the browser you can still look closer with + and go back with Whole farm. From the fourth dig on, a quarter of the candidate branches start from anywhere in the nest and head toward a random point of soil, and every candidate scores higher the more free soil surrounds its end. The nest therefore fills the whole frame evenly, in about four weeks, instead of running out in a few long branches. When no branch fits, the colony rests and looks again an hour later; workers keep hauling, foraging and roaming all of its rooms. Workers are drawn 1.5× life size so they stay readable with the whole farm on screen.

## Research behind the design

- [Tschinkel, Florida harvester ant nest architecture](https://pmc.ncbi.nlm.nih.gov/articles/PMC528881/): excavation and casting reveal sloping shafts and flatter chambers with size and spacing that vary by depth. Larger nests can have looping chambers. ANTIVIUM borrows the overall forms, not the exact species geometry.
- [Monaenkova et al., collective subsurface excavation](https://pubmed.ncbi.nlm.nih.gov/25954041/): fire-ant nest construction is influenced by local interactions and substrate mechanics. ANTIVIUM approximates varied soil and reinforced dig fronts; it does not simulate actual sand mechanics or claim that one moisture level works for all species.
- [Pielström & Roces, sequential soil transport](https://pmc.ncbi.nlm.nih.gov/articles/PMC3574050/): studied how excavated soil transfer and clustered deposits influenced where leaf-cutting ants dug. ANTIVIUM simplifies this into coordinated hauling and recent activity along a tunnel, not a simulated pheromone field.


## The slow-burn clock

- The clock advances while the colony is open and running. A hidden, paused, or closed tab does not simulate unseen time. No fast-forward control is exposed.
- A work unit is a 65–135 second scoop cycle plus slower loaded travel and short breaks. Several pellets (3.5 times the original count, so the fixed map fills over about four weeks) must be taken away before a visible tunnel segment or room opens. These are display tuning values informed by observations, not measurements of a particular harvester colony. Workers independently pause, inspect tunnels, collect seeds, and carry brood.
- The model uses 2, 3, and 3 active days for egg, larva, and pupa. This 8-day curve is deliberately much faster than real ants (a month or more) so the colony visibly grows on a desk; it is a display choice, not a species- or temperature-specific value. Harvester-ant founding experiments followed brood over weeks ([Anderson et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC1569181/)). Predation, nutrition, death, chemical signaling and temperature-dependent development are not yet modeled. Live worker count is capped for the desk display.
- Colony geometry, ongoing work, and the simulation clock continue from the existing browser save. A pre-update job finishes its next scoop on the new clock rather than completing instantly.
