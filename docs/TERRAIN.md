# Local terrain geometry and altitude layers

## Run the exported viewer

```sh
python3 -m sdk.landscape --client "$CLIENT" --archive "$ARCHIVE"
timeout 45s python3 -IB tools/check_landscape_view.py --client "$CLIENT" --display --controls
timeout 45s python3 -IB tools/check_landscape_view.py --client "$CLIENT" --display --controls --archive "$ARCHIVE"
```

The Python launcher opens only the two named LND entries. User data is staged temporarily outside Git. It builds RGBA tiles for distant viewing with Pillow's DDS/BC2 decoder. `--profile ci` starts with the second profile and applies selected mods only there. Without an archive the launch uses the original SDK test block. 1/2 or the two buttons switch surfaces. Click for coordinates, drag to orbit, use right drag or Shift to pan, scroll to zoom, T for overhead, R or Home to reset, H to toggle the controls and Esc to exit. Alpha masking affects presentation. Selection includes the full mesh, including masked areas. Dry placement remains a separate filter.

The transient BWVIEW01 format has a 32-byte little-endian header with eight ASCII magic bytes, version 7/8, vertex count, face count, dry sample count, atlas width and height as six uint32 fields. Sections are float32 XYZ positions, uint32 triangle triplets, uint32 vertex/altitude pairs, tightly packed RGBA8 and the 32-byte SHA-256 digest of all preceding bytes. The presentation verifies sizes, digest, winding, index bounds, every dry vertex height, and exact round-trip storage through ArrayMesh. A TriangleMesh built from the same faces supplies ray hits. Three projected centroids use a 0.001 unit float32 tolerance. This tests picking accuracy on the rendered surface, without asserting a match to another application's camera. [Godot ray queries](https://docs.godotengine.org/en/stable/classes/class_trianglemesh.html#class-trianglemesh-method-intersect-ray) expose the intersected face and position.

The optional control check needs KDE Wayland, Xwayland, xdotool and ImageMagick. It confines input and pixel comparison to the test process on an isolated display. Omit both flags to check headless import only.

The public Python API reads geometry and constructs one indexed triangle surface. The renderer, vertical picking and altitude queries use its vertices and ordered faces. The [placement editor](../mods/terrain.py) keeps its existing filter and remains usable by itself. A separate [presentation adapter](../sdk/landscape.py) handles the selected local archive and distant texture pages. The [SDK](../sdk/README.md) handles data packages, conflicts, profiles and activation.

## Start with one original block

From the repository root, run these commands with Python 3.10+ and a fresh output directory. This example needs only the Python standard library. The synthetic block has 256 cells, a 10-unit step, and an absolute origin of X 160 and Z 320.

```sh
work=$(mktemp -d)
python3 -m sdk create-terrain --id org.example.ground --author Ana --license LicenseRef-Unassigned --set x160_z320=20 -o "$work/Ground"
python3 -m sdk create-terrain --id org.example.raised --author Ana --license LicenseRef-Unassigned --patch org.example.ground --set x160_z320=50 --set x170_z320=35 -o "$work/Raised"
python3 -m sdk pack "$work/Raised" -o "$work/Layer.zip"
python3 -m sdk preview --profile bw120 --inspect sample.terrain "$work/Layer.zip" "$work/Ground"
```

The preview should report `org.example.ground` as the original provider and `org.example.raised` as the owner of both final values. For a graphical check set `CLIENT` to the path of a trusted exported application with the terrain adapter.

```sh
python3 -m sdk.landscape --client "$CLIENT" --profile bw120 --mod "$work/Ground" --mod "$work/Layer.zip"
```

Omit the ZIP to restore the prior surface. Launch again to apply changes. Each active package must target only `sample.terrain` in this viewer. Use `--archive` only with the separately supplied local archive. Reading the distant texture pages also needs Pillow with DDS support.

### Write and inspect a layer

A package layer contains one change with ID `sample.terrain`. A field such as `x160_z320` names an absolute X,Z sample. Write coordinates in decimal without leading zeroes, from 0 through 5110 in multiples of 10. Assign an integer altitude byte from 0 through 255. Values are absolute. The host rejects points outside the selected surface, including holes and vertices belonging only to an outer rim.

