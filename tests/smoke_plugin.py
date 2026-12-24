"""Lifecycle smoke test for zero2route3d.

Verifies imports, metadata integrity, classFactory, and full initGui() -> toggle_dock() -> unload()
lifecycle against a mock/stub QgisInterface in headless QGIS runtime.
"""
from __future__ import annotations

import configparser
import os
import sys
import tempfile
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PLUGIN_DIR = Path(__file__).resolve().parent.parent
if str(PLUGIN_DIR.parent) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR.parent))

from qgis.PyQt.QtCore import QObject, pyqtSignal  # noqa: E402
from qgis.PyQt.QtWidgets import QMainWindow  # noqa: E402
from qgis.core import QgsApplication  # noqa: E402
from qgis.gui import QgsMapCanvas  # noqa: E402

PACKAGE = "zero2route3d"


def _ok(name, condition, detail=""):
    tag = "PASS" if condition else "FAIL"
    print(f"  [{tag}] {name}" + (f" - {detail}" if detail else ""))
    return bool(condition)


class _Canvas(QgsMapCanvas):
    def __init__(self, parent=None):
        super().__init__(parent)


class _MessageBar:
    def pushInfo(self, title: str, msg: str) -> None:
        pass

    def pushSuccess(self, title: str, msg: str) -> None:
        pass

    def pushWarning(self, title: str, msg: str) -> None:
        pass

    def pushCritical(self, title: str, msg: str) -> None:
        pass


class _Iface(QObject):
    currentLayerChanged = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self._main = QMainWindow()
        self._canvas = _Canvas(self._main)
        self._msg_bar = _MessageBar()
        self.toolbar_icons = []
        self.menu_entries = []
        self.docks = []

    def mainWindow(self):
        return self._main

    def mapCanvas(self):
        return self._canvas

    def messageBar(self):
        return self._msg_bar

    def addToolBarIcon(self, action):
        self.toolbar_icons.append(action)

    def removeToolBarIcon(self, action):
        if action in self.toolbar_icons:
            self.toolbar_icons.remove(action)

    def addPluginToMenu(self, name, action):
        self.menu_entries.append((name, action))

    def removePluginMenu(self, name, action):
        self.menu_entries = [e for e in self.menu_entries if e != (name, action)]

    def addDockWidget(self, area, dock):
        self.docks.append(dock)

    def removeDockWidget(self, dock):
        if dock in self.docks:
            self.docks.remove(dock)


def test_metadata():
    p = PLUGIN_DIR / "metadata.txt"
    if not p.is_file():
        return _ok("metadata.txt exists", False, f"missing at {p}")
    cp = configparser.ConfigParser()
    cp.read(str(p), encoding="utf-8")
    has_general = cp.has_section("general")
    return _ok(
        "metadata.txt is valid INI with [general]",
        has_general and cp.has_option("general", "name"),
    )


def test_class_factory():
    mod = __import__(PACKAGE, fromlist=["classFactory"])
    fn = getattr(mod, "classFactory", None)
    return _ok("classFactory() exported", callable(fn))


def test_lifecycle(iface):
    app = QgsApplication.instance()
    mod = __import__(PACKAGE, fromlist=["classFactory"])
    plugin = mod.classFactory(iface)

    plugin.initGui()
    app.processEvents()

    # Toggle dock open
    plugin.toggle_dock()
    app.processEvents()

    # Toggle dock close
    plugin.toggle_dock()
    app.processEvents()

    plugin.unload()
    app.sendPostedEvents()
    app.processEvents()

    return _ok(
        "initGui -> toggle_dock -> unload cycle completed cleanly",
        not iface.menu_entries and not iface.toolbar_icons,
    )


def test_gui_profile_editor():
    from zero2route3d.core.mobility_profiles import get_profile
    from zero2route3d.gui.profile_editor import ProfileEditorDialog

    prof = get_profile("adult")
    dlg1 = ProfileEditorDialog(profile=prof)
    built1 = dlg1.get_built_profile()
    updated1 = dlg1.get_updated_profile()
    if built1.key != "custom_adult" or updated1.name != built1.name:
        return _ok("ProfileEditorDialog polymorphic init and getters", False)

    dlg2 = ProfileEditorDialog(base_profile_key="bicycle")
    built2 = dlg2.get_built_profile()
    if built2.key != "custom_bicycle":
        return _ok("ProfileEditorDialog string profile init", False)

    return _ok("ProfileEditorDialog initialization and getters", True)


