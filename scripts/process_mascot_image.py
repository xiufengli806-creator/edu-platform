#!/usr/bin/env python3
"""数字人吉祥物素材处理：去白底 + 生成全身版/头肩版

用法:
    python3 scripts/process_mascot_image.py <源图> <输出目录>

处理步骤:
    1. 从画布四角 flood fill 抠掉纯白背景（角色有完整深色描边，不会渗入内部白色区域）
    2. 按 alpha 通道 trim 到角色实际边界，输出全身版
    3. 从顶部裁出正方形头肩特写，用于小尺寸（120px）展示时看清表情
    4. 降采样到展示尺寸的3倍（retina 已足够），控制打进 APK 的体积
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

# flood fill 容差：吃掉抗锯齿产生的灰白过渡，避免边缘残留白色光晕
FILL_THRESH = 60
MARKER = (255, 0, 255)  # 背景标记色，原图不含品红
# 头肩版取角色总高度的比例（含头部、挥起的手、卫衣上半部）
BUST_HEIGHT_RATIO = 0.78
# 输出尺寸：词卡页展示 120px，3x 足够应对高分屏
BUST_OUTPUT_SIZE = 360
FULL_OUTPUT_HEIGHT = 600
# 调色板量化色数：扁平矢量风格色彩少，128 色无可见劣化，体积降约 85%
QUANTIZE_COLORS = 128


def save_compact(img: Image.Image, path: Path, label: str) -> None:
    """调色板量化后保存，FASTOCTREE 支持 RGBA 并保留 alpha（写入 tRNS）"""
    quantized = img.quantize(colors=QUANTIZE_COLORS, method=Image.FASTOCTREE)
    quantized.save(path, optimize=True)
    print(f"{label}: {path} {img.size} {path.stat().st_size // 1024}KB")


def strip_white_background(img: Image.Image) -> Image.Image:
    """把外部连通的白色背景变透明，返回 RGBA 图"""
    rgb = img.convert("RGB")
    w, h = rgb.size

    # 四角都试一次，避免背景被角色分割成多个连通块时漏抠
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if sum(rgb.getpixel(corner)) > 720:  # 该角确实是白底
            ImageDraw.floodfill(rgb, corner, MARKER, thresh=FILL_THRESH)

    rgba = rgb.convert("RGBA")
    pixels = rgba.load()
    cleared = 0
    for y in range(h):
        for x in range(w):
            r, g, b, _ = pixels[x, y]
            if (r, g, b) == MARKER:
                pixels[x, y] = (255, 255, 255, 0)
                cleared += 1
    print(f"  抠除背景像素: {cleared} ({cleared / (w * h):.1%})")
    return rgba


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 1

    src, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    if not src.exists():
        print(f"源图不存在: {src}")
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"源图: {src}")
    img = Image.open(src)
    print(f"  尺寸: {img.size}")

    rgba = strip_white_background(img)

    bbox = rgba.getbbox()
    if not bbox:
        print("抠图后为空，源图可能整体接近白色")
        return 1
    print(f"  角色边界: {bbox}")

    # 全身版：trim 到角色边界，四周留少量透明边距
    pad = 8
    full = rgba.crop((
        max(bbox[0] - pad, 0),
        max(bbox[1] - pad, 0),
        min(bbox[2] + pad, rgba.width),
        min(bbox[3] + pad, rgba.height),
    ))
    if full.height > FULL_OUTPUT_HEIGHT:
        scale = FULL_OUTPUT_HEIGHT / full.height
        full = full.resize(
            (round(full.width * scale), FULL_OUTPUT_HEIGHT), Image.LANCZOS
        )
    full_path = out_dir / "fox-teacher-full.png"
    save_compact(full, full_path, "全身版")

    # 头肩版：从角色顶部往下取指定比例高度，宽度按该区域实际内容居中裁正方形
    bust_h = int(full.height * BUST_HEIGHT_RATIO)
    top_area = full.crop((0, 0, full.width, bust_h))
    area_box = top_area.getbbox()  # 上半部分角色实际横向范围
    cx = (area_box[0] + area_box[2]) // 2
    side = max(bust_h, area_box[2] - area_box[0])

    left = cx - side // 2
    bust = Image.new("RGBA", (side, side), (255, 255, 255, 0))
    # 贴到透明画布上，避免裁剪区域超出原图边界时报错
    bust.paste(top_area, (-left, 0))
    if bust.width > BUST_OUTPUT_SIZE:
        bust = bust.resize((BUST_OUTPUT_SIZE, BUST_OUTPUT_SIZE), Image.LANCZOS)
    bust_path = out_dir / "fox-teacher-bust.png"
    save_compact(bust, bust_path, "头肩版")

    return 0


if __name__ == "__main__":
    sys.exit(main())
