# Wallpapers

Every image, video and GIF in this folder is original work made for Noctis. They are computed by
`build.py` and the `generator/` package from fixed random seeds: no photograph, no third-party
texture and no image-generation model is involved. The moon, the relief, the city and the globe
are not depictions of real places.

The artwork is licensed under **Creative Commons Attribution-ShareAlike 4.0 International
(CC-BY-SA-4.0)**, <https://creativecommons.org/licenses/by-sa/4.0/>. Suggested credit:
"Noctis wallpapers, the Noctis project, CC-BY-SA-4.0". The program code follows the licence of the
Noctis source tree.

`index.json` lists the files: `file`, `title` (French), `type` (`image`, `video` or `gif`),
`scheme` (`dark` or `light`), `tags`, `license`.

Rebuild: `python3 wallpapers/build.py` (needs `python3-numpy` and `ffmpeg`), or
`python3 wallpapers/build.py noctis-tide.png` for a single file.