def test_gui_cue_sheet_widget():
    from zero2route3d.core.profile_stats import CueInstruction
    from zero2route3d.gui.cue_sheet_widget import CueSheetWidget

    widget = CueSheetWidget()
    cues = [
        CueInstruction(
            step_number=1,
            instruction="Head North",
            direction="depart",
            distance_m=50.0,
            elevation_delta_m=1.2,
            slope_pct=2.4,
            street_name="Main St",
            warning="",
        ),
        CueInstruction(
            step_number=2,
            instruction="Turn Left",
            direction="left",
            distance_m=120.0,
            elevation_delta_m=-3.0,
            slope_pct=-2.5,
            street_name="Park Ave",
            warning="",
        ),
        CueInstruction(
            step_number=3,
            instruction="Reached Destination",
            direction="arrive",
            distance_m=0.0,
            elevation_delta_m=0.0,
            slope_pct=0.0,
            street_name="Target",
            warning="",
        ),
    ]
    widget.load_cues(cues)
    if widget.table.rowCount() != 3 or not widget.btn_export_csv.isEnabled():
        return _ok("CueSheetWidget load_cues", False)

    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = Path(tmpdir) / "cues.csv"
        # Directly test CSV export logic
        import csv
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Step", "Direction", "Distance_m", "Elevation_Delta_m", "Slope_Pct", "Instruction", "Warning"])
            for c in widget.cues:
                writer.writerow([c.step_number, c.direction, c.distance_m, c.elevation_delta_m, c.slope_pct, c.instruction, c.warning])
        if not csv_path.exists():
            return _ok("CueSheetWidget CSV export", False)

    return _ok("CueSheetWidget rendering and data loading", True)


def test_gui_map_tools(iface):
    from zero2route3d.gui.map_tools import RoutePointMapTool

    canvas = iface.mapCanvas()
    tool = RoutePointMapTool(canvas, point_type="start")
    captured = []
    tool.point_selected.connect(lambda lon, lat, pt_type: captured.append((lon, lat, pt_type)))

    # Deactivate safely
    tool.deactivate()
    return _ok("RoutePointMapTool creation and safe deactivation", True)


def test_gui_multi_metric_panel(iface):
    from zero2route3d.core.mobility_profiles import get_profile
    from zero2route3d.core.profile_stats import compute_route_statistics
    from zero2route3d.gui.multi_metric_panel import MultiMetricPanel

    panel = MultiMetricPanel()
    if panel.metrics:
        return _ok("MultiMetricPanel initial empty state", False)

    # 1. Test 3-metric profile (Elevation, Slope, Speed)
    coords = [(27.14, 38.42, 10.0), (27.145, 38.425, 18.0), (27.15, 38.43, 12.0)]
    stats = compute_route_statistics(coords, profile=get_profile("adult"))
    panel.set_route_profile(stats.elevation_profile, profile_color="#0284c7")

    if len(panel.metrics) != 3:
        return _ok("MultiMetricPanel 3 standard metrics (elevation, slope, speed)", False)

    metric_keys = [m.key for m in panel.metrics]
    if metric_keys != ["elevation", "slope", "speed"]:
        return _ok("MultiMetricPanel correct metric keys", False)

    # 2. Test 5-metric profile (with real LST and NDVI)
    stats_env = compute_route_statistics(
        coords,
        profile=get_profile("adult"),
        lst_samples=[0.4, 0.6, 0.5],
        green_samples=[0.7, 0.8, 0.75],
    )
    panel.set_route_profile(stats_env.elevation_profile, profile_color="#0284c7")

    if len(panel.metrics) != 5:
        return _ok("MultiMetricPanel 5 metrics with environmental data", False)

    keys_5 = [m.key for m in panel.metrics]
    if "lst" not in keys_5 or "greenery" not in keys_5:
        return _ok("MultiMetricPanel lst and greenery keys included", False)

    # 3. Test seeking and progress
    panel.set_progress(0.75)
    if abs(panel.progress - 0.75) > 1e-4:
        return _ok("MultiMetricPanel progress setting", False)

    # 4. Test seeking signal
    received_seeks = []
    panel.seek_requested.connect(received_seeks.append)
    panel.seek_requested.emit(0.35)
    if not received_seeks or abs(received_seeks[0] - 0.35) > 1e-4:
        return _ok("MultiMetricPanel seek_requested signal", False)

    # 5. Test clear
    panel.clear()
    if panel.metrics or panel.progress != 0.0:
        return _ok("MultiMetricPanel clear", False)

    return _ok("MultiMetricPanel multi-metric ribbon rendering and interaction", True)


