"""Processing algorithm for Multi-Criteria Raster Cost Surface Generation."""
from __future__ import annotations

import math
from typing import Any, Dict, List

from qgis.core import (
    Qgis,
    QgsCoordinateTransformContext,
    QgsDistanceArea,
    QgsPointXY,
    QgsProcessingAlgorithm,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProcessingFeedback,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterDestination,
    QgsProcessingParameterRasterLayer,
    QgsRasterBandStats,
    QgsRasterBlock,
    QgsRasterFileWriter,
)

from ..core.ahp_engine import AHPEngine
from ..core.terrain_grid import slope_percent_grid

# Qgis.RasterBandStatistic arrived in QGIS 3.40; older releases only have the
# QgsRasterBandStats flags.
if hasattr(Qgis, "RasterBandStatistic"):
    _MIN_MAX_STATS = Qgis.RasterBandStatistic.Min | Qgis.RasterBandStatistic.Max
else:
    _MIN_MAX_STATS = QgsRasterBandStats.Stats.Min | QgsRasterBandStats.Stats.Max


# A slope range below this many percentage points is rounding of the elevations (32-bit floats).
_MIN_SLOPE_RANGE = 0.001


def _heights(block, width: int, height: int):
    """Elevations of a raster block as a numpy array; NaN where the raster has no data."""
    import numpy as np

    # A block without a no-data value can still carry a mask, which is only readable cell by cell.
    masked = not block.hasNoDataValue() and block.hasNoData()
    no_data = block.noDataValue() if block.hasNoDataValue() else None
    empty = [(r, c) for r in range(height) for c in range(width) if block.isNoData(r, c)] if masked else []
    if not block.convert(Qgis.DataType.Float64):
        raise QgsProcessingException("The elevation raster could not be read as numbers.")
    heights = np.frombuffer(bytes(block.data()), dtype=np.float64).reshape(height, width).copy()
    if no_data is not None:
        heights[heights == no_data] = np.nan
    for r, c in empty:
        heights[r, c] = np.nan
    return heights


def _slope_grid(layer, block, feedback):
    """Slope in percent of every DEM cell (None when cancelled); cell size on the ellipsoid, row by row."""
    width, height, extent = layer.width(), layer.height(), layer.extent()
    if width < 2 or height < 2:
        raise QgsProcessingException("The elevation raster needs at least 2 x 2 cells for a slope.")
    cell_x, cell_y = extent.width() / width, extent.height() / height
    ruler = QgsDistanceArea()
    ruler.setSourceCrs(layer.crs(), QgsCoordinateTransformContext())
    ruler.setEllipsoid(layer.crs().ellipsoidAcronym() or "NONE")
    x = extent.center().x()
    dx_m, dy_m = [], []
    for row in range(height):
        y = extent.yMaximum() - (row + 0.5) * cell_y
        dx_m.append(ruler.measureLine(QgsPointXY(x - cell_x / 2, y), QgsPointXY(x + cell_x / 2, y)))
        dy_m.append(ruler.measureLine(QgsPointXY(x, y - cell_y / 2), QgsPointXY(x, y + cell_y / 2)))
    if not all(math.isfinite(v) and v > 0 for v in dx_m + dy_m):
        raise QgsProcessingException("The cell size of the elevation raster cannot be measured in metres.")
    return slope_percent_grid(_heights(block, width, height), dx_m, dy_m, feedback.isCanceled)


