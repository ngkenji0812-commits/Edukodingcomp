# Trash Rain (Scratch game)

A pixel-art Scratch 3 game about **Reduce, Reuse, Recycle** and **Compost**. Trash falls from the
sky onto dirty places. Catch each piece with the right bin, and the place gets clean again.
The game has 6 modes, a turtle mascot called **Penyu**, a shop, badges and a Trash-o-pedia.
It works in **English and Bahasa Indonesia**, on **PC and on phones/tablets**.

![Main menu](screenshots/menu.png)
![Story level](screenshots/story-level.png)

## How to open it

1. Go to <https://scratch.mit.edu/projects/editor/> (or open the Scratch desktop app).
2. Click **File → Load from your computer**.
3. Choose **`Trash Rain.sb3`**.
4. Click the **green flag**.

## The menu

**PLAY** → choose **PC** or **MOBILE** → choose a **mode**.
The other buttons are **HOW TO PLAY** (3 pages), **COLLECTION** (Trash-o-pedia + badges), **SHOP**,
**CONTROLS**, **SETTINGS** and **CREDITS**.

The menu also shows your **coins** (top right) and how much trash you have **sorted** in total.
Click Penyu for a tip. The **EN / ID** button switches every word in the game between English and Bahasa Indonesia.

![Modes](screenshots/modes.png)

## The 4 bins

| Bin | Symbol | Trash |
|---|---|---|
| RECYCLE (green) | recycle arrows | soda can, plastic bottle, newspaper, milk carton |
| REUSE (blue) | loop arrow | glass jar, old T-shirt, cardboard box, old tire |
| REDUCE (red) | down arrow | plastic straw, plastic bag, foam cup, plastic fork |
| COMPOST (orange) | leaf | banana peel, apple core, leftover rice, dry leaves |
| **B3 WASTE** (don't catch!) | warning sign | battery, spray can, neon lamp |

Every bin has its own **symbol**, so colour-blind players can tell them apart.
You hold one bin. The other three wait as **mini bins** in the top bar.

## Modes

| Mode | What it is |
|---|---|
| **Tutorial** | Penyu the turtle teaches you step by step: move, catch, change bin, mini bins, B3 waste, power-ups. |
| **Story** | 5 places: Beach → River → City Park → Forest → **Boss: Harbor**. Clean each place (fill the green bar) before the time runs out. You get 1–3 stars (one per heart left), and the next place unlocks. |
| **Boss** | The polluter ship sails across the top and drops trash. Every right catch takes 4 off its health bar. At half health it gets angry. |
| **Endless** | The classic game. Easy (5 hearts, names on trash), Medium or Hard (fast, with wind). |
| **Time Attack** | 60 seconds. No hearts, but mistakes cost 10 points. |
| **Zen** | No hearts, slow trash and names on everything. Just relax and learn. |
| **2 Players** (PC) | Two bins on one keyboard. **Co-op**: share 5 hearts and one score. **Versus**: 90 seconds, most points wins. |

![Tutorial](screenshots/tutorial.png)
![Story map](screenshots/story-map.png)
![Boss](screenshots/boss.png)
![Two players](screenshots/two-players.png)

## How to play

- **Right bin:** points. **Combo:** right bins in a row give ×2, ×3, ×4, ×5.
  The catch sound gets higher each time.
- **Wrong bin, or trash on the ground:** you lose a heart (or points). A tip shows where it really goes.
- **Power-ups** (bubbles, catch them with any bin):
  - **SLOW** slows trash down for 5 s.
  - **MAGNET** pulls trash to your bin for 6 s.
  - **HEART** gives +1 life.
  - **SHIELD** makes your next mistake free.
- **B3 waste:** let it fall for +5. Catching it costs a heart.
- **Trash Storm:** every 30 s the sky goes dark and trash falls twice as fast. Get through it with no mistakes
  for bonus points. Then a **quick quiz** appears: answer right for +50.
- **Clean the place:** as you score, the smog and litter fade. Birds come back at 50% clean, and fish jump at 100%.
- **Pause:** **P** or **Q**, or the **II** button.
- **Game Over / results:** your score, your best, stars, coins earned, how clean the place got,
  and a "Did you know?" fact.

![Quiz](screenshots/quiz.png)
![Level clear](screenshots/level-clear.png)

### Keys (PC), default

| Key | What it does |
|---|---|
| **← →** or **A / D** | Move |
| **SPACE** or **W** | Change to the next bin |
| **1 2 3** or **Z X C** | Swap with mini bin 1 / 2 / 3 |
| **P** or **Q** | Pause |
| **M** | Music on / off |

**2 players:** P1 uses **A D** to move and **W** to change bin. P2 uses **← →** to move and **↑** to change bin.

**Mobile:** hold the ◀ ▶ buttons or drag your finger to move. Tap **SWAP** or a mini bin to change bin.
The bin stops before it reaches a touch button, and trash only falls where the bin can go.

You can change all of this in **CONTROLS**:
- **PC keys:** two keys per action. Click a box, then press any key.
- **Mobile:** choose how you move, the button size, where the buttons go, and whether there's an extra SWAP button.

## Coins, shop and settings

- You earn **1 coin per 10 points**. Story stars and beating the boss give extra.
- The **SHOP** sells bin skins (bamboo, gold, rainbow lids), hats for Penyu (cap, flower, party hat, crown)
  and sparkle colours. Click something you already own to use it.
- **SETTINGS:** music volume, sound-effect volume, and language.

![Shop](screenshots/shop.png)
![Settings](screenshots/settings-indonesian.png)

## Collection

- **Trash-o-pedia:** 19 cards. A card unlocks when you sort that trash right, or meet the B3 item.
  Click a card to read a fact about it.
- **Badges:** 15 to unlock:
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
  - Star Hunter
  - Boss Beater
  - Teamwork
  - Quiz Whiz
  - Compost Champ

If you drag a sprite on the stage in the Scratch editor, Scratch moves it to the front. The game puts every
sprite back in its own layer each time the screen changes (the `layer 01` ... `layer 50` messages).

Best scores, stars, coins, items, cards, badges, keys and settings stay when you click the green flag again.
They are saved with the project if you save it in Scratch.

![Badges](screenshots/badges.png)

## Where the facts come from

- Aluminum recycling saves about 95% of the energy (Mississippi State University Extension). One can is enough to run a
  TV for about 2 hours (US EPA figure quoted by Connecticut DEEP).
- Glass can be recycled again and again without losing quality (Glass Packaging Institute).
- Indonesia 2022 waste: about 42% food scraps, about 19% plastic (SIPSN data reported by Antara).
- Plastic in the ocean can last a very long time (NOAA).
- B3 household waste includes batteries (lead and cadmium), neon lamps (mercury) and spray cans
  (Kompas, RRI, Halodoc). Bandung has special drop-off boxes for them (Detik Jabar).

In real life some items can go in more than one "R", so these groups are just this game's rules.

## Credits

Made by **Hizkia Kenji Ng**, **7K**, **SMP Negeri 3**.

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