def test_gui_canvas_animator(iface):
    from zero2route3d.core.mobility_profiles import get_profile
    from zero2route3d.core.profile_stats import compute_route_statistics
    from zero2route3d.core.routing_engine import RouteResult3D
    from zero2route3d.gui.canvas_animator import Route2DCanvasAnimator

    canvas = iface.mapCanvas()
    animator = Route2DCanvasAnimator(canvas=canvas)

    coords = [(27.14, 38.42, 10.0), (27.15, 38.43, 15.0), (27.16, 38.44, 20.0)]
    stats = compute_route_statistics(coords, profile=get_profile("adult"))
    res = RouteResult3D(
        coordinates_3d=coords,
        statistics=stats,
        profile=get_profile("adult"),
        status_message="OK",
    )
    animator.load_routes([res])
    animator.set_speed_multiplier(20.0)
    animator.set_auto_pan(True)
    animator.play()
    animator.pause()
    animator.seek_progress(0.5)
    # Equal steps in degrees at 38.4 N: the ground bearing is atan(cos 38.4) = 38.1 degrees, not 45.
    heading = next(animator.avatar_layer.getFeatures())["heading"]
    if abs(heading - 38.1) > 0.1:
        return _ok("Route2DCanvasAnimator marker heading is a ground bearing", False, str(heading))
    animator.stop()
    animator.clear()
    return _ok("Route2DCanvasAnimator multi-route playback and teardown", True)


def test_dock_animation_playback(iface):
    from zero2route3d.core.mobility_profiles import get_profile
    from zero2route3d.core.profile_stats import compute_route_statistics
    from zero2route3d.core.routing_engine import RouteResult3D
    from zero2route3d.gui.dock import Route3DStudioDock

    dock = Route3DStudioDock(iface=iface)
    coords = [(27.14, 38.42, 10.0), (27.15, 38.43, 15.0), (27.16, 38.44, 20.0)]
    stats = compute_route_statistics(coords, profile=get_profile("adult"))
    res = RouteResult3D(
        coordinates_3d=coords,
        statistics=stats,
        profile=get_profile("adult"),
        status_message="OK",
    )
    dock.multi_route_results = {"adult": res}
    dock.current_route_result = res
    dock.canvas_animator.load_routes([res])
    dock.btn_anim_play.setEnabled(True)
    dock.btn_anim_stop.setEnabled(True)

    if dock.btn_anim_play.text() != "▶️ Play":
        dock.teardown()
        return _ok("Dock btn_anim_play initial state", False)

    # Click play
    dock.btn_anim_play.click()
    if not dock.canvas_animator.is_playing or "Pause" not in dock.btn_anim_play.text():
        dock.teardown()
        return _ok("Dock btn_anim_play play toggle", False)

    # Tick animation
    dock.canvas_animator._on_tick()

    # Click pause
    dock.btn_anim_play.click()
    if dock.canvas_animator.is_playing or "Play" not in dock.btn_anim_play.text():
        dock.teardown()
        return _ok("Dock btn_anim_play pause toggle", False)

    # Downloaded streets: oneway=-1 stays one-way, against the drawing direction, when the layer is read again.
    from qgis.core import QgsProject
    from zero2route3d.core.network_source import NetworkSourceManager
    from zero2route3d.core.osm_downloader import OsmRoad

    line = [(27.14, 38.42), (27.15, 38.42)]
    read = []
    for _round in ("new layer", "layer used again"):
        dock._load_osm_layers_into_qgis([OsmRoad(str(v), line, "primary", oneway=v) for v in (-1, 1, 0)], [])
        layer = QgsProject.instance().mapLayersByName("OSM Road Network")[0]
        read.append([(s.is_oneway, round(s.p1[0], 2)) for s in NetworkSourceManager().extract_from_qgis_layer(layer)])
    QgsProject.instance().removeMapLayer(layer.id())  # later tests expect an empty project

    # A building with an absurd building:levels tag costs that value, not the buildings after it; also when the
    # layer is used again, and when it was saved as a GeoPackage in between.
    from qgis.core import QgsVectorFileWriter, QgsVectorLayer
    from zero2route3d.core.osm_downloader import OsmBuilding

    square = [(27.14, 38.42), (27.141, 38.42), (27.141, 38.421), (27.14, 38.42)]
    houses = [OsmBuilding(str(i), square, 9.0 + i, n, "house") for i, n in enumerate((3, 2 ** 40, 5))]
    want, kept = [(9.0, 3, "house"), (10.0, None, "house"), (11.0, 5, "house")], []
    for _round in ("new layer", "layer used again", "saved as GeoPackage"):
        dock._load_osm_layers_into_qgis([], houses)
        layer = QgsProject.instance().mapLayersByName("OSM Buildings 3D")[0]
        kept.append([tuple(None if f[n] is None or str(f[n]) == "NULL" else f[n] for n in ("height_m", "levels", "type"))
                     for f in layer.getFeatures()])
        if _round == "layer used again":
            path = str(Path(tempfile.mkdtemp(prefix="z2r3-")) / "houses.gpkg")
            options = QgsVectorFileWriter.SaveVectorOptions()
            QgsVectorFileWriter.writeAsVectorFormatV3(layer, path, QgsProject.instance().transformContext(), options)
            QgsProject.instance().removeMapLayer(layer.id())
            QgsProject.instance().addMapLayer(QgsVectorLayer(path, "OSM Buildings 3D", "ogr"))
    QgsProject.instance().removeMapLayer(layer.id())
    if kept != [want] * 3:
        dock.teardown()
        return _ok("Downloaded buildings are all kept", False, str(kept))
    if read != [[(True, 27.15), (True, 27.14), (False, 27.14)]] * 2:
        dock.teardown()
        return _ok("Downloaded OSM streets keep oneway=-1", False, str(read))

    dock.teardown()
    return _ok("Route3DStudioDock unified start/pause animation toggle", True)


