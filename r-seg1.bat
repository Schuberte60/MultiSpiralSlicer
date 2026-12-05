$env:PYTHONPATH = "$PWD\src"

.\.venv\Scripts\python.exe -m multispiral_slicer `
  .\examples\r-seg1a.stl `
  --layered-print `
  --sleeve-print `
  --sleeve-height 5.0 `
  --sleeve-wall-thickness 1.2 `
  --sleeve-clearance 0.5 `
  --walls 3 `
  --line-width 0.4 `
  --layer-height 0.2 `
  --first-layer-height 0.2 `
  --bottom-thickness 0 `
  --infill-density 0 `
  --top-layers 0 `
  --brim-outside 6 `
  --brim-inside 2 `
  --brim-spacing 0.45 `
  --gcode-output .\output\r-seg1a_A250.gcode `
  --bed-temperature 55 `
  --nozzle-temperature 205 `
  --fan-percent 100 `
  --retract-length 0.8 `
  --travel-z-lift 0.6 `
  --z-hop 0 `
  --gcode-origin 195.578441 93.533333 0