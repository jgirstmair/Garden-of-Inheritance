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

## License

BSD 3-Clause License – see the LICENSE file.
