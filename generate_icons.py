#!/usr/bin/env python3
"""
生成 AI Model Monitor 应用图标
使用 Pillow 从基础图形创建各平台所需的图标格式
"""

import os
import math

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("需要安装 Pillow: pip install Pillow")
    exit(1)

def create_icon(size=512):
    """创建应用图标 - 深色背景 + 渐变圆形 + 机器人图案"""
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # 背景圆角矩形
    radius = size // 5
    bg_color = (30, 33, 48, 255)  # #1e2130
    draw.rounded_rectangle(
        [(0, 0), (size-1, size-1)],
        radius=radius,
        fill=bg_color
    )
    
    # 渐变圆环 - 外圈
    cx, cy = size // 2, size // 2
    outer_r = size * 0.38
    inner_r = size * 0.30
    
    # 简单渐变效果
    steps = 30
    for i in range(steps):
        t = i / steps
        r = int(99 + (129 - 99) * t)  # 从 #6366f1 到 #818cf8
        g = int(102 + (140 - 102) * t)
        b = int(241 + (248 - 241) * t)
        ring_r = outer_r - (outer_r - inner_r) * t
        draw.ellipse(
            [(cx - ring_r, cy - ring_r), (cx + ring_r, cy + ring_r)],
            fill=(r, g, b, 255)
        )
    
    # 内圆 - 机器人脸
    face_r = inner_r * 0.75
    face_color = (255, 255, 255, 255)
    draw.ellipse(
        [(cx - face_r, cy - face_r), (cx + face_r, cy + face_r)],
        fill=face_color
    )
    
    # 眼睛 - 两个小圆点
    eye_r = face_r * 0.15
    eye_y = cy - face_r * 0.15
    left_eye_x = cx - face_r * 0.35
    right_eye_x = cx + face_r * 0.35
    
    eye_color = (30, 33, 48, 255)
    draw.ellipse(
        [(left_eye_x - eye_r, eye_y - eye_r), (left_eye_x + eye_r, eye_y + eye_r)],
        fill=eye_color
    )
    draw.ellipse(
        [(right_eye_x - eye_r, eye_y - eye_r), (right_eye_x + eye_r, eye_y + eye_r)],
        fill=eye_color
    )
    
    # 嘴巴 - 弧线
    mouth_y = cy + face_r * 0.25
    mouth_width = face_r * 0.5
    draw.arc(
        [(cx - mouth_width, mouth_y - face_r * 0.15), 
         (cx + mouth_width, mouth_y + face_r * 0.2)],
        start=0, end=180,
        fill=eye_color, width=max(2, size // 80)
    )
    
    # 天线 - 顶部小圆
    ant_y = cy - outer_r - size * 0.04
    ant_r = size * 0.025
    draw.ellipse(
        [(cx - ant_r, ant_y - ant_r), (cx + ant_r, ant_y + ant_r)],
        fill=(129, 140, 248, 255)
    )
    # 天线杆
    draw.line(
        [(cx, ant_y + ant_r), (cx, cy - outer_r + size * 0.02)],
        fill=(129, 140, 248, 255),
        width=max(2, size // 100)
    )
    
    # 底部 "AI" 文字
    try:
        font_size = int(size * 0.12)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
    except (OSError, IOError):
        try:
            font = ImageFont.truetype("arial.ttf", font_size)
        except (OSError, IOError):
            font = ImageFont.load_default()
    
    text = "AI"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text(
        (cx - tw // 2, size * 0.78),
        text,
        fill=(255, 255, 255, 200),
        font=font
    )
    
    return img

def save_icons(img, output_dir='assets'):
    """保存各平台所需的图标格式"""
    os.makedirs(output_dir, exist_ok=True)
    
    # PNG (多尺寸)
    for size in [16, 32, 48, 64, 128, 256, 512]:
        resized = img.resize((size, size), Image.Resampling.LANCZOS)
        resized.save(os.path.join(output_dir, f'icon_{size}.png'))
    print(f"✅ PNG 图标已保存: {output_dir}/icon_*.png")
    
    # ICO (Windows)
    ico_sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    ico_images = [img.resize(s, Image.Resampling.LANCZOS) for s in ico_sizes]
    ico_images[0].save(
        os.path.join(output_dir, 'icon.ico'),
        format='ICO',
        sizes=ico_sizes,
        append_images=ico_images[1:]
    )
    print(f"✅ ICO 图标已保存: {output_dir}/icon.ico")
    
    # PNG (macOS 使用 512px PNG 作为 icns 的源)
    img.resize((512, 512), Image.Resampling.LANCZOS).save(
        os.path.join(output_dir, 'icon.icns')
    )
    print(f"✅ ICNS 图标已保存: {output_dir}/icon.icns")
    
    # 主图标 PNG
    img.resize((512, 512), Image.Resampling.LANCZOS).save(
        os.path.join(output_dir, 'icon.png')
    )
    print(f"✅ 主图标已保存: {output_dir}/icon.png")
    
    # favicon.ico
    favicon = img.resize((32, 32), Image.Resampling.LANCZOS)
    favicon.save(os.path.join(output_dir, 'favicon.ico'), format='ICO')
    print(f"✅ favicon 已保存: {output_dir}/favicon.ico")

if __name__ == '__main__':
    print("🎨 正在生成 AI Model Monitor 图标...")
    img = create_icon(512)
    save_icons(img)
    print("\n✅ 所有图标已生成完成！")
