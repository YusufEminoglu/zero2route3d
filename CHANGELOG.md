# Changelog

## [1.3.0] - 2026-12-24

Results change: compute a study again before comparing it with one made by an earlier version.

### Fixed

- Travel time of car, van, truck and paramedic routes respects the posted speed limit of the network, also in
  Pareto and alternative routes (1 km with a 30 km/h limit: 120 s instead of 60 s on a secondary arterial).
- Isochrones: a street cut by the time limit is reached from both of its ends; the part entered from the end
  that was reached second was missing. Areas can grow.
- MCDA friction surface: the slope criterion is the slope of the elevation model in percent. It was the elevation
  itself, so a flat plateau got the highest friction. A DEM with the same slope everywhere is refused with a
  message. Cells without data, undeclared NaN included, stay empty; beside them and along the edge the slope is
  taken to the one neighbour that has a height. The run can be cancelled during the slope step.
- Shade estimate from street orientation: the angle between street and sun runs from 0 to 90 degrees and back;
  a street 100 degrees from the sun counted as 10.
- Accessibility scorecard: the Palma ratio is read off the Lorenz curve and has no value when the bottom 40 %
  reach nothing (it was 1.00). A zone with population 0 and a facility with capacity 0 count as 0, not as 1.
- Accessibility scorecard: a population or capacity of NaN is refused with the feature and field named, like an
  empty value; it set every score to 0.
- Cue sheet and the moving marker on the map: directions use ground bearings, so they are no longer distorted
  away from the equator (at 60 N a left turn of 61 degrees was given as 42).
- QGIS 4: the moving marker follows the route; the sip module was not found there, so it stayed at the start.
- Evacuation: the straight way between a point and the streets is measured and reported. A muster point more than
  100 m from the streets of its route is used only when no other can be reached, and the result then carries a
  warning, because a river or a railway may lie between; it used to be drawn across without a word.
- One-way field of a network layer: the Geofabrik codes F (with the line), T (against it) and B (both ways) and
  decimal values (1.0, -1.0) are read; these streets were taken as two-way.
- Geofabrik layers: the field `fclass` is read as the road class; every street counted as residential.
- Downloaded OSM road layer: `oneway=-1` is kept as one-way against the drawing direction (it was two-way).
- Downloaded layers no longer lose features without a word. One value that could not be stored (for example an absurd
  `building:levels` tag) removed that building and all after it. Every feature is now written, only the refused value
  is left empty, and a message names the field. The outputs of the processing tools are checked in the same way,
  "Save to GeoPackage" included, and a tool stops with an error when its destination does not take the features.
- Downloaded layers and route points that were saved as a GeoPackage are filled correctly when used again.
- OpenStreetMap buildings mapped as multipolygon relations are read (courtyards are filled); they were skipped.

### Added

- Evacuation layer: fields `off_net_m` (metres off the streets, the longer of the two ends) and `warning`.

### Outputs whose values or meaning change

- Duration and mean speed of motor vehicle routes, and the arrival times derived from them.
- Isochrone areas and reached streets.
- MCDA friction raster: every cell when a DEM is used (slope instead of elevation).
- Shade shares of routes estimated from street orientation; turn angles and directions of the cue sheet.
- Accessibility scores and Gini when a zone or facility has 0; `palma_ratio` in all cases, and it can be empty.
- Evacuation: the chosen muster point can differ. Routes on layers with F, T or decimal one-way codes,
  on Geofabrik layers with `fclass` and on downloaded streets with `oneway=-1` can differ.

## [1.2.3] - 2026-11-13

- Source code and issue tracker links (repository, tracker) now point to the public GitLab repository: https://gitlab.com/geophilo1/zero2route3d

## [1.2.2] - 2026-11-04

- Qt6/QGIS 4 compatibility: enum references use fully scoped names (QGIS Hub Qt6 check clean); works unchanged on QGIS 3.28+; no behaviour change.

## [1.2.1] - 2026-10-27

