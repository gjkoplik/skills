# pondtools

Geometry helpers for small bodies of water: area, perimeter, volume and depth from pond outlines and bathymetry
grids.

```
pip install pondtools
```

```python
import pondtools

outline = pondtools.load_outline("pond.geojson")
pondtools.area(outline)       # square meters
pondtools.volume(outline, depth_grid)
```

Releases are tagged `vX.Y.Z` on GitHub at https://github.com/example/pondtools.
