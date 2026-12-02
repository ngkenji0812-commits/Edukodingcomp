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

- **Move the bin:** Left / Right arrow keys, or **A / D**
- **Swap bins:** press **1** or **Z** to swap with mini bin 1, **2** or **X** to swap with mini bin 2.
  You can also click a mini bin in the top bar.
  The bin you're holding and the mini bin trade places: if you're holding RECYCLE
  and swap to REDUCE, REDUCE becomes your main bin and RECYCLE drops into the mini slot.
- **Right bin:** +10 points
- **Wrong bin, or trash hits the ground:** you lose 1 heart. A tip then tells you which bin it belongs in.
- **M** turns the music on or off. You can also click the speaker button.

### Playing on a phone or tablet (MOBILE mode)

On the main menu, tap **MOBILE: OFF** so it says **MOBILE: ON**. Then start a game:

- **Move:** hold the big ◀ ▶ buttons in the bottom corners, or keep your finger anywhere
  on the sky/grass and the bin slides to it.
- **Swap:** tap a mini bin box in the top bar.

![Mobile mode](screenshots/mobile-mode.png)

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
