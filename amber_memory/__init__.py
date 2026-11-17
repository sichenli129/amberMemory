"""amber_memory: the host around memory_system on the owner's PC.

memory_system/ is the portable store (standard library only). This package is
everything host-specific: where the runtime folder is (paths), the switches
(settings), the owner's timezone, how actors are built (identity), embedders,
the owner's command line (cli/), evaluations (bench/), and, from M2, the
always-on memory server.

Run the owner commands with:  python -m amber_memory <command>
"""