- Hub listing text rewritten; author Geophilo; university affiliation removed; documentation links use the standard geophilo.com pages (manual.html, guide/); manual HTML no longer ships in the plugin package.

All notable changes to **02Route 3D** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-10-20

### Added
- **Web 3D Studio HUD enhancements**: live turn-by-turn navigation cue banner (`#liveCueBanner`), 3D route ribbon vertex coloring toggle (`Profile` / `Slope` / `Speed`), dynamic terrain cross-section slicer height slider (`#slicerHeight`) computed from real scene bounds, OSM park polygon meshes (`buildParks`), playback loop toggle (`#btnLoop`), and `0.5x` / `10x` speed controls.
- **Native QGIS 3D Scene setup (`apply_native_3d_route_scene`)**: 1-click button in Quick Mode and Advanced Lab that configures native `qgis._3d` renderers on route ribbons, 3D buildings, tree crowns, and Point A/B pins for QGIS's built-in 3D Map View.
- **QGIS Studio Dock upgrades**: clicking a row in the Cue Sheet seeks the animation to that navigation step; the OD Matrix tab supports multi-point Origin/Destination vector layers, CSV export, and OD Desire Lines layer creation; the Profiles tab displays a 15-profile reference table with double-click editing and default reset; OSM Parks & Green Areas polygons are loaded and styled in QGIS.

### Changed
- **Standalone offline HTML bundler** now embeds the full Web 3D Studio HUD and controls.
- **KinematicAvatarRig** now receives live route slope angle (with body pitch) and night-time state (`headlight` activation) during playback and scrubbing.

### Removed
- Removed unused helper functions (`category_of`, `tools_by_category`, `geometry_to_wgs84`, `has_real_z`, `get_closest_route_elevation`) and unused avatar properties.

## [1.1.0] - 2026-10-14

### Changed
- **The sixteen analysis tools moved from the Processing Toolbox into the dock.**
  A new **🧰 Tools** tab lists them in four groups (Routing, Accessibility,
  Network and data, Reports and export). A tool's form is built from QGIS's own
  parameter widgets (canvas point picker, layer and field combos, output
  destinations); it runs as a cancellable background task with progress and a
  log, adds its result layers to the project (with the same symbology and
  field aliases as before) and offers an Open button for HTML and DXF files.
- The Tools tab is pre-filled from the dock: Point A and B, DEM, LST and green
  rasters, road network, building layer, the last route layer and the selected
  mobility profile. **Use dock inputs** re-applies them.
- The `processing/` package is now `analysis/`; its `provider.py` is replaced by
  `analysis/catalog.py` (tool list and groups).

### Removed
- The Processing provider. `hasProcessingProvider` is now `no`; the tools are no
  longer reachable from the Processing Toolbox, the Graphical Modeler, the batch
  dialog or `processing.run("zero2route3d:...")`.

### Changed (earlier, unreleased)
- `web/js/app3d.js` (about 2,400 lines) is split by topic: the class keeps
  construction, route loading, playback and the render loop (about 520
  lines), and its other methods live in `lighting.js`, `controls.js`,
  `route_layers.js`, `terrain.js`, `basemap.js`, `scene_builders.js`,
  `capture.js` and `charts.js`, mixed into the class prototype. Behaviour is
  unchanged: the pixel baselines match exactly. A unit test fails if two
  modules define the same method (the mixin would silently keep one).

## [1.0.0] - 2026-10-10

Roadmap phase 6: engineering and honesty (see docs/ROADMAP.md).

### Added
- CI matrix on the official QGIS images: 3.28 (the minimum version), 3.44 LTR
  and 4.2 (Qt6), besides Ubuntu's 3.34. Each runs the plugin smoke suite, the
  Processing algorithm suite and `tests/check_qgis_api.py`, which resolves
  every QGIS / Qt class member the plugin names against the running QGIS.
- Tests for download failures (Overpass HTTP 429, invalid or non-object JSON,
  falling back to the second mirror; Open-Elevation HTTP errors, incomplete
  or non-finite answers, a later batch failing after good ones), cancelling
  an OD matrix, routing on a Web Mercator network with Mercator points, and
  the MCDA friction surface on a real GeoTIFF.