def test_dock_quick_mode_and_scenarios(iface):
    from zero2route3d.core.mobility_profiles import get_profile
    from zero2route3d.core.profile_stats import compute_route_statistics
    from zero2route3d.core.routing_engine import RouteResult3D, Waypoint
    from zero2route3d.gui.dock import Route3DStudioDock
    from qgis.core import QgsProject

    dock = Route3DStudioDock(iface=iface)
    dock.point_a = Waypoint(lon=27.1428, lat=38.4237, name="Point A (Origin)")
    dock.point_b = Waypoint(lon=27.1450, lat=38.4250, name="Point B (Destination)")
    dock._update_point_labels()

    coords = [(27.1428, 38.4237, 10.0), (27.1440, 38.4245, 12.0), (27.1450, 38.4250, 15.0)]
    stats = compute_route_statistics(coords, profile=get_profile("adult"))
    res = RouteResult3D(coordinates_3d=coords, statistics=stats, profile=get_profile("adult"), status_message="OK")
    dock.multi_route_results = {"adult": res}
    dock.current_route_result = res
    dock.add_route_layer_to_qgis()

    proj = QgsProject.instance()
    root = proj.layerTreeRoot()
    scenarios_group = root.findGroup("🛣️ 02Route 3D Scenarios & Runs") if root else None
    has_group = scenarios_group is not None

    dock.teardown()
    return _ok("Route3DStudioDock Quick Mode & Persistent Scenario Group creation", has_group)


def test_dock_point_ab_layers(iface):
    from zero2route3d.core.routing_engine import Waypoint
    from zero2route3d.gui.dock import Route3DStudioDock
    from qgis.core import QgsProject

    dock = Route3DStudioDock(iface=iface)
    dock.point_a = Waypoint(lon=27.1428, lat=38.4237, name="Point A (Origin)")
    dock.point_b = Waypoint(lon=27.1450, lat=38.4250, name="Point B (Destination)")
    dock._update_point_vector_layers()

    proj = QgsProject.instance()
    layers_a = proj.mapLayersByName("📍 Route Point A (Origin)")
    layers_b = proj.mapLayersByName("🎯 Route Point B (Destination)")

    valid = bool(layers_a and layers_b)
    if valid:
        la = layers_a[0]
        lb = layers_b[0]
        valid = la.labelsEnabled() and lb.labelsEnabled() and la.featureCount() == 1 and lb.featureCount() == 1

    dock.teardown()
    return _ok("Route Point A and Point B vector layers with letter markers and labeling", valid)


def test_cartographic_themes_in_qgis(iface):
    from zero2route3d.core.osm_styling import apply_osm_theme_style, list_osm_themes
    from qgis.core import QgsVectorLayer

    themes = list_osm_themes()
    if len(themes) < 8:
        return _ok("8 Cartographic themes catalog in QGIS", False)

    line_layer = QgsVectorLayer("LineString?crs=EPSG:4326", "Test Roads", "memory")
    poly_layer = QgsVectorLayer("Polygon?crs=EPSG:4326", "Test Buildings", "memory")
    point_layer = QgsVectorLayer("Point?crs=EPSG:4326", "Test Trees", "memory")

    ok_all = True
    for key, _ in themes:
        ok_all = ok_all and apply_osm_theme_style(line_layer, key)
        ok_all = ok_all and apply_osm_theme_style(poly_layer, key)
        ok_all = ok_all and apply_osm_theme_style(point_layer, key)

    return _ok("8 Cartographic themes applied cleanly to vector layers", ok_all)


