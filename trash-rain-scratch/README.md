# Trash Rain (Scratch game)

A pixel-art Scratch 3 game about **Reduce, Reuse, Recycle**. Trash falls from
the sky and you catch each piece with the right bin.

![Main menu](screenshots/menu.png)
![Gameplay](screenshots/gameplay.png)

## How to open it

1. Go to <https://scratch.mit.edu/projects/editor/> (or open the Scratch desktop app).
2. Click **File → Load from your computer**.
3. Choose **`Trash Rain.sb3`**.
4. Click the **green flag**.

## How to play

Press **PLAY**, choose **PC** or **MOBILE**, then choose a difficulty.

![Choose your device](screenshots/device-choice.png)

### PC (keyboard)

Default keys:

| Key | What it does |
|---|---|
| **← →** or **A / D** | Move the bin |
| **SPACE** or **W** | Change to the next bin |
| **1** or **Z** | Swap with mini bin 1 |
| **2** or **X** | Swap with mini bin 2 |
| **M** | Music on / off |

You can also click a mini bin in the top bar. The top bar always shows the keys you're using.

### MOBILE (touch)

- **Move:** hold the ◀ ▶ buttons, or keep your finger anywhere on the sky/grass and the bin slides to it.
- **Change bin:** tap the big **SWAP** button in the top bar, or tap a mini bin.

![Mobile mode](screenshots/mobile-mode.png)

### Changing the controls (CONTROLS on the main menu)

**PC KEYS tab:** every action has two key boxes. Click a box (it turns gold and says
PRESS KEY), then press the key you want. You can use any letter, number, SPACE or arrow key.
If that key was already used by another box, the two boxes swap, so one key never does two jobs.
Click a gold box again to cancel. **RESET** puts the default keys back.

![Controls - PC keys](screenshots/controls-pc.png)

**MOBILE tab:** tap a button to switch to its next choice:

| Setting | Choices |
|---|---|
| Move with | Arrows + drag / Arrows only / Drag only |
| Button size | Small / Normal / Big |
| Button spot | Corners / Left side (both arrows on the left) / Right side |
| Swap button | Top bar / Top + bottom (adds a SWAP button next to the arrows) |

![Controls - mobile](screenshots/controls-mobile.png)
![Custom mobile layout](screenshots/mobile-custom.png)

Your settings are kept when you click the green flag again, and they're saved with the
project if you save it in Scratch. M only turns the music on/off if M isn't used as a game key.

### Rules

- **Right bin:** +10 points
- **Wrong bin, or trash hits the ground:** you lose 1 heart. A tip then tells you which bin it belongs in.
- When you swap with a mini bin, the two trade places: if you're holding RECYCLE and swap to REDUCE,
  REDUCE becomes your main bin and RECYCLE drops into the mini slot.

| Difficulty | Hearts | Trash speed | Extra |
|---|---|---|---|
| Easy   | 5 | slow       | each piece of trash shows its name |
| Medium | 3 | faster     | no names |
| Hard   | 3 | super fast | wind pushes the trash sideways |

The game speeds up as your score goes up. The best score for each difficulty is saved.

## The trash

| RECYCLE (green) | REUSE (blue) | REDUCE (red) |
|---|---|---|
| Soda Can | Glass Jar | Plastic Straw |
| Plastic Bottle | Old T-Shirt | Plastic Bag |
| Newspaper | Cardboard Box | Foam Cup |
| Milk Carton | Old Tire | Plastic Fork |

- **Recycle:** materials like metal, plastic, paper and cartons can be made into new things.
- **Reuse:** sturdy things like jars, clothes, boxes and old tires can be used again, for example a tire planter.
- **Reduce:** single-use plastics are best avoided, so use less of them.

In real life, some items can go in more than one "R", so these groups are just this game's rules.

## Credits

Made by **Rocky**, **7.6**, **SMP Negeri 1**.

## Rebuilding the .sb3 (optional)

The game was generated from the Python scripts in `tools/`. They need Python 3 with Pillow and numpy.

```
cd tools
python3 build_assets.py build      # pixel-art costumes
python3 build_sounds.py build      # 8-bit sounds and music
python3 build_project.py build "../Trash Rain.sb3"
```

`tools/source/` has the original background and trash-can pictures.
`tools/fonts/` has the Press Start 2P pixel font (SIL Open Font License, see `OFL.txt`).