- Sun and shadows in the 3D viewer: date and solar-time controls (and a
  `?sun=day,hour` link parameter) place the sun for the route's latitude with
  the same formula as the shade analysis; building and tree shadows follow
  it, the shadow map covers the route corridor, and below the horizon the
  sun light switches off and the sky darkens.
- Viewer tooling: `package.json` with ESLint, a JSDoc type check, node:test
  unit tests (sun position checked against the Python analysis, tile and
  terrain-grid math, chart ticks, route ribbons), headless-Chromium smoke
  checks and pixel-baseline visual regression; all run in CI.
- A test that fails when the documentation repeats a retracted claim.

### Changed
- The viewer is split into modules (`geo.js`, `solar.js`,
  `scene_geometry.js`, `chart_math.js`, `live_sync.js`). The offline HTML
  export now follows `app3d.js`'s imports to bundle them, and refuses two
  modules declaring the same top-level name.
- Documentation: the elevation download is the free Open-Elevation API
  (SRTM-based, sampled about 30 m apart; never Copernicus); the viewer opens
  in the browser (not embedded in QGIS) and has no custom GLSL shaders; the
  Pareto heat objective needs a land surface temperature raster; the shade
  analysis description matches the building-shadow method; the script
  example in the manual uses real parameter values.

### Fixed
- The MCDA friction surface crashed on QGIS 3.28 to 3.38: it used
  `Qgis.RasterBandStatistic`, which arrived in QGIS 3.40.
- The approximate terrain (no DEM) fitted its regional slope plane around
  the bounding-box centre while solving it as if centred on the point mean,
  which tilted it.

## [0.9.0] - 2026-10-10

Roadmap phase 5: analysis depth (see docs/ROADMAP.md).

### Added
- `zero2route3d:transit_route_gtfs`, a sixteenth Processing algorithm:
  earliest-arrival public transport + walking journeys from a GTFS feed
  (`core/transit_raptor.py`: GTFS reader with calendar/calendar_dates,
  wheelchair filters and transfers, and the RAPTOR algorithm). Walking legs
  are routed on the 3D street network with the chosen walking profile.
- Turn costs (`core/turn_costs.py`): junction delays per profile (left turns
  across traffic, sharp turns, U-turns; trucks cannot take hairpins; bends of
  a road between junctions cost nothing). The search runs over (node,
  previous node) states for these profiles; the delay is added to the travel
  time and reported (`turn_delay_s`, `turn_s`). Drive-on-left option.
- Time of day (`departure_hour`, `day_of_year`): after dark, walkers and
  cyclists avoid unlit streets and walkers main roads without sidewalks;
  the heat (LST) weight follows the sun's strength.
- Building shadows (`core/building_shadow.py`): sun-ray tests against
  footprints and heights every 5 m along a route. The solar exposure
  algorithm takes a building layer, a height field and the day of the year,
  and reports which method it used.

### Changed
- Isochrones are the land within a corridor (default 50 m, a new parameter)
  of every street reachable in time, including the reachable part of
  streets the cutoff cuts, built with QGIS buffers in a local metric
  projection, with an `area_ha` field. The old convex hull of the reached
  nodes covered blocks, rivers and rail lines.
- Pareto routes prune labels with a lower bound for every objective (time,
  climb, energy), not only the cost so far (NAMOA*). Frontiers are unchanged.

### Fixed
- Two points beside the same long street segment snapped to the same node
  and the route failed; the trip between them is now the direct link (this
  broke short walks to nearby bus stops).

## [0.8.0] - 2026-10-10

Roadmap phase 4: the 3D viewer (see docs/ROADMAP.md).

### Added
- Real terrain. QGIS samples the selected DEM on a grid (about 10 m, at most
  160 x 160) around the routes, in the background route task, and sends it
  with the routes (`core/terrain_grid.py`). The viewer builds its terrain
  from it; buildings and trees stand on the ground under them. Without a DEM
  the viewer keeps its route-fitted surface and labels it approximate.