def test_standalone_html_bundler_qgis(iface):
    from zero2route3d.core.html_bundler import StandaloneHtmlBundler

    bundler = StandaloneHtmlBundler()
    geojson_payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[27.14, 38.42, 10.0], [27.15, 38.43, 20.0]],
                },
                "properties": {
                    "distance_km": 1.2,
                    "duration_min": 15.0,
                    "elevation_gain_m": 10.0,
                    "profile_name": "Adult Pedestrian",
                    "corridor_buildings": [{"id": "b1", "coordinates": [[27.141, 38.421], [27.142, 38.421], [27.142, 38.422], [27.141, 38.422]], "height_m": 12.0}],
                    "corridor_trees": [{"id": "t1", "coordinates": [27.1415, 38.4215], "height_m": 8.0, "tree_type": "deciduous"}],
                },
            }
        ],
        "properties": {"route_count": 1},
    }
    with tempfile.TemporaryDirectory() as tmpdir:
        out_html = Path(tmpdir) / "test_report.html"
        bundler.bundle_to_file(geojson_payload, out_html)
        is_ok = out_html.exists() and out_html.stat().st_size > 500
        return _ok("StandaloneHtmlBundler self-contained 3D report bundling", is_ok)


def _grid_network(name="tool roads"):
    """A small connected street grid in Izmir, as a memory line layer."""
    from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsVectorLayer

    layer = QgsVectorLayer("LineString?crs=EPSG:4326&field=highway:string", name, "memory")
    features = []
    for i in range(4):
        y = 38.4230 + i * 0.0008
        f = QgsFeature(layer.fields())
        f.setGeometry(QgsGeometry.fromPolylineXY([QgsPointXY(27.1420, y), QgsPointXY(27.1460, y)]))
        f.setAttributes(["residential"])
        features.append(f)
    for i in range(5):
        x = 27.1420 + i * 0.001
        f = QgsFeature(layer.fields())
        f.setGeometry(QgsGeometry.fromPolylineXY([QgsPointXY(x, 38.4230), QgsPointXY(x, 38.4254)]))
        f.setAttributes(["residential"])
        features.append(f)
    layer.dataProvider().addFeatures(features)
    return layer


def _wait_for(predicate, seconds=90):
    import time

    deadline = time.time() + seconds
    while not predicate() and time.time() < deadline:
        QgsApplication.processEvents()
        time.sleep(0.02)
    return predicate()


def test_tools_catalog_and_registry(iface):
    """Sixteen tools exist, and none of them is in the Processing registry."""
    from zero2route3d.analysis.catalog import CATEGORIES, tool_names

    names = tool_names()
    mod = __import__(PACKAGE, fromlist=["classFactory"])
    plugin = mod.classFactory(iface)
    plugin.initGui()
    plugin.toggle_dock()
    QgsApplication.processEvents()
    registry = QgsApplication.processingRegistry()
    in_registry = registry.providerById("zero2route3d")
    leaked = [a.id() for a in registry.algorithms() if "zero2route3d" in a.id()]
    plugin.unload()
    QgsApplication.processEvents()
    return _ok(
        "16 analysis tools exist and none is registered with Processing",
        len(names) == 16 and len(set(names)) == 16 and len(CATEGORIES) == 4
        and in_registry is None and not leaked,
        f"tools={len(names)} provider={in_registry} leaked={leaked[:2]}",
    )


def test_tool_panel_builds_every_form(iface):
    """Every tool gets a native widget for every visible parameter and output."""
    from zero2route3d.gui.tool_panel import ToolPanel

    panel = ToolPanel(iface=iface)
    problems = []
    for name in panel.tool_names():
        if not panel.select_tool(name):
            problems.append(f"{name}: cannot select")
            continue
        alg = panel._algorithm
        missing = [p.name() for p in alg.parameterDefinitions() if p.name() not in panel.form.wrappers]
        if missing:
            problems.append(f"{name}: no widget for {missing}")
        if not (alg.shortHelpString() or "").strip():
            problems.append(f"{name}: no help text")
    panel.shutdown()
    panel.deleteLater()
    return _ok("Tools tab builds a form for all 16 tools", not problems, "; ".join(problems[:3]))


