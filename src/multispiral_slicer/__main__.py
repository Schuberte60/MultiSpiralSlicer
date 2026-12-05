import sys

if "--multi-vase" in sys.argv[1:]:
    from .multivase import main
else:
    from .geometry import main
raise SystemExit(main())