class MultiCriteriaCostSurfaceAlgorithm(QgsProcessingAlgorithm):
    """Generates a normalized multi-criteria friction (impedance) raster."""

    INPUT_DEM = "INPUT_DEM"
    INPUT_LST = "INPUT_LST"
    INPUT_GREEN = "INPUT_GREEN"
    WEIGHT_SLOPE = "WEIGHT_SLOPE"
    WEIGHT_HEAT = "WEIGHT_HEAT"
    WEIGHT_GREEN = "WEIGHT_GREEN"
    OUTPUT = "OUTPUT"

    def createInstance(self) -> QgsProcessingAlgorithm:
        return MultiCriteriaCostSurfaceAlgorithm()

    def name(self) -> str:
        return "mcda_cost_surface"

    def displayName(self) -> str:
        return "MCDA Multi-Criteria Friction Surface"

    def group(self) -> str:
        return "3D Mobility & Routing"

    def groupId(self) -> str:
        return "route3d"

    def tags(self) -> List[str]:
        return [
            "cost surface", "mcda", "ahp", "raster", "impedance", "resistance",
            "slope", "heat", "dem", "saaty", "friction",
        ]

    def shortHelpString(self) -> str:
        return (
            "Combines up to three real input rasters -- slope (computed from the elevation "
            "model), land surface temperature, and a vegetation index -- into a single normalized friction "
            "surface ranging from 0.0 (easiest to traverse) to 1.0 (hardest).\n\n"
            "Criterion weights are entered on the Saaty 1-9 scale and resolved through "
            "an AHP pairwise matrix. The consistency ratio is reported in the log and "
            "the run is rejected when CR exceeds 0.10.\n\n"
            "At least one input raster is required. Only the supplied criteria "
            "contribute: a missing layer is dropped from the weighting rather than "
            "replaced by an assumed value. Cells without data, NaN included, are left out; "
            "beside such a cell and along the edge the slope is taken to the one neighbour "
            "that has a height. All inputs must share the same CRS, extent "
            "and pixel grid."
        )

    def initAlgorithm(self, config: Dict[str, Any] = None) -> None:
        self.addParameter(
            QgsProcessingParameterRasterLayer(
                self.INPUT_DEM,
                "Elevation (DEM) Layer",
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterRasterLayer(
                self.INPUT_LST,
                "Thermal (LST) Surface Layer",
                optional=True,
            )
        )
        self.addParameter(
            QgsProcessingParameterRasterLayer(
                self.INPUT_GREEN,
                "Greenery (NDVI) Layer",
                optional=True,
            )
        )
        for key, label, default in (
            (self.WEIGHT_SLOPE, "Slope Weight (Saaty 1-9)", 5.0),
            (self.WEIGHT_HEAT, "Heat Avoidance Weight (Saaty 1-9)", 3.0),
            (self.WEIGHT_GREEN, "Green Preference Weight (Saaty 1-9)", 2.0),
        ):
            self.addParameter(
                QgsProcessingParameterNumber(
                    key,
                    label,
                    type=QgsProcessingParameterNumber.Type.Double,
                    defaultValue=default,
                    minValue=1.0,
                    maxValue=9.0,
                )
            )
        self.addParameter(
            QgsProcessingParameterRasterDestination(
                self.OUTPUT,
                "Multi-Criteria Friction Surface",
            )
        )

    def processAlgorithm(
        self,
        parameters: Dict[str, Any],
        context: QgsProcessingContext,
        feedback: QgsProcessingFeedback,
    ) -> Dict[str, Any]:
        dem = self.parameterAsRasterLayer(parameters, self.INPUT_DEM, context)
        lst = self.parameterAsRasterLayer(parameters, self.INPUT_LST, context)
        green = self.parameterAsRasterLayer(parameters, self.INPUT_GREEN, context)

        criteria: List[Any] = []
        if dem is not None:
            criteria.append(
                ("slope", dem, self.parameterAsDouble(parameters, self.WEIGHT_SLOPE, context))
            )
        if lst is not None:
            criteria.append(
                ("heat", lst, self.parameterAsDouble(parameters, self.WEIGHT_HEAT, context))
            )
        if green is not None:
            criteria.append(
                ("green", green, self.parameterAsDouble(parameters, self.WEIGHT_GREEN, context))
            )

        if not criteria:
            raise QgsProcessingException(
                "Supply at least one input raster. A friction surface cannot be "
                "derived from weights alone."
            )

        reference = criteria[0][1]
        width = reference.width()
        height = reference.height()
        extent = reference.extent()
        if width <= 0 or height <= 0:
            raise QgsProcessingException("The reference raster reports an empty pixel grid.")

        for name, layer, _weight in criteria[1:]:
            if layer.width() != width or layer.height() != height:
                raise QgsProcessingException(
                    "The '{0}' raster is {1}x{2} but the reference raster is {3}x{4}. "
                    "Align the inputs (same CRS, extent and resolution) before "
                    "combining them.".format(name, layer.width(), layer.height(), width, height)
                )
            if layer.crs() != reference.crs():
                raise QgsProcessingException(
                    "The '{0}' raster is in {1} but the reference raster is in {2}. "
                    "Reproject first.".format(name, layer.crs().authid(), reference.crs().authid())
                )

        weights = self._ahp_weights([(name, w) for name, _layer, w in criteria], feedback)

        blocks = {
            name: layer.dataProvider().block(1, extent, width, height)
            for name, layer, _w in criteria
        }
        # The slope criterion is the slope, not the elevation: a flat plateau is easy to cross.
        slopes = None
        if dem is not None:
            slopes = _slope_grid(dem, blocks["slope"], feedback)
            if slopes is None:
                return {}

        # Per-criterion min/max come from the real band statistics, so normalization
        # reflects the actual data instead of an assumed value range. This is what
        # made a Kelvin or scaled-integer raster clamp to 1.0 everywhere before.
        ranges: Dict[str, Any] = {}
        for name, layer, _w in criteria:
            if name == "slope":
                known = slopes[slopes == slopes]  # without the empty cells (NaN)
                if known.size == 0:
                    raise QgsProcessingException("The elevation raster holds no usable heights.")
                lo, hi = float(known.min()), float(known.max())
                if hi - lo < _MIN_SLOPE_RANGE:
                    raise QgsProcessingException(
                        "The slope of the elevation raster is the same everywhere "
                        "({0:.2f}%), so it cannot rank the cells. Leave the DEM out to "
                        "combine the other criteria.".format(lo)
                    )
                ranges[name] = (lo, hi)
                continue
            stats = layer.dataProvider().bandStatistics(1, _MIN_MAX_STATS)
            lo, hi = float(stats.minimumValue), float(stats.maximumValue)
            if not math.isfinite(lo) or not math.isfinite(hi) or hi <= lo:
                raise QgsProcessingException(
                    "The '{0}' raster has no usable value range "
                    "(min={1}, max={2}).".format(name, lo, hi)
                )
            ranges[name] = (lo, hi)

        out_path = self.parameterAsOutputLayer(parameters, self.OUTPUT, context)
        writer = QgsRasterFileWriter(out_path)
        provider = writer.createOneBandRaster(
            Qgis.DataType.Float32, width, height, extent, reference.crs()
        )
        if provider is None or not provider.isValid():
            raise QgsProcessingException(
                "Could not create the output raster at {0}.".format(out_path)
            )
        provider.setNoDataValue(1, -9999.0)

        out_block = QgsRasterBlock(Qgis.DataType.Float32, width, 1)
        for row in range(height):
            if feedback.isCanceled():
                break
            slope_row = slopes[row].tolist() if slopes is not None else []
            for col in range(width):
                total = 0.0
                covered = 0.0
                for name, _layer, _w in criteria:
                    block = blocks[name]
                    if name == "slope":
                        cell = slope_row[col]
                    elif block is None or block.isNoData(row, col):
                        cell = None
                    else:
                        cell = float(block.value(row, col))
                    # A raster can hold NaN without declaring it as its no-data value.
                    if cell is None or not math.isfinite(cell):
                        continue
                    lo, hi = ranges[name]
                    value = (cell - lo) / (hi - lo)
                    value = max(0.0, min(1.0, value))
                    # Vegetation lowers friction; slope and heat raise it.
                    if name == "green":
                        value = 1.0 - value
                    total += value * weights[name]
                    covered += weights[name]
                if covered <= 0.0:
                    # No criterion covered this pixel: NoData, not a neutral score.
                    out_block.setValue(0, col, -9999.0)
                else:
                    out_block.setValue(0, col, total / covered)
            provider.writeBlock(out_block, 1, 0, row)
            feedback.setProgress(int((row / max(1, height)) * 100.0))

        provider.setEditable(False)
        return {self.OUTPUT: out_path}

    def _ahp_weights(
        self,
        criteria: List[Any],
        feedback: QgsProcessingFeedback,
    ) -> Dict[str, float]:
        """Resolve Saaty importance scores into AHP weights, rejecting inconsistency."""
        names = [name for name, _score in criteria]
        if len(names) == 1:
            return {names[0]: 1.0}

        engine = AHPEngine(names)
        for index, (name_a, score_a) in enumerate(criteria):
            for name_b, score_b in criteria[index + 1:]:
                ratio = (score_a / score_b) if score_b else 1.0
                engine.set_pairwise_comparison(name_a, name_b, ratio)

        result = engine.calculate()
        feedback.pushInfo(
            "AHP consistency ratio: {0:.4f} (index {1:.4f})".format(
                result.consistency_ratio, result.consistency_index
            )
        )
        if not result.is_consistent:
            raise QgsProcessingException(
                "The supplied weights are not internally consistent "
                "(CR={0:.3f} > 0.10). Adjust them and re-run.".format(result.consistency_ratio)
            )
        for name, weight in result.weights.items():
            feedback.pushInfo("  weight[{0}] = {1:.4f}".format(name, weight))
        return dict(result.weights)
