# Why colonies no longer repeat a floor plan

ANTIVIUM is a 2D, sped-up simulation, not a species reconstruction. New colonies have a saved seed. Workers excavate only reachable faces and make connected tunnels by digging one segment at a time. Soft soil varies across space, and branch direction, chamber spacing, profiles, and sizes vary across seeds. The next dig uses recent activity, soil and available space, travel distance, and colony needs instead of a fixed sequence of tiers. Workers still clear the spoil. The queen and existing Home camera are unchanged.

## Research behind the design

- [Tschinkel, Florida harvester ant nest architecture](https://pmc.ncbi.nlm.nih.gov/articles/PMC528881/): excavation and casting reveal sloping shafts and flatter chambers with size and spacing that vary by depth. Larger nests can have looping chambers. ANTIVIUM borrows the overall forms, not the exact species geometry.
- [Monaenkova et al., collective subsurface excavation](https://pubmed.ncbi.nlm.nih.gov/25954041/): fire-ant nest construction is influenced by local interactions and substrate mechanics. ANTIVIUM approximates varied soil and reinforced dig fronts; it does not simulate actual sand mechanics or claim that one moisture level works for all species.
- [Pielström & Roces, sequential soil transport](https://pmc.ncbi.nlm.nih.gov/articles/PMC3574050/): studied how excavated soil transfer and clustered deposits influenced where leaf-cutting ants dug. ANTIVIUM simplifies this into coordinated hauling and recent activity along a tunnel, not a simulated pheromone field.