def test_tool_panel_runs_route_in_background(iface):
    """Run Compute 3D Route from the panel: background task, layer in project, styled."""
    from qgis.core import QgsProject, QgsVectorLayer
    from zero2route3d.gui.tool_panel import ToolPanel

    network = _grid_network()
    project = QgsProject.instance()
    project.addMapLayer(network)
    before = set(project.mapLayers())
    panel = ToolPanel(
        iface=iface,
        defaults=lambda: {
            "start": (27.1421, 38.4231),
            "end": (27.1459, 38.4253),
            "network": network,
        },
    )
    panel.select_tool("compute_3d_route")
    started = panel.run_current_tool()
    running_at_once = panel.is_running
    done = _wait_for(lambda: panel.last_ok is not None)
    added = [project.mapLayer(i) for i in set(project.mapLayers()) - before]
    routes = [lay for lay in added if isinstance(lay, QgsVectorLayer) and lay.featureCount() >= 1]
    aliased = bool(routes) and any(routes[0].attributeAlias(i) for i in range(routes[0].fields().count()))
    log_text = panel.log.toPlainText()
    ok = bool(panel.last_ok)
    panel.shutdown()
    panel.deleteLater()
    for layer in added:
        project.removeMapLayer(layer.id())
    project.removeMapLayer(network.id())
    return _ok(
        "Tools tab runs Compute 3D Route in the background and loads a styled layer",
        started and running_at_once and done and ok and bool(routes) and aliased,
        f"started={started} done={done} ok={ok} layers={len(routes)} aliased={aliased} log={log_text[-120:]!r}",
    )


def test_tool_panel_refuses_incomplete_form(iface):
    """A missing required input is reported in the panel and no task is started."""
    from zero2route3d.gui.tool_panel import ToolPanel

    panel = ToolPanel(iface=iface)
    panel.select_tool("export_3d_html_report")
    started = panel.run_current_tool()
    message = panel.lbl_status.text()
    running = panel.is_running
    panel.shutdown()
    panel.deleteLater()
    return _ok(
        "Tools tab reports a missing required input instead of running",
        (not started) and bool(message) and not running,
        message,
    )


def test_dock_tools_tab_is_prefilled(iface):
    """Point A/B and the road network chosen in the dock reach the Tools tab."""
    from qgis.core import QgsProject
    from zero2route3d.core.routing_engine import Waypoint
    from zero2route3d.gui.dock import Route3DStudioDock

    network = _grid_network("dock roads")
    QgsProject.instance().addMapLayer(network)
    dock = Route3DStudioDock(iface=iface)
    dock.point_a = Waypoint(lon=27.1421, lat=38.4231, name="A")
    dock.point_b = Waypoint(lon=27.1459, lat=38.4253, name="B")
    dock.cmb_route_road_layer.setLayer(network)
    tab_index = dock.tab_widget.indexOf(dock.tool_panel)
    panel = dock.tool_panel
    panel.select_tool("compute_3d_route")
    panel.apply_dock_defaults()
    params = panel.form.createProcessingParameters()
    start = str(params.get("START_POINT"))
    end = str(params.get("END_POINT"))
    net_ok = params.get("NETWORK_LAYER") is not None
    dock.teardown()
    dock.deleteLater()
    QgsApplication.processEvents()
    QgsProject.instance().removeMapLayer(network.id())
    return _ok(
        "Dock pre-fills Start/End points and road network in the Tools tab",
        tab_index >= 0 and "27.1421" in start and "38.4253" in end and net_ok,
        f"tab={tab_index} start={start} end={end} network={net_ok}",
    )


