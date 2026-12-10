# CityPaws 宣传图

用 FAL API（默认 `fal-ai/nano-banana-pro`，带参考图时用 `/edit`）生成宣传图。

```bash
python3 promo/scripts/fal_gen.py --name poster-01 \
  --ref assets/onboarding/hm1.jpg \
  --aspect 9:16 \
  --prompt "..."
```

- `--ref` 可多次传入，作为 Lucky 形象/画风参考
- `--aspect` 如 `9:16`、`1:1`、`4:5`、`16:9`
- 输出在 `promo/output/<name>.png`，同名 `.json` 记录 prompt 与参数

## 宣传视频（Seedance 2.0 + App 真实录屏）

成片：`promo/video/CityPaws_promo_16x9.mp4`（1920×1080，约 65 秒，含配乐）

| 步骤 | 脚本 / 产物 |
|---|---|
| 1. Seedance 首帧 | `promo/video/keyframes.sh` → `promo/video/keyframes/` |
| 2. Seedance 图生视频（`bytedance/seedance-2.0/image-to-video`） | `promo/video/clips.sh`、`promo/scripts/fal_video.py` → `promo/video/clips/` |
| 3. App 录屏 | 部署版（citypaws-rho.vercel.app，与分支 claude/adoring-goodall-wgsr2c 相同）本地运行后用 Playwright 逐帧录制 → `promo/video/screens/app-flow-raw.mp4`（时间点见 `app-flow-marks.json`） |
| 4. 配乐（ElevenLabs Music） | `promo/scripts/fal_music.py` → `promo/video/audio/bgm.mp3` |
| 5. 剪辑合成 | `python3 promo/scripts/build_promo.py`（字幕、手机样机、转场都在这里改） |

## v2：3D 毛绒 Lucky 实景 + App 西港城录屏

成片：`promo/video/CityPaws_promo_v2_3D_16x9.mp4`（1920×1080，约 68 秒，新配乐 `bgm_v2.mp3`）

- 用户原片 `promo/user/宣传30s.mp4` → Topaz（Proteus，1.5×）超分为 `宣传30s_1080p.mp4`（`promo/scripts/fal_upscale.py`）
- 录屏改走 西港城 路线（与实景一致）：`promo/video/screens/app-flow-westernmarket.mp4`。
  录制时只在浏览器里把试玩路线第一站换成 西港城（套用理大的位置和手绘路线），仓库里的 App 代码没有改动。
- 手机段落背景：`promo/user/bg-street.webp`
- 剪辑：`python3 promo/scripts/build_promo_v2.py`（顺序、截取时间、倍速、字幕都在 `main()` 里）

### 牛肉治美食卡修正
录屏里西港城的美食卡会先闪出错误的「華篤治 / 傳世」混合卡（演示版 index_wm 把 polyu 数据改成西港城留下的问题）。
`promo/scripts/make_beef_card.py` 用用户提供的 `promo/user/cards/beef-front.webp` / `beef-back.webp`，
以录屏中正确卡片那一帧作底，合成「弹出 → 正面 → 翻面 → 背面」片段 `promo/video/screens/beef-card-flip.mp4`，
v2 的 03 段在 63.85s 处接入该片段。
