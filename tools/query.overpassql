[out:json][timeout:180];
(
  nwr["natural"="beach"](51.20,-3.12,51.40,-2.90);
  nwr["natural"="sand"](51.20,-3.12,51.40,-2.90);
  nwr["natural"="wetland"]["wetland"="tidalflat"](51.20,-3.12,51.40,-2.90);
)->.shore;
(
  .shore;
  way["man_made"="pier"](51.20,-3.12,51.40,-2.90);
  way["man_made"="groyne"](51.20,-3.12,51.40,-2.90);
  way["highway"]["name"~"Maddocks Slade|Esplanade|Marine Parade|Royal Parade|Beach Road|Uphill Road North|Knightstone|Kewstoke Road"](51.20,-3.12,51.40,-2.90);
  nwr["name"~"Royal Sands|Knightstone|Yacht|Sailing|Lighthouse|Marine Lake|Pavilion|Jetty|Grand Pier|Birnbeck|Slipway|Sand Point|Brean Down",i](51.20,-3.12,51.40,-2.90);
  way["natural"="coastline"](51.20,-3.12,51.40,-2.90);
  nwr["leisure"="slipway"](51.20,-3.12,51.40,-2.90);
  // promenades, seafront paths and steps down to the beach
  way["highway"~"^(footway|pedestrian|path|cycleway|steps)$"](around.shore:150)(51.20,-3.12,51.40,-2.90);
  way["highway"]["footway"="sidewalk"](around.shore:150)(51.20,-3.12,51.40,-2.90);
  // getting there: car parks and bus stops near the beaches
  nwr["amenity"="parking"](around.shore:800)(51.20,-3.12,51.40,-2.90);
  node["highway"="bus_stop"](around.shore:800)(51.20,-3.12,51.40,-2.90);
  // service ways and tracks out across the sand, such as Burnham's jetty
  way["highway"~"^(service|track)$"](around.shore:10)(51.20,-3.12,51.40,-2.90);
  // access points onto the sand
  node["highway"="steps"](around.shore:80)(51.20,-3.12,51.40,-2.90);
  node["barrier"~"^(gate|entrance)$"](around.shore:40)(51.20,-3.12,51.40,-2.90);
);
out geom;
// names of the sea and bays, for water labels (centre points only, the shapes are huge)
(
  nwr["natural"~"^(bay|strait)$"]["name"](51.10,-3.40,51.52,-2.60);
  nwr["place"~"^(sea|ocean)$"]["name"](51.10,-3.40,51.52,-2.60);
);
out center tags;
