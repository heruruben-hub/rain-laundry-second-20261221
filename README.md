# The Sky Waited For This Exact Second

[![make.fun · u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/heruruben-hub/rain-laundry-second-20261221/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/heruruben-hub/rain-laundry-second-20261221/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)

Entry for the make.fun competition **"One Image: Rain Starts the Second
the Laundry Goes Out"**.

One frame, one joke: the laundry has *just* gone out on the line — a red
shirt, a striped towel, jeans, a yellow dress, a pair of socks — and the
owner's hand is still on the last clothespin, empty basket in the other
hand. That is precisely the second the first fat raindrops arrive, from
one rude storm cloud parked directly over the clothesline while the sun
still shines at the edges of the yard. Splash crowns burst on the fresh
laundry, wet spots spread across the fabric, a drop lands on her
forehead, and her face — wide eyes rolled up at the cloud, mouth a small
"oh no" — says the rest. No text, no panels: readable at thumbnail size.

## How it is made

`main.py` is pure Python 3 standard library — no PIL, no assets, no
fonts. It contains:

- a tiny software renderer (pixel buffer; rects, ellipses, polygons,
  thick lines, vertical gradients) drawn at 2× supersampling and
  box-downscaled for clean, anti-aliased edges;
- a hand-rolled PNG encoder (`zlib` + `struct`).

## Run

```sh
python3 main.py            # writes /output/entry.png (1024×1024, < 1 MiB)
python3 main.py out.png    # optional: write to a chosen path instead
```

## License

MIT — see `LICENSE`.
