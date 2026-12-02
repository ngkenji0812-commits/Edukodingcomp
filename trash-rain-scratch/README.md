# Trash Rain (Scratch game)

A pixel-art Scratch 3 game about **Reduce, Reuse, Recycle**. Trash falls from the sky
onto a dirty beach. Catch each piece with the right bin, and the beach gets cleaner and cleaner.
The game works in **English and Bahasa Indonesia**, on **PC and on phones/tablets**.

![Main menu](screenshots/menu.png)
![Gameplay](screenshots/storm-and-banners.png)

## How to open it

1. Go to <https://scratch.mit.edu/projects/editor/> (or open the Scratch desktop app).
2. Click **File → Load from your computer**.
3. Choose **`Trash Rain.sb3`**.
4. Click the **green flag**.

## The menu

**PLAY** (choose **PC** or **MOBILE**, then a difficulty) · **HOW TO PLAY** (2 pages) ·
**COLLECTION** (Trash-o-pedia cards + badges) · **CONTROLS** · **CREDITS**

The **EN / ID** button in the bottom-left corner switches every word in the game between
English and Bahasa Indonesia. The speaker button (or **M**) turns the music on/off.

![Bahasa Indonesia](screenshots/menu-indonesian.png)

## How to play

| Difficulty | Hearts | Trash speed | Extra |
|---|---|---|---|
| Easy   | 5 | slow       | each piece of trash shows its name |
| Medium | 3 | faster     | no names |
| Hard   | 3 | super fast | wind pushes the trash sideways, more B3 waste |

- **Right bin:** points. **Wrong bin, or trash hits the ground:** you lose a heart, and a tip
  tells you where it really goes.
- **Combo:** sort right several times in a row for **×2, ×3, ×4, ×5** points. The catch sound gets higher
  each time, and one mistake resets the combo.
- **Power-ups** (bubbles, catch them with any bin):
  - **SLOW** makes trash fall slowly for 5 s.
  - **MAGNET** pulls trash to your bin for 6 s.
  - **HEART** gives +1 life.
  - **SHIELD** makes your next mistake free.
- **B3 waste** (hazardous): battery, spray can, neon lamp. **Don't catch it!** Let it fall to the ground
  for +5. Catching it costs a heart.
- **Trash Storm:** every 30 seconds the sky goes dark and trash falls twice as fast for 6 seconds.
  Get through it with no mistakes for bonus points.
- **Clean the beach:** at 100, 250, 450 and 700 points the beach gets 25% cleaner: less litter, a bluer
  sky and sea. Birds come back at 50% and fish jump at 100%.
- **Pause:** **P** (or **Q**) or the **II** button in the top bar.
- **Game Over** shows your score, best score, how clean the beach got and a random
  **"Did you know?"** fact.

![Power-ups](screenshots/power-ups.png)
![Paused](screenshots/paused.png)
![Game over](screenshots/game-over.png)

### PC (keyboard), default keys

| Key | What it does |
|---|---|
| **← →** or **A / D** | Move the bin |
| **SPACE** or **W** | Change to the next bin |
| **1** or **Z** | Swap with mini bin 1 |
| **2** or **X** | Swap with mini bin 2 |
| **P** or **Q** | Pause |
| **M** | Music on / off |

### MOBILE (touch)

- **Move:** hold the ◀ ▶ buttons, or keep your finger on the sky/grass and the bin slides to it.
- **Change bin:** tap the big **SWAP** button in the top bar, or tap a mini bin.
- **Pause:** tap **II**.

![Mobile](screenshots/mobile-custom.png)

## Changing the controls (CONTROLS)

**PC KEYS:** every action has two key boxes. Click a box (it says PRESS KEY), then press any letter,
number, SPACE or arrow key. If that key was already used, the two boxes swap. **RESET** puts the default keys back.

**MOBILE:** choose how you move (arrows + drag / arrows only / drag only), the button size,
where the buttons go (corners / left side / right side), and whether there's an extra SWAP button at the bottom.

![Controls - PC](screenshots/controls-pc.png)
![Controls - mobile](screenshots/controls-mobile.png)

## Collection

- **Trash-o-pedia:** 15 cards. A card unlocks the first time you sort that trash right. B3 cards unlock
  when you meet them. Click a card to read about it.
- **Badges:** 10 badges to unlock:
  - First Catch
  - 100 Club
  - 500 Club
  - Combo King
  - Storm Chaser
  - Power Player
  - B3 Hero
  - Clean Beach
  - Hard Survivor
  - Collector

Best scores, cards, badges, keys and settings stay when you click the green flag again, and they're
saved with the project if you save it in Scratch.

![Trash-o-pedia](screenshots/trash-o-pedia.png)
![Badges](screenshots/badges.png)

## The trash

| RECYCLE (green) | REUSE (blue) | REDUCE (red) | B3 WASTE (don't catch!) |
|---|---|---|---|
| Soda Can | Glass Jar | Plastic Straw | Battery |
| Plastic Bottle | Old T-Shirt | Plastic Bag | Spray Can |
| Newspaper | Cardboard Box | Foam Cup | Neon Lamp |
| Milk Carton | Old Tire | Plastic Fork | |

In real life some items can go in more than one "R", so these groups are just this game's rules.

### Where the facts come from

- Aluminum recycling saves about 95% of the energy (Mississippi State University Extension). One can
  is enough to run a TV for about 2 hours (US EPA figure quoted by Connecticut DEEP).
- Glass can be recycled again and again without losing quality (Glass Packaging Institute).
- Indonesia 2022 waste: about 42% food scraps, about 19% plastic (SIPSN data reported by Antara).
- Plastic in the ocean can last a very long time (NOAA).
- B3 household waste includes batteries (lead and cadmium), neon lamps (mercury) and spray cans
  (Kompas, RRI, Halodoc). Bandung has special drop-off boxes for them (Detik Jabar).

## Credits

Made by **Rocky**, **7.6**, **SMP Negeri 1**.

## Rebuilding the .sb3 (optional)

The game was generated from the Python scripts in `tools/`. They need Python 3 with Pillow and numpy.

```
cd tools
python3 build_assets.py build      # pixel-art costumes (English + Bahasa Indonesia)
python3 build_sounds.py build      # 8-bit sounds and music
python3 build_project.py build "../Trash Rain.sb3"
```

`tools/source/` has the original background and trash-can pictures.
`tools/fonts/` has the Press Start 2P pixel font (SIL Open Font License, see `OFL.txt`).
