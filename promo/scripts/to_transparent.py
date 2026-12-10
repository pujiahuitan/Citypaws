#!/usr/bin/env python3
"""把奶油色纯底插画转成透明底 PNG：只抠掉与画面边缘连通的底色，保留角色内部的白色。
用法: python3 to_transparent.py in.png out.png [阈值=28]"""
import sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

src, dst = sys.argv[1], sys.argv[2]
T = float(sys.argv[3]) if len(sys.argv) > 3 else 28
a = np.asarray(Image.open(src).convert('RGB')).astype(float)
bg = np.median(np.concatenate([a[:40].reshape(-1, 3), a[-40:].reshape(-1, 3)]), axis=0)
d = np.sqrt(((a - bg) ** 2).sum(-1))
R = 8  # 封住宽度 < 2R 像素的缺口，防止底色从线稿缺口渗进角色内部（如帽顶）
ds = ndimage.gaussian_filter(d, 2.5)
bgmask = ndimage.binary_closing(ds < T, iterations=3, border_value=1)
er = ndimage.binary_erosion(bgmask, iterations=R, border_value=1)
lab, _ = ndimage.label(er)
border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
seed = np.isin(lab, border[border > 0])
region = ndimage.binary_dilation(seed, iterations=R + 2) & bgmask
alpha = np.where(region, np.clip((d - 6) / (T - 6), 0, 1), 1.0)
alpha = np.asarray(Image.fromarray((alpha * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.0))).astype(float) / 255
al = np.maximum(alpha, 1e-3)[..., None]
rgb = np.clip((a - (1 - al) * bg) / al, 0, 255)
rgb = np.where(alpha[..., None] > 0.02, rgb, 0)
Image.fromarray(np.dstack([rgb, alpha * 255]).astype('uint8'), 'RGBA').save(dst)
