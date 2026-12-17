"""水印攻击/信道失真模拟库。

用于在本地基准评测中模拟水印经过常见图像处理（JPEG 有损压缩、缩放、模糊、
加性噪声、亮度/对比度调整、裁剪）后的鲁棒性表现。每个攻击均为纯函数：
``np.ndarray uint8 (H,W,3) -> np.ndarray uint8 (H',W',3)``，只依赖
``numpy``、``scipy.ndimage`` 与 ``Pillow``。
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

AttackFn = Callable[[np.ndarray], np.ndarray]


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def _as_uint8(image: np.ndarray) -> np.ndarray:
    arr = np.asarray(image)
    if arr.dtype == np.uint8:
        return arr
    if arr.dtype.kind in "fc" and not np.all(np.isfinite(arr)):
        raise ValueError("图像包含 NaN/Inf")
    return np.clip(np.rint(arr), 0, 255).astype(np.uint8)


def _pil_resample(name: str):
    from PIL import Image

    resampling = getattr(Image, "Resampling", Image)  # Pillow >= 9.1 与旧版兼容
    return getattr(resampling, name)


# --------------------------------------------------------------------------- #
# 攻击实现
# --------------------------------------------------------------------------- #
def identity(image: np.ndarray) -> np.ndarray:
    """恒等变换（干净信道，作为对照）。"""
    return _as_uint8(image).copy()


def jpeg_compress(image: np.ndarray, quality: int = 75) -> np.ndarray:
    """JPEG 有损压缩（内存中编解码，不落盘）。"""
    from PIL import Image

    q = int(quality)
    if not 1 <= q <= 100:
        raise ValueError(f"JPEG quality 必须在 [1,100]，得到 {quality}")
    buf = io.BytesIO()
    Image.fromarray(_as_uint8(image)).save(buf, format="JPEG", quality=q)
    buf.seek(0)
    with Image.open(buf) as im:
        return np.asarray(im.convert("RGB"), dtype=np.uint8).copy()


def resize(image: np.ndarray, scale: float = 0.9) -> np.ndarray:
    """双线性等比缩放（默认缩小到 0.9 倍）。"""
    from PIL import Image

    s = float(scale)
    if not 0.05 <= s <= 8.0:
        raise ValueError(f"scale 必须在 [0.05, 8.0]，得到 {scale}")
    arr = _as_uint8(image)
    h, w = arr.shape[:2]
    new_w = max(8, int(round(w * s)))
    new_h = max(8, int(round(h * s)))
    out = Image.fromarray(arr).resize((new_w, new_h), _pil_resample("BILINEAR"))
    return np.asarray(out, dtype=np.uint8).copy()


def gaussian_blur(image: np.ndarray, sigma: float = 1.0) -> np.ndarray:
    """对每个颜色通道做 σ 的高斯低通滤波。"""
    from scipy.ndimage import gaussian_filter

    s = float(sigma)
    if s < 0:
        raise ValueError(f"sigma 必须非负，得到 {sigma}")
    arr = _as_uint8(image).astype(np.float32)
    out = gaussian_filter(arr, sigma=(s, s, 0.0), mode="reflect")
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def gaussian_noise(image: np.ndarray, sigma: float = 5.0, seed: int = 0) -> np.ndarray:
    """加性高斯白噪声（逐像素逐通道，固定随机种子保证可复现）。"""
    arr = _as_uint8(image).astype(np.float32)
    rng = np.random.default_rng(int(seed))
    noisy = arr + rng.normal(0.0, float(sigma), size=arr.shape).astype(np.float32)
    return np.clip(np.rint(noisy), 0, 255).astype(np.uint8)


def salt_pepper(image: np.ndarray, amount: float = 0.01, seed: int = 0) -> np.ndarray:
    """椒盐噪声：``amount`` 比例的像素随机被置为 0 或 255。"""
    arr = _as_uint8(image).copy()
    if not 0.0 <= float(amount) < 1.0:
        raise ValueError(f"amount 必须在 [0,1)，得到 {amount}")
    h, w = arr.shape[:2]
    rng = np.random.default_rng(int(seed))
    flat = arr.reshape(-1, arr.shape[-1])
    u = rng.random(h * w)
    salt = u < float(amount) / 2.0
    pepper = u > 1.0 - float(amount) / 2.0
    flat[salt] = 255
    flat[pepper] = 0
    return arr


def brightness(image: np.ndarray, delta: float = 10.0) -> np.ndarray:
    """亮度平移：所有通道加 ``delta`` 并截断到 [0,255]。"""
    arr = _as_uint8(image).astype(np.float32) + float(delta)
    return np.clip(np.rint(arr), 0, 255).astype(np.uint8)


def contrast(image: np.ndarray, factor: float = 1.05) -> np.ndarray:
    """对比度缩放：围绕 127.5 做线性缩放。"""
    arr = (_as_uint8(image).astype(np.float32) - 127.5) * float(factor) + 127.5
    return np.clip(np.rint(arr), 0, 255).astype(np.uint8)


def center_crop(image: np.ndarray, keep: float = 0.9) -> np.ndarray:
    """中心裁剪：保留中心 ``keep`` 比例的区域（输出尺寸变小，仍能被检测器处理）。"""
    arr = _as_uint8(image)
    k = float(keep)
    if not 0.05 <= k <= 1.0:
        raise ValueError(f"keep 必须在 [0.05,1.0]，得到 {keep}")
    h, w = arr.shape[:2]
    ch = max(16, int(round(h * k)))
    cw = max(16, int(round(w * k)))
    top = (h - ch) // 2
    left = (w - cw) // 2
    return arr[top : top + ch, left : left + cw].copy()


# --------------------------------------------------------------------------- #
# 注册表与描述
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class AttackSpec:
    """一个带参数的具体攻击条件。"""

    name: str
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return attack_label(self.name, self.params)

    def build(self) -> AttackFn:
        return get_attack(self.name, **self.params)


_REGISTRY: dict[str, AttackFn] = {
    "identity": identity,
    "jpeg": jpeg_compress,
    "resize": resize,
    "gaussian_blur": gaussian_blur,
    "gaussian_noise": gaussian_noise,
    "salt_pepper": salt_pepper,
    "brightness": brightness,
    "contrast": contrast,
    "center_crop": center_crop,
}

_DEFAULTS: dict[str, dict[str, Any]] = {
    "identity": {},
    "jpeg": {"quality": 75},
    "resize": {"scale": 0.9},
    "gaussian_blur": {"sigma": 1.0},
    "gaussian_noise": {"sigma": 5.0, "seed": 0},
    "salt_pepper": {"amount": 0.01, "seed": 0},
    "brightness": {"delta": 10.0},
    "contrast": {"factor": 1.05},
    "center_crop": {"keep": 0.9},
}


def attack_label(name: str, params: dict[str, Any] | None = None) -> str:
    """生成简短可读的条件标签（ASCII，便于表格与图表展示）。"""
    params = dict(params or {})
    if name == "identity":
        return "clean"
    if name == "jpeg":
        return f"JPEG(q={params.get('quality', 75)})"
    if name == "resize":
        return f"resize(x{params.get('scale', 0.9)})"
    if name == "gaussian_blur":
        return f"blur(sigma={params.get('sigma', 1.0)})"
    if name == "gaussian_noise":
        return f"noise(sigma={params.get('sigma', 5.0)})"
    if name == "salt_pepper":
        return f"salt_pepper({params.get('amount', 0.01)})"
    if name == "brightness":
        return f"brightness({params.get('delta', 10.0):+g})"
    if name == "contrast":
        return f"contrast(x{params.get('factor', 1.05):g})"
    if name == "center_crop":
        return f"center_crop({params.get('keep', 0.9)})"
    extra = ", ".join(f"{k}={v}" for k, v in params.items())
    return f"{name}({extra})" if extra else name


def list_attacks() -> list[dict[str, Any]]:
    """列出所有可用攻击及其默认参数。"""
    return [
        {"name": name, "defaults": dict(_DEFAULTS[name]), "label": attack_label(name, _DEFAULTS[name])}
        for name in _REGISTRY
    ]


def get_attack(name: str, **params: Any) -> AttackFn:
    """构造一个绑定好参数的攻击函数；未知攻击名会抛出 ``KeyError``。"""
    key = str(name).strip().lower()
    if key not in _REGISTRY:
        raise KeyError(f"未知攻击 {name!r}，可用: {', '.join(_REGISTRY)}")
    fn = _REGISTRY[key]
    merged = dict(_DEFAULTS[key])
    merged.update(params)

    def run(image: np.ndarray) -> np.ndarray:
        return fn(image, **merged)

    run.__name__ = f"attack_{key}"
    run.__doc__ = fn.__doc__
    return run


def _coerce_value(text: str) -> Any:
    low = text.lower()
    if low in {"true", "false"}:
        return low == "true"
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def parse_attack_spec(spec: str) -> AttackSpec:
    """解析命令行的攻击描述，如 ``"jpeg:quality=50"``、``"resize:scale=0.9"``。"""
    text = str(spec).strip()
    if not text:
        raise ValueError("攻击描述不能为空")
    name, _, query = text.partition(":")
    name = name.strip().lower()
    if name not in _REGISTRY:
        raise ValueError(f"未知攻击 {name!r}，可用: {', '.join(_REGISTRY)}")
    params: dict[str, Any] = {}
    if query.strip():
        for item in query.split(","):
            key, sep, value = item.partition("=")
            if not sep:
                raise ValueError(f"攻击参数格式应为 key=value，得到 {item!r}")
            params[key.strip()] = _coerce_value(value.strip())
    allowed = set(_DEFAULTS[name])
    unknown = set(params) - allowed
    if unknown:
        raise ValueError(f"攻击 {name!r} 不支持参数 {sorted(unknown)}；可用参数: {sorted(allowed)}")
    return AttackSpec(name=name, params=params)


def parse_attack_list(text: str) -> list[AttackSpec]:
    """解析以逗号/分号分隔的攻击列表。"""
    parts = [p for p in str(text).replace(";", ",").replace("，", ",").split(",") if p.strip()]
    if not parts:
        raise ValueError("攻击列表为空")
    return [parse_attack_spec(p) for p in parts]


# 默认评测电池：覆盖压缩、几何、滤波、噪声、光度与裁剪六类失真
DEFAULT_BATTERY: tuple[AttackSpec, ...] = (
    AttackSpec("identity"),
    AttackSpec("jpeg", {"quality": 90}),
    AttackSpec("jpeg", {"quality": 75}),
    AttackSpec("jpeg", {"quality": 50}),
    AttackSpec("resize", {"scale": 0.9}),
    AttackSpec("gaussian_blur", {"sigma": 1.0}),
    AttackSpec("gaussian_noise", {"sigma": 5.0}),
    AttackSpec("salt_pepper", {"amount": 0.01}),
    AttackSpec("brightness", {"delta": 10.0}),
    AttackSpec("center_crop", {"keep": 0.9}),
)


__all__ = [
    "AttackFn",
    "AttackSpec",
    "DEFAULT_BATTERY",
    "identity",
    "jpeg_compress",
    "resize",
    "gaussian_blur",
    "gaussian_noise",
    "salt_pepper",
    "brightness",
    "contrast",
    "center_crop",
    "attack_label",
    "list_attacks",
    "get_attack",
    "parse_attack_spec",
    "parse_attack_list",
]