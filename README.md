# RogueLite Showcase (Python)

A compact roguelite dungeon crawler built with Pygame. It showcases:
- Procedural dungeon generation (rooms + corridors)
- Enemy AI and combat
- Loot rarity and item effects
- Status effects (poison)
- Save/load and a local leaderboard

## Run
```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Controls
- `WASD` / Arrow Keys: Move
- `G`: Pick up item
- `F5`: Save
- `F9`: Load
- `R`: Restart
- `ESC`: Quit

## Notes for Android / Play Store
This project is a Pygame prototype. For Android distribution, the typical path is:
- Rebuild UI/gameplay with Kivy, then package with Buildozer.
- Or keep Python logic and port with a Kivy front end.

If you want, I can add a Kivy-based version and a Buildozer spec.