- Elevation chart with distance (km) and elevation (m) axes, the area
  coloured by slope class. Hovering, clicking or arrow keys move the walker
  in 3D; playback moves the chart cursor.
- Comparison table of all computed profiles (distance, time, climb, max
  slope, with differences to the selected one); other profiles are drawn as
  2.4 m coloured ribbons instead of one-pixel lines.
- Live link by server-sent events (`/events` on the local server): the
  viewer fetches the route only when QGIS writes a new one. Unreadable route
  files, HTTP errors and a lost link are shown in a status banner.
- Keyboard control (Space, arrows, Shift+arrows, Home/End, R), visible focus
  rings, `prefers-reduced-motion`, labels for the canvas, play button,
  slider and chart.
- Snapshots at 2x (Shift-click 4x) and videos with a caption (profile,
  totals, position) and the basemap credit. Video uses the first supported
  of VP9, VP8, WebM, H.264 MP4 (Safari).

### Changed
- On-demand rendering: frames are drawn only on camera moves, playback,
  loaded tiles and UI changes (idle GPU about zero; the old loop drew every
  frame). Trees are InstancedMeshes and buildings are merged per material:
  91 draw calls instead of 169 in the test scene.
- Playback and the chart work by distance along the route, so the walker
  moves at a steady speed regardless of vertical exaggeration.
- Basemap tiles are drawn in latitude strips (Web Mercator rows are not
  evenly spaced), uploaded in batches instead of re-uploading a 4096 px
  texture per tile, with a DEM hillshade when no tile loads.
- Corridor buildings and trees are sent once per payload instead of once per
  profile.

### Fixed
- Route ribbons were tubes squashed with `scale(1, 0.12, 1)`, which also
  squashed the route's heights: on hills the route sank under the terrain.
- Route ends took 0 m when no DEM covered them, so with 3D network heights
  the link to the first node read as slopes of several hundred percent.
- Profile values (`elevation_profile`, one per ~6 m) were read by route
  vertex index, so the chart and readouts showed values from the wrong places.
- Changing the vertical exaggeration rebuilt the meshes but not the route
  points.
- The capture buttons were hidden behind the bottom panel on screens under
  about 950 px tall; side panels now stop above it.

## [0.7.0] - 2026-10-10

Roadmap phase 3: speed (see docs/ROADMAP.md). Measured with
`python -m zero2route3d.tests.benchmark_routing` on synthetic street grids:

| | 0.6.0 | 0.7.0 |
|---|---|---|
| 10k edges, one route | 0.17 s | 0.10 s |
| 10k edges, 10 x 10 OD matrix | 6.1 s | 0.5 s |
| 10k edges, 50 x 50 OD matrix | ~150 s (est.) | 6.9 s |
| 100k edges, graph build | 4.9 s | 3.9 s |
| 100k edges, one route | 1.6 s | 1.0-1.2 s |

### Changed
- OD matrix: one one-to-many search per origin instead of one A* per pair;
  pairs read their paths from that search, with totals-only statistics.
  Results are identical to routing each pair on its own (tested).
- Built graphs are cached by network content and raster stack (one graph;
  cleared on plugin unload). Edge costs, access decisions and raster values
  are evaluated once per edge, profile and weight set, and reused.
- A* uses a per-graph cost floor (road classes actually present; the 0.6
  thermal floor only when a greenery raster can lower the cost) and a
  trigonometry-free planar distance that never exceeds the great-circle
  distance, so it stays exact while expanding fewer nodes.
- Snapping searches nearby buckets once per point and keeps the nearest node
  of every component, widening from 64 m to the snap limit. The old code ran
  one search per component and fell back to a full scan.
- Raster sampling builds the WGS84-to-layer transform once per layer instead
  of once per sample, and returns at once when a raster is not set.
- Route statistics reuse the densifier's step lengths; densification records
  each point's real source segment (the old nearest-vertex guess assigned the
  second half of every segment to the next one).
