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
