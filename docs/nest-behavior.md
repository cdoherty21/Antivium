# Why colonies no longer repeat a floor plan

ANTIVIUM is a 2D, real-time display model inspired by several ant species, not a species reconstruction. New colonies have a saved seed. Workers excavate only reachable faces and make connected tunnels by digging one segment at a time. Soft soil varies across space, and branch direction, chamber spacing, profiles, and sizes vary across seeds. The next dig uses recent activity, soil and available space, travel distance, and colony needs instead of a fixed sequence of tiers. The first shaft leads to a wider shallow nest: fresh soil on the flanks tends to win before deeper exploratory branches. Existing excavation and the Home camera are unchanged.

## Research behind the design

- [Tschinkel, Florida harvester ant nest architecture](https://pmc.ncbi.nlm.nih.gov/articles/PMC528881/): excavation and casting reveal sloping shafts and flatter chambers with size and spacing that vary by depth. Larger nests can have looping chambers. ANTIVIUM borrows the overall forms, not the exact species geometry.
- [Monaenkova et al., collective subsurface excavation](https://pubmed.ncbi.nlm.nih.gov/25954041/): fire-ant nest construction is influenced by local interactions and substrate mechanics. ANTIVIUM approximates varied soil and reinforced dig fronts; it does not simulate actual sand mechanics or claim that one moisture level works for all species.
- [Pielström & Roces, sequential soil transport](https://pmc.ncbi.nlm.nih.gov/articles/PMC3574050/): studied how excavated soil transfer and clustered deposits influenced where leaf-cutting ants dug. ANTIVIUM simplifies this into coordinated hauling and recent activity along a tunnel, not a simulated pheromone field.


## The slow-burn clock

- The clock advances while the colony is open and running. A hidden, paused, or closed tab does not simulate unseen time. No fast-forward control is exposed.
- A work unit is a 65–135 second scoop cycle plus slower loaded travel and short breaks. Several pellets must be taken away before a visible tunnel segment or room opens. These are display tuning values informed by observations, not measurements of a particular harvester colony. Workers independently pause, inspect tunnels, collect seeds, and carry brood.
- The model uses 1.5, 1.7, and 1.3 days of development for egg, larva, and pupa at 24 °C. Real Pogonomyrmex brood takes several weeks; this is deliberately compressed so a colony grows up in about a month on a desk. Harvester-ant founding experiments followed brood over weeks ([Anderson et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC1569181/)). Live worker count is capped for the desk display.
- Colony geometry, ongoing work, and the simulation clock continue from the existing browser save. A pre-update job finishes its next scoop on the new clock rather than completing instantly.

## Biology

All rates below are display-tuning assumptions chosen to behave plausibly at desk pace; they are not measurements of one species. They live in `dist/biology.js`.

- **Foraging trips.** Up to 8–20% of workers (more with a strong entrance trail) leave by day, walk off-screen for 8–35 minutes and return with a seed (54%), insect bit (16%), plant matter (12%) or nothing (18%). Insect bits are fed directly to the larvae. When pantries are full, the haul is eaten instead of stored.
- **Food.** Each worker eats 0.4 seed units a day, the queen 1, and each larva about 0.09. Workers keep about three days of food in their crops and top up from the fullest pantry. Before any pantry holds seeds, they eat seeds where they lie. A seed lands near the entrance every 30–70 minutes. Feed adds more.
- **Foraging and trails.** Foragers go out by day (06:30–20:00 on this device's clock), or at any hour when the colony is hungry. Returning foragers mark the tunnels with a trail that halves every 15 minutes. A strong trail at the entrance lets up to four foragers work at once, and workers move up to 12% faster on marked tunnels. Haulers leave a faint trail too. Trails show as dotted lines.
- **Starvation.** When crops and stores are empty, larvae stop developing, the queen stops laying, and about a quarter of the workforce dies per day, oldest first. The queen is not killed by hunger in this model.
- **Ageing and undertaking.** Each worker lives 150–260 days of running time. Founding workers start part-way through life. A body stays where the worker fell until a nestmate carries it up to a refuse pile on the surface, away from the entrance. Bodies on the pile disappear after five days.
- **Temperature.** Room air swings ±2.5 °C around 21 °C, coolest before dawn and warmest at 15:00 on this device's clock. Soil damps and delays that swing with depth. The heat mat adds up to 6 °C, most at the base. Brood development scales with nursery temperature (Q10 ≈ 2.2, relative to 24 °C). It stalls below 12 °C and falls off above 32 °C. Workers slow down when cool.
- **A colony with no workers.** The queen tends her own eggs, as a founding queen does, so a collapsed colony can recover.
- Not modeled: predation, disease, castes, the queen's own ageing, and outdoor seasons (the habitat is treated as an indoor formicarium).
