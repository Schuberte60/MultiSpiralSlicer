# Release check – MultiSpiralSlicer 2.5.0

- Unit tests: 61 passed.
- Integration model: `examples/hubspin.stl`.
- STL topology: non-watertight; every generated layer slice was checked for closed discrete contours and non-empty material polygons. No automatic repair was performed.
- Layers: 197.
- Wall count: 3.
- Brim: 6 outside loops + 2 inside loops, spacing 0.45 mm, first layer only.
- PLA profile: bed 55 °C, nozzle 205 °C, fan 100%, retract 0.8 mm, Z-hop 0.0 mm.
- Output: `output/hubspin_a250_pla_205_55.gcode`.
- G-code: 76,069 lines; 74,085 extrusion moves.
- Bounds after origin transform: X 82.259..147.741 mm, Y 92.260..157.741 mm, Z 0.100..39.300 mm; within configured A250 volume.
- G-code static validation: passed.

Limitations: walls and brim are generated; interior infill and top skin are not implemented. Static validation is not a firmware simulation. Verify the generated job in Luban and supervise the first print.
