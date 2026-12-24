# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Yusuf Eminoğlu (Geophilo)
"""Writes features without losing any (from zero2kit).

``addFeatures`` and ``addFeature`` return False when a value does not fit its field (text in a number field, a
number too large, a key used twice). The memory provider then stops: it leaves out that feature and all after it.
The functions here check the result, leave only the refused value empty and report it.
A database destination (``ogr:dbname=...``, "Save to GeoPackage") is filled in batches: ``addFeature`` returns True
and the refusal comes at the flush, which takes back the whole batch. ``report`` therefore ends the writing: call it
after the last ``store``; it raises an error when features are missing.

    write_features(layer, feats, feedback)                          # a layer

    writer = sink_writer(sink, fields, parameters, name, context)   # the sink of the output parameter ``name``
    for ...: writer.store(feat)
    writer.report("Output", feedback)
"""
from __future__ import annotations

import re

from qgis.core import (Qgis, QgsFeature, QgsFeatureSink, QgsGeometry, QgsMessageLog, QgsProcessingException,
                       QgsProcessingOutputLayerDefinition, QgsProperty, QgsVectorLayer)


class FeatureWriter:
    """Stores every feature through ``add`` (a function that returns True when the feature was stored)."""

    def __init__(self, fields, add, sink=None):
        self.fields, self.add, self.sink = fields, add, sink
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
        raise QgsProcessingException(self._error("A feature could not be written to the output, not even without its values."))

    def _error(self, text) -> str:
        reason = self.sink.lastError() if self.sink is not None else ""
        return f"{text} {reason}".strip()

    def finish(self) -> None:
        """Write what the sink still holds; an error when it does not take it."""
        if self.sink is not None and not self.sink.flushBuffer():
            raise QgsProcessingException(self._error("The output could not be written completely."))

    def report(self, name, feedback=None) -> list:
        """End the writing (see ``finish``) and send one line per field with refused values to the message log and
        ``feedback``; returns the lines."""
        self.finish()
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


class _BatchWriter(FeatureWriter):
    """For destinations that QGIS fills in batches. It flushes its own batches, so a refusal can be traced.

    A GeoPackage takes back the whole refused batch: the batch is halved until the refused feature is alone, and that
    one is stored like in ``FeatureWriter``. For other databases nothing is known about the rest of the batch, so a
    refusal is an error there.
    """
    COUNT, BYTES = 2000, 32_000_000      # QGIS itself flushes at 100 MB; a batch must stay below that

    def __init__(self, fields, sink, geopackage):
        super().__init__(fields, lambda f: self._write([f]), sink)
        self.geopackage = geopackage
        self.batch, self.size = [], 0
        names = [f.name().lower() for f in fields]
        self.key = names.index("fid") if geopackage and "fid" in names else -1
        self.keys, self.top = set(), 0

    def _write(self, feats) -> bool:
        ok = True
        for f in feats:
            ok = self.sink.addFeature(f, QgsFeatureSink.Flag.FastInsert) and ok
        return self.sink.flushBuffer() and ok

    def store(self, feat) -> None:
        feat = QgsFeature(feat)
        if self.key >= 0:
            self._check_key(feat)
        self.batch.append(feat)
        self.size += feat.approximateMemoryUsage()
        if len(self.batch) >= self.COUNT or self.size >= self.BYTES:
            self._next_batch()

    def _check_key(self, feat) -> None:
        """Clear a key that is taken, before it costs a batch: common after merging layers. A feature without a key
        gets the highest number so far plus one from the file, and that one is taken then, too."""
        key = feat.attribute(self.key)
        if isinstance(key, int) and key in self.keys:
            feat.setAttribute(self.key, None)
            name = self.fields.at(self.key).name()
            self.emptied[name] = self.emptied.get(name, 0) + 1
            key = None
        if _is_null(key):
            key = self.top + 1
        if isinstance(key, int):
            self.keys.add(key)
            self.top = max(self.top, key)

    def _next_batch(self) -> None:
        feats, self.batch, self.size = self.batch, [], 0
        self._settle(feats)

    def _settle(self, feats) -> None:
        if not feats or self._write(feats):
            return
        if not self.geopackage:
            raise QgsProcessingException(self._error("The output could not be written completely."))
        if len(feats) == 1:
            super().store(feats[0])
        else:
            half = len(feats) // 2
            self._settle(feats[:half])
            self._settle(feats[half:])

    def finish(self) -> None:
        self._next_batch()
        super().finish()


def _destination(parameters, name, context) -> str:
    """The destination text of the output parameter ``name``; empty when features go to a layer that exists."""
    value = parameters.get(name)
    if isinstance(value, QgsProcessingOutputLayerDefinition):
        if value.useRemapping():
            return ""
        value = value.sink
    if isinstance(value, QgsProperty):
        value = value.valueAsString(context.expressionContext(), "")[0]
    return value if isinstance(value, str) else ""


def sink_writer(sink, fields, parameters, name, context) -> FeatureWriter:
    """A writer for the sink of the output parameter ``name``; ``fields`` are the fields the sink was made with."""
    text = _destination(parameters, name, context)
    if re.match(r".{3,}?:", text) and not text.startswith("memory:"):      # "provider:uri", as QGIS reads it
        return _BatchWriter(fields, sink, bool(re.match(r"ogr:dbname='[^']*\.gpkg'", text, re.IGNORECASE)))
    fast, add = QgsFeatureSink.Flag.FastInsert, sink.addFeature      # looked up once: this runs per feature
    return FeatureWriter(fields, lambda f: add(f, fast), sink)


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