- Pareto routes store paths as parent pointers.
- Faster great-circle distance (same results to machine precision).

### Fixed
- Snapping missed nodes at high latitudes: hash buckets shrink east-west, and
  the search span ignored that (at 69 degrees N a node 900 m east was not
  found with a 1,000 m snap radius).
- Nodes with a height from the network's own 3D vertices no longer trigger a
  DEM sample that was then discarded.
- metadata.txt: no bare percent sign in the changelog (the QGIS Hub rejected
  0.6.0 at first because it parses the file with interpolation).

### Added
- `tests/benchmark_routing.py`: deterministic 1k/10k/100k-edge benchmark and
  a CI gate with generous time budgets.

## [0.6.0] - 2026-10-10

Roadmap phase 2: QGIS stays responsive (see docs/ROADMAP.md).

### Changed
- Route calculation, the OD matrix, OpenStreetMap downloads and the global
  DEM download run as QGIS background tasks with progress and cancel. Raster
  layers are read through cloned providers; layers are added to the project
  only on the main thread.
- The global DEM download is planned against a 25,000-point budget. Large
  extents get a coarser grid instead of thousands of sequential requests;
  the layer name shows the real cell size, and the dock asks before more
  than 40 requests or when a DEM layer is already selected.
- Overpass responses are read in chunks, so cancelling a Processing
  algorithm or a dock task stops the OpenStreetMap download.

### Added
- The dock remembers profile scope, focus profile, MCDA weights, playback
  speed, auto-pan and the open tab (QGIS settings); layer choices are stored
  in the project file.
- Scenario files (`*.route3d.json`): points, profiles, weights, layer
  choices and a per-profile result summary. Loading a scenario restores the
  inputs and compares the saved run with the current routes (or with the
  next route computed).
- CI job that installs QGIS 3.34 on Ubuntu 24.04 and runs the plugin smoke
  suite and the Processing algorithm suite.

## [0.5.0] - 2026-10-09

Roadmap phase 1: routes are correct for every profile (see docs/ROADMAP.md).

### Fixed
- One-way streets were one-way for everyone: the reverse edge was never built,
  so pedestrians could not walk against traffic and `oneway:bicycle=no`
  contra-flow lanes were ignored. Direction is now a per-mode access decision
  (`oneway`, `oneway:bicycle`, `oneway:foot`).
- Wheelchair and stroller slope limits were only a penalty; slopes above the
  8.33 % (1:12) ramp maximum, or 10 % for strollers, are now impassable.
  Custom profile JSON keeps its road-class weights (the keys came back as
  strings and were ignored).
- Pareto routes: the time bound assumed 1.5x base speed, slower than real top
  speeds (bikes downhill, cars on motorways), so the fastest route could be
  wrong; it now comes from each profile's speed model. Epsilon dominance was
  inverted; heap entries carry their label instead of matching it by time;
  a truncated search is reported.
- Nodes without elevation were set to 0 m, creating cliffs at the edge of DEM
  coverage; they now take the mean height of their neighbours. Slopes from
  DEM heights are measured over at least 10 m, so DEM noise on short
  segments no longer reads as 30-50 % grades.
- Vehicles ignored posted speed limits: `maxspeed` now raises cost and
  travel time where it is below the road class speed.
- Map matching projected on raw degrees, kept the first ten candidates rather
  than the nearest, and compared straight-line rather than network distance;
  it now uses an edge grid index too.
- Alternative routes forbade every primary edge and failed where the route
  crossed the only bridge; primary edges are now penalised (x4).
- Overpass and Open-Elevation errors were swallowed and reported as "no OSM
  elements found"; the real cause is now shown.
- The local viewer server sent `Access-Control-Allow-Origin: *`, letting any
  web page read the current route from localhost.
- `QAction` import for QGIS 4 / Qt6.
- Solar exposure field aliases pointed at non-existent fields; the viewer's
  "shade & greenery" scenario showed the senior route regardless.

