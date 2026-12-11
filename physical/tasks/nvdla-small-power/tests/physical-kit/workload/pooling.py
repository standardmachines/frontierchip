"""Program the independent PDP read engine and check all signed 2×2 max-pooling outputs."""

from pathlib import Path

from convolution import FEATURE, OUTPUT, control_trace, register_map

CASE = "pdp_28x28x8_2x2_max_int8_0"
# NHWC with exactly one eight-byte nv_small channel atom per pixel.
PIXELS = bytes((17 * i + 61 * (i // 8) + 43) % 256 for i in range(4 * 4 * 8))


def expected_output(pixels: bytes) -> bytes:
    if len(pixels) != 4 * 4 * 8:
        raise ValueError("expected four rows of four eight-channel pixels")
    signed = [v if v < 128 else v - 256 for v in pixels]
    return bytes(
        max(
            signed[((2 * y + dy) * 4 + 2 * x + dx) * 8 + c]
            for dy in range(2)
            for dx in range(2)
        )
        & 255
        for y in range(2)
        for x in range(2)
        for c in range(8)
    )


def make_trace(source: Path, pixels: bytes = PIXELS) -> tuple[bytes, bytes]:
    expected = expected_output(pixels)
    regs = register_map(source, ("GLB", "PDP", "PDP_RDMA"))
    writes = {}
    for unit in ("NVDLA_PDP", "NVDLA_PDP_RDMA"):
        for name, val in {
            "D_DATA_CUBE_IN_WIDTH": 3,
            "D_DATA_CUBE_IN_HEIGHT": 3,
            "D_DATA_CUBE_IN_CHANNEL": 7,
            "D_SRC_BASE_ADDR_LOW": FEATURE,
            "D_SRC_LINE_STRIDE": 32,
            "D_SRC_SURFACE_STRIDE": 128,
            "D_POOLING_PADDING_CFG": 0,
        }.items():
            writes[f"{unit}.{name}_0"] = val
    for name, val in {
        "D_DATA_CUBE_OUT_WIDTH": 1,
        "D_DATA_CUBE_OUT_HEIGHT": 1,
        "D_DATA_CUBE_OUT_CHANNEL": 7,
        "D_DST_BASE_ADDR_LOW": OUTPUT,
        "D_DST_LINE_STRIDE": 16,
        "D_DST_SURFACE_STRIDE": 32,
        "D_POOLING_KERNEL_CFG": 0x110101,
        "D_OPERATION_MODE_CFG": 0x11,
    }.items():
        writes[f"NVDLA_PDP.{name}_0"] = val
    writes["NVDLA_PDP_RDMA.D_POOLING_KERNEL_CFG_0"] = 0x11
    return control_trace(
        source, CASE, regs, writes, [(FEATURE, pixels)], expected, 1 << 4
    ), expected