Use `add` for the initial layer, `patch` to modify individual samples, `replace` to replace all overrides or `disable` to remove the layer. The placement mask and diagonal flags stay fixed. A modified height may still change placement eligibility through the minimum altitude. Two patches on different points combine. Competing values at the same point require a choice such as `--choose sample.terrain.x160_z320=org.example.raised`. Keep the original ZIPs and record the selected choices to restore the same layer later.

The following example works independently of the graphical client.

```python
from sdk import terrain

base = terrain.synthetic()
surface = base.geometry(terrain.coordinates({"x160_z320": 50}))
hit = surface.pick(160, 320)
assert hit.position == (160, 33.5, 320)
assert surface.height(160, 320) == 33.5
assert base.geometry().height(160, 320) == 13.4
assert surface.height(0, 0) is None
```

For an existing package set, use `packages.resolve(paths, profile, choices)["objects"].get("sample.terrain", {})` as the argument to `terrain.coordinates`. A disabled layer yields an empty override mapping. To generate a layer from Python, call `packages.create_terrain(dest, package_id, fields, author=..., license=..., patch=...)`. Omit `patch` for the initial provider.

## Geometry contract

- `terrain.decode(data)` accepts LND bytes or a bytearray. It checks the block directory, absolute origins, texture spans, stride and geometry boundaries. It retains each authoritative 16 × 16 cell grid, ignoring duplicate seam samples. The geometry reader has a 16 MiB input budget, up to 256 texture spans and 255 numbered blocks. Other LND sections remain outside its validation scope.
- `terrain.synthetic()` creates one original test block. `Terrain.cells` is a read-only mapping from absolute X,Z points to samples with byte-valued `altitude` and `flags`. `Terrain.geometry(overrides)` creates a fresh surface. Each corner has one owner across a block boundary. A missing neighbor supplies a zero-height rim, and no new cells fill the absent region.
- `Geometry.vertices` stores absolute XYZ triples. Y equals the byte times 0.67. `Geometry.triangles` stores triples of zero-based vertex indices, with positive Y winding. A clear flag bit 7 joins the low-X low-Z corner to the high-X high-Z corner. A set bit joins the other two corners. Both triangles remain available over masked regions.
- `Geometry.pick(x,z)` returns the triangle index, its owning cell, interpolated XYZ position and barycentric weights in face order. `Geometry.height(x,z)` returns the Y coordinate of this same vertical hit. Both return `None` outside the surface. The positive-side owner wins shared edges. A diagonal belongs to the first face within a barycentric roundoff allowance of 1e-12.
- `Geometry.dry_cells` maps placement-eligible X,Z points to raw altitude bytes. Eligibility requires an altitude of at least five and clear flag bits 4 through 6. This is separate from mesh visibility. Height interpolation uses the actual triangle plane even when the editor would refuse placement.

## Regression and private checks

```sh
timeout 35s python3 -m unittest discover -s tests -p 'test_sdk_terrain.py' -v
timeout 35s python3 -m unittest discover -s tests -p 'test_landscape.py' -v
```

The first suite creates original data in memory. It checks a deliberately stale seam, both sides of both diagonal types, the edges and gaps of the mesh, masked cells, editor compatibility, malformed inputs, package conflicts, rollback and deliberate corruption of a generated GLB. The second suite checks the presentation adapter.

With the [exported client](../runtime/README.md), run `timeout 45s python3 -IB tools/check_landscape_view.py --client "$CLIENT" --display --controls`. In verification mode the viewport must keep a consistent size for 100 ms within a two-second budget. A change during the three draws fails separately. The client compares all bytes of the first frame with the return frame in memory. This checks repeatability on one renderer and one display. It cannot measure similarity to the original game. Keep the pointer clear of the window controls during the comparison.

For a separate private check, set `ARCHIVE` to the supplied ZIP and `MODELS` to the private GLB folder. The checker reads the companion report beside that folder in `../report/terrain.json`. Use `--report PATH` for a separate location. Keep every original, derivative and output outside source control.

```sh
timeout 45s python3 -IB tools/check_terrain.py "$ARCHIVE" --models "$MODELS"
```

The checker requires matching LND and GLB digests for each profile. It compares all face indices and vertex X,Z coordinates exactly, including order and winding. The Python altitude query must equal 0.67 times the editor byte at every dry point. The absolute GLB Y tolerance is 0.00001 world units for float32 storage. Every projected triangle centroid must select the original face and reproduce its height within 0.000000001 world units. The checker emits separate profile metrics. It does not evaluate textures, gameplay, scripts, reference camera behavior or player acceptance.
