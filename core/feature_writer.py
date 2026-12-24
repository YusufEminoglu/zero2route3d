# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Yusuf Eminoğlu (Geophilo)
"""Writes features without losing any (from zero2kit).

``addFeatures`` and ``addFeature`` return False when a value does not fit its field (text in a number field, a
number too large, a key used twice). The memory provider then stops: it leaves out that feature and all after it.
The functions here check the result, leave only the refused value empty and report it.

    write_features(layer, feats, feedback)                          # a layer

    writer = sink_writer(sink, fields)                              # a Processing sink
    for ...: writer.store(feat)
    writer.report("Output", feedback)
"""
from __future__ import annotations

from qgis.core import Qgis, QgsFeature, QgsFeatureSink, QgsGeometry, QgsMessageLog, QgsProcessingException, QgsVectorLayer


class FeatureWriter:
    """Stores every feature through ``add`` (a function that returns True when the feature was stored)."""

    def __init__(self, fields, add):
        self.fields, self.add = fields, add
        self.emptied, self.no_geometry = {}, 0
        self._probe = None

    def _refused(self, attrs) -> list:
        """Positions of the values a field cannot hold, tried one by one on a table with the same fields."""
        if self._probe is None:
            self._probe = QgsVectorLayer("None", "probe", "memory")
            self._probe.dataProvider().addAttributes(self.fields.toList())
            self._probe.updateFields()
        out = []
        for j, v in enumerate(attrs):
            f = QgsFeature(self._probe.fields())
            f.setAttribute(j, v)
            if not self._probe.dataProvider().addFeatures([f])[0]:
                out.append(j)
        return out

    def store(self, feat) -> None:
        if self.add(feat):
            return
        attrs = list(feat.attributes())[:self.fields.count()]
        bad = self._refused(attrs)
        tries = [bad] if bad else []
        tries += [bad + [j] for j, v in enumerate(attrs) if j not in bad and not _is_null(v)]
        for drop_geometry in (False, True):
            for empty in ([[], *tries] if drop_geometry else tries):
                f = QgsFeature(feat)
                f.setAttributes([None if j in empty else v for j, v in enumerate(attrs)])
                if drop_geometry:
                    f.setGeometry(QgsGeometry())
                if self.add(f):
                    for j in empty:
                        name = self.fields.at(j).name()
                        self.emptied[name] = self.emptied.get(name, 0) + 1
                    self.no_geometry += drop_geometry
                    return
        raise QgsProcessingException("A feature could not be written to the output, not even without its values.")

    def report(self, name, feedback=None) -> list:
        """Send one line per field with refused values to the message log and ``feedback``; returns the lines."""
        lines = [f"{n} value(s) of the field '{field}' could not be stored in '{name}' and were left empty."
                 for field, n in self.emptied.items()]
        if self.no_geometry:
            lines.append(f"{self.no_geometry} feature(s) of '{name}' were stored without their geometry.")
        feedback = getattr(feedback, "feedback", feedback)      # a progress.Step holds the real one
        for line in lines:
            QgsMessageLog.logMessage(line, "02Route 3D", Qgis.MessageLevel.Warning)
            if hasattr(feedback, "pushWarning"):
                feedback.pushWarning(line)
        return lines


def sink_writer(sink, fields) -> FeatureWriter:
    """A writer for a Processing sink; ``fields`` are the fields the sink was made with."""
    fast, add = QgsFeatureSink.Flag.FastInsert, sink.addFeature      # looked up once: this runs per feature
    return FeatureWriter(fields, lambda f: add(f, fast))


def _is_null(value) -> bool:
    return value is None or (hasattr(value, "isNull") and value.isNull())


def write_features(layer: QgsVectorLayer, feats: list, feedback=None) -> list:
    """Append new features to a layer, all of them; returns the report lines (empty when nothing was refused)."""
    dp = layer.dataProvider()
    before = layer.featureCount()
    lines = []
    ok, out = dp.addFeatures(feats)
    if not ok:
        writer = FeatureWriter(layer.fields(), lambda f: dp.addFeatures([f])[0])
        # The memory provider stops at the refused feature. A GeoPackage takes back the whole batch. Other files
        # keep the rest, and the refused features have no id (the smallest 64-bit number).
        stored = layer.featureCount() - before
        left = feats[stored:]
        if stored and dp.name() != "memory":
            left = [f for f, o in zip(feats, out) if o.id() == -2 ** 63]
        for f in left:
            writer.store(f)
        lines = writer.report(layer.name(), feedback)
    stored = layer.featureCount() - before
    if stored != len(feats):
        raise QgsProcessingException(f"Only {stored} of {len(feats)} features were written to '{layer.name()}'.")
    return lines
