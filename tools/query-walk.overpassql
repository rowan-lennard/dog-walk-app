[out:json][timeout:240];
// Walkers' layers near the Somerset coast (see tools/build_walk.py). Same area as the base map.
(
  nwr["natural"="beach"](51.10,-3.40,51.52,-2.60);
  nwr["natural"="sand"](51.10,-3.40,51.52,-2.60);
)->.shore;
// the coast path (England Coast Path / South West Coast Path), as route relations
rel["route"~"^(hiking|foot)$"]["name"~"Coast Path",i](51.10,-3.40,51.52,-2.60)->.cp;
.cp out body;
way(r.cp);
out geom;
// public rights of way within 1 km of a beach
way["highway"~"^(footway|path|bridleway|track|cycleway|steps)$"]["designation"~"^(public_footpath|public_bridleway|restricted_byway|byway_open_to_all_traffic)$"](around.shore:1000)(51.10,-3.40,51.52,-2.60);
out geom tags;
// stiles
node["barrier"="stile"](around.shore:1000)(51.10,-3.40,51.52,-2.60);
out;
// dunes and nature reserves
nwr["natural"="dune"](51.10,-3.40,51.52,-2.60);
nwr["leisure"="nature_reserve"](around.shore:1000)(51.10,-3.40,51.52,-2.60);
out geom tags;