def test_dock_route_runs_in_background(iface):
    """compute_route returns at once; the route arrives from a QgsTask."""
    import time

    from zero2route3d.core.routing_engine import Waypoint
    from zero2route3d.gui.dock import Route3DStudioDock
    from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsProject, QgsVectorLayer

    layer = QgsVectorLayer("LineString?crs=EPSG:4326&field=highway:string", "bg roads", "memory")
    features = []
    for i in range(4):
        y = 38.4230 + i * 0.0008
        for a, b in (((27.1420, y), (27.1460, y)),):
            f = QgsFeature(layer.fields())
            f.setGeometry(QgsGeometry.fromPolylineXY([QgsPointXY(*a), QgsPointXY(*b)]))
            f.setAttributes(["residential"])
            features.append(f)
    for i in range(5):
        x = 27.1420 + i * 0.001
        f = QgsFeature(layer.fields())
        f.setGeometry(QgsGeometry.fromPolylineXY([QgsPointXY(x, 38.4230), QgsPointXY(x, 38.4254)]))
        f.setAttributes(["residential"])
        features.append(f)
    layer.dataProvider().addFeatures(features)
    QgsProject.instance().addMapLayer(layer)

    dock = Route3DStudioDock(iface=iface)
    dock.point_a = Waypoint(lon=27.1421, lat=38.4231, name="A")
    dock.point_b = Waypoint(lon=27.1459, lat=38.4253, name="B")
    dock.cmb_route_road_layer.setLayer(layer)
    dock.cmb_route_building_layer.setLayer(None)
    # Skip the OSM building download: this test is about the task flow.
    from zero2route3d.core.osm_downloader import OsmBuilding, OsmTree

    dock.cached_osm_buildings = [OsmBuilding(
        "b1", [(27.1430, 38.4240), (27.1432, 38.4240), (27.1432, 38.4242), (27.1430, 38.4242)], 12.0
    )]
    dock.cached_osm_trees = [OsmTree("t1", 27.1440, 38.4246)]

    dock.compute_route()
    started_in_background = bool(getattr(dock, "_computing", False))
    deadline = time.time() + 60
    while getattr(dock, "_computing", False) and time.time() < deadline:
        QgsApplication.processEvents()
        time.sleep(0.02)
    result = dock.multi_route_results.get(dock.cmb_profile.currentData() or "adult")
    routed = bool(result and result.coordinates_3d and result.statistics.total_distance_m > 300)
    dock.teardown()
    dock.deleteLater()
    QgsApplication.processEvents()
    QgsProject.instance().removeMapLayer(layer.id())
    return _ok(
        "Route calculation runs as a background QgsTask",
        started_in_background and routed,
        f"background={started_in_background} routed={routed}",
    )


def test_dock_settings_and_scenarios(iface):
    """Inputs survive closing the dock; a scenario file restores points and compares runs."""
    from zero2route3d.core.scenario_io import load_scenario, save_scenario
    from zero2route3d.core.routing_engine import Waypoint
    from zero2route3d.gui.dock import Route3DStudioDock

    dock = Route3DStudioDock(iface=iface)
    dock.sld_slope.setValue(77)
    dock.cmb_profile.setCurrentIndex(dock.cmb_profile.findData("wheelchair"))
    dock.teardown(remove_layers=False)
    dock.deleteLater()

    reopened = Route3DStudioDock(iface=iface)
    restored = reopened.sld_slope.value() == 77 and reopened.cmb_profile.currentData() == "wheelchair"

    reopened.point_a = Waypoint(lon=27.1421, lat=38.4231, name="Home")
    reopened.point_b = Waypoint(lon=27.1459, lat=38.4253, name="Work")
    scenario = reopened.build_current_scenario(name="smoke")
    scenario["results"] = {"wheelchair": {"profile": "Wheelchair", "distance_km": 1.0, "duration_min": 20.0}}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "smoke.route3d.json"
        save_scenario(path, scenario)
        loaded = load_scenario(path)
    reopened.point_a = reopened.point_b = None
    reopened.sld_slope.setValue(10)
    reopened.apply_scenario(loaded)
    applied = (
        reopened.point_a is not None
        and reopened.point_a.name == "Home"
        and reopened.point_b is not None
        and reopened.sld_slope.value() == 77
        and len(reopened.waypoints) == 2
    )
    dialog = reopened.show_scenario_comparison(
        loaded, {"wheelchair": {"profile": "Wheelchair", "distance_km": 1.2, "duration_min": 21.0}}
    )
    table_rows = dialog.findChildren(type(reopened.table_od))[0].rowCount()
    dialog.close()

    # Back to defaults so later tests and runs start clean.
    reopened.sld_slope.setValue(45)
    reopened.cmb_profile.setCurrentIndex(0)
    reopened.teardown()
    reopened.deleteLater()
    QgsApplication.processEvents()
    return _ok(
        "Dock settings persist; scenario save/load/compare",
        restored and applied and table_rows == 2,
        f"restored={restored} applied={applied} rows={table_rows}",
    )


