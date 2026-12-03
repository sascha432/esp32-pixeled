#pragma once

// The host tests build the development code as well (the script disassembler, the network's test
// hooks): it is only in the firmware with CONFIG_PX_DEV_CONSOLE (tools/build.py --dev).
#define CONFIG_PX_DEV_CONSOLE 1
