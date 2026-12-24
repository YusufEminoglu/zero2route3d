# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Yusuf Eminoğlu (Geophilo)
"""Checks of the feature writer on Processing sinks, "Save to GeoPackage" included (kit file, zero2kit 1.0).

``check(writer, error, ok)``: the writer module, its error class and the suite's ``ok(name, condition, detail)``.
"""
from __future__ import annotations

import os
import tempfile


def database(folder) -> tuple:
    """(file, destination) as "Save to GeoPackage" writes it."""
    path = os.path.join(tempfile.mkdtemp(dir=folder), "x.gpkg").replace("\\", "/")
    return path, f"ogr:dbname='{path}' table=\"t\" (geom)"


def check(writer, error, ok) -> None:
    from qgis.core import (QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry, QgsPointXY, QgsProcessingContext,
                           QgsProcessingOutputLayerDefinition, QgsProcessingUtils, QgsVectorLayer, QgsWkbTypes)
    context = QgsProcessingContext()
    fields = QgsVectorLayer("Point?field=fid:int&field=a:double&field=n:int", "x", "memory").fields()
    crs = QgsCoordinateReferenceSystem("EPSG:32635")
    folder = tempfile.mkdtemp(prefix="z2-sinks-")

    def features(rows):
        for i, row in enumerate(rows):
            f = QgsFeature(fields)
            f.setAttributes(row)
            f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(i, i)))
            yield f

    def run(rows, database_table=True, wrap=False):
        path, dest = database(folder)
        dest = dest if database_table else path
        sink, _ = QgsProcessingUtils.createFeatureSink(dest, context, fields, QgsWkbTypes.Type.Point, crs)
        w = writer.sink_writer(sink, fields, {"OUT": QgsProcessingOutputLayerDefinition(dest) if wrap else dest},
                               "OUT", context)
        for f in features(rows):
            w.store(f)
        lines = w.report("out")
        del w, sink
        got = [[None if v is None or str(v) == "NULL" else v for v in f.attributes()] + [f.geometry().asPoint().x()]
               for f in QgsVectorLayer(path, "t", "ogr").getFeatures()]
        return sorted(got, key=lambda r: r[-1]), lines

    good = [[i, i * 0.5, i] for i in range(1, 601)]
    plain, table = run(good, False), run(good)
    ok("sink: a clean table is the same in a GeoPackage file and with Save to GeoPackage",
       plain == table and plain[1] == [] and [r[:3] for r in plain[0]] == good, (len(plain[0]), len(table[0])))

    rows = [list(r) for r in good]
    rows[50][0] = 3
    for wrap in (False, True):
        got, lines = run(rows, wrap=wrap)
        ok(f"sink: Save to GeoPackage keeps all 600 when a fid occurs twice (definition object: {wrap})",
           [r[1:3] for r in got] == [r[1:] for r in rows] and [r[0] for r in got[:50]] == list(range(1, 51))
           and lines == ["1 value(s) of the field 'fid' could not be stored in 'out' and were left empty."],
           (len(got), lines))

    rows = [[None, i * 0.5, i] for i in range(1, 301)]
    rows[70][2], rows[250][1] = 2 ** 40, "abc"
    got, lines = run(rows)
    want = [[None if v in (2 ** 40, "abc") else v for v in r[1:]] for r in rows]
    ok("sink: Save to GeoPackage loses only the refused values", [r[1:3] for r in got] == want and len(lines) == 2,
       (len(got), lines))
    rows = [[None, 1.0, 1], [None, 2.0, 2], [2, 3.0, 3]]        # the second gets the key 2 from the file
    got, lines = run(rows)
    ok("sink: a fid that the file has given away is replaced", [r[1:3] for r in got] == [r[1:] for r in rows]
       and len(lines) == 1, (got, lines))

    rows = [[i // 2 + 1, i * 0.5, i] for i in range(1200)]      # two merged layers: every fid twice
    file, by_file = run(rows, False)
    got, lines = run(rows)
    ok("sink: with every fid twice, the same table and message as in a GeoPackage file",
       got == file and lines == by_file and [r[1:3] for r in got] == [r[1:] for r in rows], (len(got), lines, by_file))
    rows = [[-5, 1.0, 1], [None, 2.0, 2], [1, 3.0, 3], [9, 4.0, 4], [None, 5.0, 5], [10, 6.0, 6], [2, 7.0, 7], [0, 8.0, 8]]
    file, by_file = run(rows, False)
    got, lines = run(rows)
    ok("sink: negative, missing and taken keys as in a GeoPackage file", got == file and lines == by_file,
       (got, file, lines, by_file))

    size, many = getattr(writer, "_BatchWriter", None), [[i, 1.0, i] for i in range(1, 4502)]
    many[4400][0] = 7
    got, lines = run(many)
    ok("sink: several batches", size is not None and len(many) > 2 * size.COUNT
       and [r[2] for r in got] == [r[2] for r in many] and len(lines) == 1, (len(got), lines))

    class Broken:
        def addFeature(self, *_):  # noqa: N802 - QGIS API
            return True

        def flushBuffer(self):  # noqa: N802
            return False

        def lastError(self):  # noqa: N802
            return "disk full"

    for dest in ("C:/out/x.gpkg", database(folder)[1], "postgis:dbname='x' table=\"s\".\"t\" (geom)"):
        said = ""
        try:
            w = writer.sink_writer(Broken(), fields, {"OUT": dest}, "OUT", context)
            for f in features([[1, 1.0, 1], [2, 1.0, 1]]):
                w.store(f)
            w.report("out")
        except error as exc:
            said = str(exc)
        ok(f"sink: what the destination does not take is an error ({dest[:8]})", "disk full" in said, said)
