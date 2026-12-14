# Garden of Inheritance

<img src="readme_images/garden.png" alt="Garden of Inheritance: Mendel in front of pea plants climbing their stakes in a sunny monastery garden, with an apple tree, a greenhouse and the monastery behind" width="100%">

Sow peas, cross them by hand and count their children: discover Mendel's laws of heredity yourself, in the monastery garden of Staré Brno, where Gregor Mendel grew and counted his peas for eight years, from 1856 to 1863.

<p align="center">
  <a href="https://jgirstmair.github.io/Garden-of-Inheritance/Garden_of_Inheritance_Guide.html"><img src="readme_images/see_the_guide.png" alt="See the Guide" width="300"></a>
</p>

## Getting Started

1. Install **Python 3.10 or newer** from [python.org](https://www.python.org/downloads/)
   (Mac: 3.14.5 or newer).
2. Install the libraries:

       python3 -m pip install pillow pygame-ce numpy matplotlib

3. Start **Garden-of-Inheritance.py**
   - Windows: double-click the file
   - Mac: in Terminal, `python3 path/to/Garden-of-Inheritance.py`

Press **H** in the game for help. For an introduction, see the
[**guide**](https://jgirstmair.github.io/Garden-of-Inheritance/Garden_of_Inheritance_Guide.html).

<details>
<summary><b>Which libraries are needed?</b></summary>

| Library | For | |
|---|---|---|
| pillow | images | required |
| pygame-ce | music and sounds | optional: without it the game is silent |
| numpy | smoother animal animations | optional |
| matplotlib | the temperature plot in the Observatory | optional |

Install them with the same Python you start the game with
(e.g. `python3.14 -m pip install ...`).
`pygame-ce` is the community edition of pygame; it also works on Python 3.14,
where the original `pygame` does not install yet. The original works too on
older Pythons.

Everything else (tkinter, json, csv, ...) comes with Python.
On Linux, tkinter is installed separately: `sudo apt install python3-tk`.
</details>

<details>
<summary><b>Notes for Windows</b></summary>

- When installing Python, tick **"Add Python to PATH"**.
- The game starts in full screen (F11 switches it); this gives room for an
  extra row of plots.
</details>

<details>
<summary><b>Notes for Mac</b></summary>

- Use **Python 3.14.5 or newer from python.org**: its Tcl/Tk 9 draws the
  window much faster. Homebrew (`brew install python-tk@3.14`) works too.
- Avoid Apple's built-in Python (`/usr/bin/python3`): its old Tk is unreliable.
- Pythons with Tk 8.6 (e.g. Miniforge/conda) work but feel slower with a big
  garden; the game then moves the clock and animals in bigger steps.
- The game starts in a window, not in full screen.
</details>

<details>
<summary><b>Hardware</b></summary>

| | Minimum | Recommended |
|---|---|---|
| Processor | 2 cores | 4 cores or more |
| Memory | 4 GB | 8 GB |
| Screen (after zoom) | 1280 × 720 | 1920 × 1080 or more |

"After zoom" is the resolution divided by the display scaling:
3840 × 2400 at 225 % is 1707 × 1067. The game adapts to the screen on first
start, and the garden-size wizard suggests a garden that fits.
</details>

## Credits

Music and sound effects, with thanks to their
authors, from [OpenGameArt.org](https://opengameart.org):

| Used for | Work | Author | License |
|---|---|---|---|
| Winter music | [Snowfall (Looped ver.)](https://opengameart.org/content/snowfall) | Kistol (Joseph Gilbert) | CC0 |
| Main theme (piano) | Bedazzled (2020) | Kistol (Joseph Gilbert) | |
| Main theme (island) | [Feel Good Island Loop](https://opengameart.org/content/feel-good-island-loop), from [Feel Good Island](https://opengameart.org/content/feel-good-island) (bass lowered) | Brandon Morris; loop by AntumDeluge | OGA-BY 3.0 / CC0 |
| Main theme (forest ambience) | [Forest Ambience](https://opengameart.org/content/forest-ambience) (Ludum Dare 29) | TinyWorlds (Rick Hoppmann) | CC0 |
| Main theme (calm piano) | Vaporware, from the Pixelsphere soundtrack ([Calm Piano 1 (Vaporware)](https://opengameart.org/content/cc0-audio-uploader-cynicmusic)) | The Cynic Project / cynicmusic.com / pixelsphere.org | CC0 |
| Watering | [40 CC0 water / splash / slime SFX](https://opengameart.org/content/cc0-audio-uploader-rubberduck) | rubberduck | CC0 |
| Harvest All, plop | from [rubberduck's CC0 SFX packs](https://opengameart.org/content/cc0-audio-uploader-rubberduck) | rubberduck | CC0 |
| Button clicks, harvesting, sowing | from the [RPG Sound Pack](https://opengameart.org/content/rpg-sound-pack) | artisticdude | CC0 |
| Crow calls | [Crow caw](https://opengameart.org/content/crow-caw) (made louder) | zeroisnotnull | CC0 |

CC0 means public domain: credit is not required, but gladly given.

## License

BSD 3-Clause License – see the LICENSE file. The BSD license covers the
game's code; the music and sounds listed under Credits keep their own licenses.