## [0.4.1] - 2026-10-09

### Changed
- The repository and issue tracker moved to GitHub:
  https://github.com/YusufEminoglu/zero2route3d. Plugin metadata, the README
  (including the plugin ecosystem table) and the documentation site link there;
  the user manual stays at https://geophilo.com/zero2route3d/.
- Clearer plugin description and "about" text on the QGIS Plugin Hub.

## [0.4.0] - 2026-09-05

### Added
- Profile-aware modal access filtering for `access`, `foot`, `bicycle`,
  `motor_vehicle`, highway class, lighting and surface attributes.
- `zero2route3d:audit_routing_network`, a fifteenth Processing algorithm that
  annotates network segments with accessibility and topology findings.
- Route diagnostics for origin/destination snap distance, expanded nodes,
  profile-blocked edges and graph health.

### Fixed
- QGIS network-layer extraction now preserves LineStringZ vertices and reads
  one-way, road name, surface, lane, access and speed fields case-insensitively.
- One-way network components are computed as weak components, eliminating
  feature-order-dependent snapping failures.
- Routes no longer create silent connectors up to 2.5 km; snapping is bounded
  to 1 km by default and configurable in the main Processing algorithm.
- Isochrones and Pareto routes now enforce the same profile constraints as the
  primary A* router.
- Isochrone area is measured from the real ordered convex hull instead of a
  fixed circular fill factor, and projected Processing origins are reprojected.

### Removed
- One unused GUI font import and stale documentation claims/counts.

## [0.3.0] - 2026-08-25

### Added
- **Inclusive UX Mobility & Shortest Path Framework:** Enhanced multi-user avatar-driven routing paradigm inspired by Transform Transport / Systematica inclusive mobility research.
- **Official QGIS Hub Ready:** Removed experimental flag for stable publication on the official QGIS Plugin Hub.

## [0.2.9] - 2026-08-25

### Added
- **Full Map Extent DEM Fetching:** Updated DEM acquisition from Open-Elevation API to query the full active QGIS map canvas extent without corridor clipping, loading a complete continuous GeoTIFF DEM.

### Changed
- **Relative Elevation Normalization & -5m Skirt Extrusion:** Ensured 3D WebGL terrain and diorama skirts are strictly normalized to the scene's minimum elevation with -5.0m plinth cap instead of absolute sea level (0m), preventing monolithic extrusions in high-altitude settlements.

## [0.2.8] - 2026-08-25

### Fixed
- **Point A & Point B 3D Billboard Text Sizing:** Dynamically measured text width and scaled the pill textbox background and sprite aspect ratio so that "Point A (Origin)" and "Point B (Destination)" fit with comfortable margins.

## [0.2.7] - 2026-08-25

### Changed
- **Rollback to Web Basemap Milestone:** Restored Web 3D studio codebase to the verified v0.2.1 basemap milestone while retaining updated transparent 3D diorama brand icons.

## [0.2.1] - 2026-08-25

### Fixed
- **Web 3D Basemap Coverage:** Resolved basemap tile cutoff issue across extensive model areas by dynamically determining zoom level and fully covering the model bounding box with no tile truncation.
- **Point A & Point B Dual Visual Markers:** Added distinct letter badge ("A" and "B") geolocator map pin markers and camera-facing billboard sprites in the 3D WebGL viewer, and enhanced QGIS vector point layers with composite font marker symbology and crisp white-buffered labels.

## [0.2.0] - 2026-08-24

A correctness and honesty release. Every fabricated output and unsupported claim
has been removed, and the defects below were found by a new end-to-end harness
that actually runs the Processing algorithms; the previous suites only checked
that they loaded.

### Removed - fabricated data and outputs
- **Synthetic "Copernicus Sentinel-2" rasters.** The NDVI, LST and NDBI grids
  were a sine/cosine hash of the pixel indices, written to disk, symbolised,
  loaded into the project under a satellite-labelled group and fed into the
  routing cost. No satellite imagery was ever fetched. Only the real elevation
  raster remains; supply your own NDVI/LST rasters through the existing
  selectors.
