# DDR reuse on the CPH2645 .500

**Keep fresh DDR allocation for firmware switches.** The [stock diagnostic](../../logs/kiwi-stock-memory-500.txt) reported 7,536,640 bytes (0x730000) for firmware and 8,454,144 bytes (0x810000) for calibration. The [S23 port's helper](https://github.com/dtechterminal/s23-ultra-tweaks/blob/c08e38526512ef07d2a64e9b3aa48965f4d94cd6/src/mhifix/mhifix.c#L44-L45) lists the same DDR size for the S24 firmware. In the [first Wi-Fi-only trial](../../logs/kiwi-wifi-round-trip-500.txt) the Samsung firmware reported the same sizes on the 13R. Both switches used fresh DDR. The trial did not test reuse.

## Why the timing matters

1. During startup the [QMI callback](../../source/vendor/vendor/qcom/opensource/wlan/platform/cnss2/qmi.c#L2868) copies the incoming segment types and sizes into the existing descriptors. It leaves previously allocated addresses in place.
2. The [event handler](../../source/vendor/vendor/qcom/opensource/wlan/platform/cnss2/main.c#L2862) calls the [PCI allocator](../../source/vendor/vendor/qcom/opensource/wlan/platform/cnss2/pci.c#L4884). The allocator skips any segment with an existing virtual address. It does not compare the new requested size with the original allocation.
3. The [QMI response](../../source/vendor/vendor/qcom/opensource/wlan/platform/cnss2/qmi.c#L464) returns the physical address and current size field. The [segment query](../../source/vendor/vendor/qcom/opensource/wlan/platform/cnss2/main.c#L429) reads those same fields. A post-start query cannot prove the capacity of a retained buffer.

The [host test](../../tests/test_kiwi_cache.c) compiles the request update and allocator from the OnePlus sources using simulated DMA. It exercises the measured stock size and a synthetic request 4 KiB larger. With retained DDR, the allocator does no work in either case. With the descriptor cleared by the helper, it requests the correct size in both cases. The calibration pointer stays unchanged. Run `python3 tests/test_runtime.py` to reproduce the checks.

## Limits of the first trial

The helper already leaves the MHI image tables in place after checking their capacity. The cached PHY needs a reload because the files differ despite having equal length. Fresh DDR allocation avoids trusting the old capacity, but can fail under memory pressure. It also leaves the OnePlus calibration buffer in place, so a change in the donor's calibration size or segment order remains a risk. Mode 2 runs after startup and cannot protect the first request.

The Samsung QMI identity and cached PHY checks passed twice. The restored stock pair passed its final check. This establishes one successful round trip. A robust general reuse implementation would track each allocation's size and type independently and check incoming requests inside CNSS before responding to firmware. The current standalone helper cannot enforce that ordering.

## Isolated Wi-Fi trial

Run `python3 scripts/prepare_wifi_trial.py` on the build host to prepare [the temporary trial archive](../../out/kiwi-wifi-trial.tar). The script pins the v0.3.0 ZIP digest, includes only the radio scripts, helper, KIWI driver and two firmware files, and removes the Wonder startup path. It makes no ADB calls. This archive has no installer or boot hooks. Its diagnostic uses the installed module's lock and fault markers. The offline suite simulates the trial entry point, including refusal on a changed payload or reboot marker, recovery from a partial mount and lockout on failed donor verification.