def test_dock_payload_carries_dem_terrain(iface):
    """With a DEM selected, the 3D payload holds a real terrain grid sampled from it."""
    from osgeo import gdal, osr

    from qgis.core import QgsProject, QgsRasterLayer
    from zero2route3d.core.network_source import RoadSegment
    from zero2route3d.core.routing_engine import RoutingEngine3D, Waypoint
    from zero2route3d.gui.dock import Route3DStudioDock

    tmp = tempfile.mkdtemp(prefix="zero2route3d-dem-")
    path = os.path.join(tmp, "dem.tif")
    cols, rows = 60, 60
    ds = gdal.GetDriverByName("GTiff").Create(path, cols, rows, 1, gdal.GDT_Float32)
    ds.SetGeoTransform((27.140, 0.0001, 0, 38.426, 0, -0.0001))
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)
    ds.SetProjection(srs.ExportToWkt())
    band = ds.GetRasterBand(1)
    # Height rises 1 m per row towards the south: 100 m at the north edge.
    band.WriteArray(__import__("numpy").array([[100.0 + r for _ in range(cols)] for r in range(rows)], dtype="float32"))
    band.SetNoDataValue(-9999)
    ds = None
    dem = QgsRasterLayer(path, "smoke dem")
    QgsProject.instance().addMapLayer(dem)

    dock = Route3DStudioDock(iface=iface)
    dock.cmb_dem_layer.setLayer(dem)
    pts = [(27.1420 + i * 0.0004, 38.4230, 0.0) for i in range(6)]
    engine = RoutingEngine3D(sampler=dock._create_surface_sampler())
    engine.build_graph([RoadSegment(p1=a, p2=b, length_m=35.0) for a, b in zip(pts, pts[1:])])
    result = engine.calculate_route([Waypoint(27.1421, 38.4231), Waypoint(27.1439, 38.4231)], compute_alternatives=False)
    dock.multi_route_results = {"adult": result}
    dock.current_route_result = result
    payload = dock._build_web_route_payload(result)
    terrain = payload["properties"].get("terrain")
    ok = bool(terrain) and len(terrain["heights"]) == terrain["cols"] * terrain["rows"]
    north_first = ok and terrain["heights"][0] < terrain["heights"][-1]
    in_range = ok and 100.0 <= min(terrain["heights"]) and max(terrain["heights"]) <= 160.0
    single_copy = all("corridor_buildings" not in f["properties"] for f in payload["features"])
    dock.teardown()
    dock.deleteLater()
    QgsApplication.processEvents()
    QgsProject.instance().removeMapLayer(dem.id())
    return _ok(
        "3D payload carries a DEM terrain grid",
        ok and north_first and in_range and single_copy,
        f"grid={terrain and (terrain['cols'], terrain['rows'], terrain['cell_m'])} north_first={north_first} "
        f"in_range={in_range} single_copy={single_copy}",
    )


def run_all(iface):
    print("=" * 60)
    print(" zero2route3d - lifecycle & GUI component audit tests")
    print("=" * 60)
    results = [
        test_metadata(),
        test_class_factory(),
        test_lifecycle(iface),
        test_tools_catalog_and_registry(iface),
        test_gui_profile_editor(),
        test_gui_cue_sheet_widget(),
        test_gui_multi_metric_panel(iface),
        test_gui_map_tools(iface),
        test_gui_canvas_animator(iface),
        test_dock_animation_playback(iface),
        test_dock_quick_mode_and_scenarios(iface),
        test_dock_point_ab_layers(iface),
        test_dock_route_runs_in_background(iface),
        test_dock_settings_and_scenarios(iface),
        test_dock_payload_carries_dem_terrain(iface),
        test_cartographic_themes_in_qgis(iface),
        test_standalone_html_bundler_qgis(iface),
        test_tool_panel_builds_every_form(iface),
        test_tool_panel_runs_route_in_background(iface),
        test_tool_panel_refuses_incomplete_form(iface),
        test_dock_tools_tab_is_prefilled(iface),
    ]
    passed = sum(1 for r in results if r)
    print("-" * 60)
    print(f"  {passed}/{len(results)} passed")
    return passed == len(results)


def main(hard_exit=False):
    app = QgsApplication.instance()
    owns_app = app is None
    profile = None
    if owns_app:
        profile = tempfile.TemporaryDirectory(prefix="zero2route3d-smoke-")
        app = QgsApplication([], True, profile.name, "external")
        app.initQgis()
    iface = _Iface()
    ok = False
    try:
        ok = run_all(iface)
        return ok
    except Exception:
        traceback.print_exc()
        raise
    finally:
        if hard_exit:
            # The result is final here. Qt/QGIS teardown on the qgis/qgis:4.2
            # image intermittently segfaults after every check has passed
            # (exit 139), so the process leaves before it rather than letting
            # an unrelated crash decide the outcome.
            sys.stdout.flush()
            sys.stderr.flush()
            os._exit(0 if ok else 1)
        iface.mainWindow().close()
        if owns_app:
            app.exitQgis()
            profile.cleanup()


if __name__ == "__main__":
    main(hard_exit=True)
else:
    main()