- **The built-in demo route.** The 3D studio silently loaded a fabricated
  "Coastal Corridor Sample" - with invented distance, climb and calorie figures
  and invented street names - whenever QGIS had not computed a route. The empty
  state is shown instead.
- **Procedural greenery.** Trees were generated every 18 m at six fixed lateral
  offsets, with height, canopy, trunk and species derived from
  `abs(hash(coordinate))`, and returned in the same list as real OSM trees.
  Only trees that exist in OSM are returned; park boundary vertices are no
  longer treated as tree positions.
- **Hard-coded Izmir coordinates.** Four export algorithms substituted a
  two-point line in Izmir when the input held no usable geometry, then reported
  statistics for it. The dock did the same with a default bounding box.
- **Invented fallbacks for missing data.** Missing elevation became 0.0 (a real
  sea-level value), missing LST became 0.5 and missing greenery 0.4, so a
  network with no DEM looked perfectly flat and fully ADA-compliant. All three
  now report "no data" and the criterion is dropped rather than invented.
- **Placeholder street names.** Every cue read "Urban Path" while real OSM name
  tags were parsed and discarded. Real names are now carried through the graph.
- **Invented energy figures.** Cycling used a flat 28 kcal/km and a car was
  credited with 15 kcal/km of metabolic energy. Cycling now uses a real power
  balance; motorised travel reports none.

### Fixed - correctness
- **Minetti (2002) metabolic cost** had three wrong coefficients, overstating
  walking energy roughly fivefold. Level walking now returns 2.5 J/kg/m.
- **QgsField(name, <int>) raises TypeError on QGIS 4**, so every sink-producing
  algorithm failed before writing a feature. Field construction is now version
  safe.
- **No algorithm reprojected its inputs.** Projected coordinates were consumed
  as WGS84 degrees, Overpass bounding boxes were built from projected extents,
  and several outputs were tagged with a CRS they were not in.
- **The isochrone profile list** was hand-written with nine entries and indexed
  into the fifteen-entry registry, so "Passenger Car" routed as a mountain bike
  and six profiles were unreachable.
- **The accessibility algorithm** crashed on its first feature
  (`fromPointXY(QgsPoint)`), and derived its scores from a default population of
  1000 and capacity of 100. Both are now required field parameters.
- **The four "3D" exports** read Z from the flat vertex list, which has no
  `z()`, so the Z axis was dead in all of them.
- **The walkability audit** measured geographic length in degrees as metres,
  producing gradients around 100000% and a score of zero for every segment. It
  now measures on the ellipsoid and refuses to run without a DEM.
- **The MCDA cost surface** declared an output and three input rasters, read
  none of them and wrote nothing. It now produces a real AHP-weighted friction
  raster and rejects inconsistent weights.
- **A\* was inadmissible**: the heuristic returned metres while the search
  accumulated impedance, so "optimal" routes were not optimal.
- **The offline HTML export** was a blank page for every user: Three.js and
  OrbitControls are ES modules and were injected into classic script tags.
- **DXF export** wrote X/Y in degrees and Z in metres, so routes opened in CAD
  as a vertical line.
- Also: `oneway=-1` and roundabouts treated as bidirectional, the "alternative
  route" hard-coded to the sightseer profile, vehicle travel time ignoring road
  hierarchy so a paramedic matched a truck, a corrupted AHP matrix diagonal, a
  population-count Palma ratio, an even-length median, `exec_()` on Qt6, and a
  `groupId` collision that split the toolbox into two identical folders.

### Fixed - interface
- Closing the dock deleted the user's route layers and permanently broke layer
  tracking; the panel was a zombie after one close/reopen.
- Every picker switch leaked a map tool and left an orphaned canvas marker, and
  Point B always drew Point A's marker.
- The route handed to the 3D studio was written non-atomically against a 1.5 s
  poller, so the viewer could read truncated JSON and silently show a stale scene.
