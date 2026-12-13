# The render baseline

The stylesheet work is judged by comparing renders, so the render it is compared
against has to be fixed, checkable, and known to be reproducible.

    ./tools/gtk-rig/rig.sh --css mkosi.extra/etc/gtk-4.0/gtk.css --out /downloads/baseline

That command, run on commit e3e3bca with the stylesheet as it stands, produced the
19 shots below. Their hashes are recorded so a later run can tell "the renderer
changed" from "the stylesheet changed".

**Reproducible:** two runs of the same command on the same stylesheet compared
with `--compare` reported 0 of 19 shots differing, so a diff in a later run is
a change in the stylesheet, not noise in the rig.

**The old set is kept at `/downloads/before`** and it is not the baseline. It was
rendered with the rig before it was packaged, whose scene 02 caption reads
"inner glow + coloured shadow" where the packaged one reads "inner glow and
coloured shadow". That one word reflows the line, which is the whole of the
0.116% difference between the two sets in that shot. The packaged rig also adds
scene 09, the glass over a wallpaper, which the old one did not have.

| shot | sha256 |
| --- | --- |
| `contact-light.png` | `a092263d3372ea7a6d06f3a91534a4f81e902fbec47727e6efbcdf1702410adb` |
| `dark-01-plain-window.png` | `9fc2fbda46f2bdef6ace603367aca28b8c0d7bdc7027bd6df61fdd0dc549099d` |
| `dark-02-widgets-at-rest.png` | `0a1e7d58cccbc4b865692f7bd4117878666422d8dae19462c29bec3943c17674` |
| `dark-03-button-hover.png` | `1dd29098392cf7128b591c3ca05bc9dd56354f23ea9915f5769f2a324dfde847` |
| `dark-04-button-pressed.png` | `a6493ddc2d3a49435c9c3ad812c7419a474fd817d5bc9bf33db789db301b4ab4` |
| `dark-05-scrollbar-at-rest.png` | `c89cc9bd7245e83eaff9838058d0c9b9a9335b0608e3964ccf81d9f9ae6af0a5` |
| `dark-06-scrollbar-hovered.png` | `2449890790502b735f4340144b7ec496fd0139b1734b356a9fe58499b2475fd5` |
| `dark-07-scrollbar-dragging.png` | `bc90a4d1368c8cf1b984d99ca4d5668d267e76d0b8f9ffe786522f045d5c127d` |
| `dark-08-menu-open.png` | `5cc8e4ce7c8de75d5dcf35ec142d8fc859fc52e5962327f3d49cd40deac9d22f` |
| `dark-09-glass-over-wallpaper.png` | `d08145ad40e8fa8f97f2250ee01918e6aebb488002c92ea213e45029536907bc` |
| `light-01-plain-window.png` | `fe79fa7284dd8bd56a4565de92e2d767a7c4070e80da82fb6f4fee8a549fbdf6` |
| `light-02-widgets-at-rest.png` | `f0827399f96d73e9cafe9cee7e688f1ef107ffa1c1cccfcfcdbfe195f8a4265e` |
| `light-03-button-hover.png` | `3f0da35daee8a442483f5ca28d0c347d3227eca8d0421ef74a2e6e1976c96680` |
| `light-04-button-pressed.png` | `2bfe253ca12f0dd7e7c2edede247633508ce749d1eabff45865e4bac4cd51e77` |
| `light-05-scrollbar-at-rest.png` | `adb1e6aa90b90d735ef124f60e5cb7e419bc3aaebd52c7d5557c19eb6f0906d6` |
| `light-06-scrollbar-hovered.png` | `6d6b67ab833e33e90037d9ed257c810a11ae232d914d230304f01998d1cbc25f` |
| `light-07-scrollbar-dragging.png` | `736907a32e8ea3ad2f326fc30682c78822af902f5168fa9316eef6938ed622e9` |
| `light-08-menu-open.png` | `77d6e27cb3435e4485ad3e63a64fd85c55bde0856cc4ab408e068474bd418888` |
| `light-09-glass-over-wallpaper.png` | `7475854462aabfe946cdda25950a3a613539ca339a03f71eaff1f3d25a2a6f22` |
