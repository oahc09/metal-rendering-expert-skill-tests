# Independent public acceptance

The harness drives the production command line as an external process. No implementation modules are imported. Run `python3 run.py --suite host --skill /path/to/metal-rendering-expert-skill` once both topic branches are checked out.

Checks in this repository are public regression cases, not private blind answers. A green host replay is not evidence of Metal compilation, GPU output or release eligibility.

PR03 adds Linux C++17 mirror measurements. Host suite additionally requires a working `c++` compiler and runs `abi_tile.py` through the public command line. Measurements are not Apple SDK compilation. The hardware suite remains BLOCKED.