- Compute could be re-entered on the frozen UI; Quick mode showed no progress and
  never reset its KPIs or export buttons.
- The 3D studio's Heat chart read exactly 30.0 degrees C and Greenery exactly 65%
  for every route on Earth. Both now show real values or "no data".
- Basemap tiles in flight wrote into disposed textures; textures other than
  `.map` leaked and shared materials were disposed repeatedly.
- Avatar gait ran at double speed on a 120 Hz display.
- Added the OpenStreetMap, CARTO and Esri attribution their terms require.

### Changed
- Removed roughly 1,000 lines of dead code, including two viewer modules that
  were never imported but were advertised in the interface as a "Thermal Heat
  Ribbon" and a "24-hr Solar Cycle".
- Corrected 11 of 14 documented algorithm IDs; every published snippet used to
  raise "Algorithm not found".
- Replaced a 19-line truncated LICENSE - missing the grant of rights and the
  warranty disclaimer - with the complete GPL-2 text.
- Removed unsupported claims: "60 FPS" as a specification, an "official
  Copernicus COG downloader" that only built URL strings, numpy/scipy
  dependencies that are not imported, hazard-polygon evacuation and
  building-massing solar analysis that have no inputs.

### Testing
- Added an end-to-end harness that runs the algorithms on both QGIS 3.44 LTR and
  4.2 and asserts on values, renderers and field aliases; it is wired into
  `pf verify`.
- Replaced tests that could not fail: the Copernicus test asserted the
  fabricated rasters were valid, and the DEM tests asserted `>= 0.0`, which
  total failure satisfies.
- Added reference-value assertions for Minetti, Tobler and Gini. Every equation
  was previously asserted only by inequality, which is how three wrong
  coefficients shipped unnoticed.
- CI ran neither suite; both now run, alongside detect-secrets.

## [0.1.0] - 2026-08-22

### Added
- **Interactive QGIS Dock Studio:** Modern 5-tab card-based UI with dark/light adaptive styling, point picker map tools, and live canvas animators.
- **15 Universal 3D Mobility Profiles:** Standard Adult, Senior, Child, Stroller, Wheelchair (ADA), Runner, Sightseer, Night Walk, Commuter Bike, Mountain Bike, E-Scooter, Passenger Car, Delivery Van, Heavy Freight, and Paramedic EMS.
- **Biomechanical Kinematics Engine:** Tobler hiking velocity equation, Minetti 5th-order polynomial metabolic energy expenditure, senior fatigue decay, and micromobility aerodynamic drag modeling.
- **Multi-Criteria AHP Cost Surfaces:** Pairwise comparison matrix with Saaty consistency validation ($CR \le 0.10$) combining DEM slope, Land Surface Temperature (LST), NDVI greenery canopy, and road hierarchy.
- **NAMOA\* 4D Pareto Frontier Routing:** Multi-objective optimization computing non-dominated trade-offs across travel duration, cumulative climb, thermal heat exposure, and metabolic calories.
- **Embedded Three.js WebGL 3D Studio:** Hardware-accelerated 3D cockpit embedded directly inside QGIS, with Orbit/Chase/POV/Tour camera modes, glowing GLSL heat stress ribbons, 24-hour solar trajectory simulation, and subsurface terrain slicing.
- **14 Headless QGIS Processing Algorithms:** Fully scriptable algorithms for batch point-pair routing, 3D isochrone catchments, E2SFCA spatial equity scoring, GPS 3D map matching (HMM), hazard evacuation, and solar shadow analysis.
- **Multi-Format 3D Data Export:** Native QGIS 3D vector layer (`LineStringZ` in GeoPackage), GPX 1.1 with elevation, GeoJSON 3D, AutoCAD DXF (AC1009) 3D Polylines and longitudinal profiles, CSV/HTML cue sheets, and standalone self-contained offline 3D HTML web apps.
- **Publication-Grade GitHub Pages Site:** Animated landing page with multi-layer parallax terrain, interactive MCDA cost surface lab, 4D Pareto explorer, and comprehensive technical reference manual.
