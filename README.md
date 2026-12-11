# Garden of Inheritance

<img src="guide_images/monastery_garden.png" alt="Garden of Inheritance: Mendel in front of pea plants climbing their stakes in a sunny monastery garden, with an apple tree, a greenhouse and the monastery behind" width="100%">

Sow peas, cross them by hand and count their children: discover Mendel's laws of heredity yourself, in the monastery garden at Old Brno, 1856.

*by Johannes Girstmair, with the assistance of ChatGPT and Claude*

## Getting Started

1. Install **Python 3.10 or newer** from [python.org](https://www.python.org/downloads/)
   (Mac: 3.14.5 or newer).
2. Install the libraries:

       python3 -m pip install pillow pygame-ce numpy matplotlib

3. Start **Garden-of-Inheritance.py**
   - Windows: double-click the file
   - Mac: in Terminal, `python3 path/to/Garden-of-Inheritance.py`

Press **H** in the game for help. For an introduction, see [**the guide**](#the-guide) below.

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

---

# The guide

**Chapters:** [Welcome](#welcome-to-mendels-garden) · [Traits](#the-seven-traits) · [Growing](#growing-peas) · [Crossing](#crossing-peas-by-hand) · [Mendel's laws](#discovering-mendels-laws) · [TIE & tools](#inspect-tie-and-the-other-tools) · [Missions](#missions-and-achievements) · [Visitors](#garden-visitors) · [Settings](#settings-and-screen) · [Keys](#keyboard)

<img src="guide_images/main_numbered.png" alt="The game screen: Mendel's portrait and the action buttons on the left, the date and the clock above, the garden with pea plants in the middle, the row of Mendel's laws at the bottom" width="100%">

1. Mendel's portrait: the season, and rain or snow while it falls.
2. The monastery map: the Friar's quarters start the tutorial, the garden shed opens the settings.
3. The action buttons for the selected plant: Plant, Water (All), Inspect, Harvest seeds, Emasculate, Collect pollen, Pollinate, Remove plant.
4. Date, time, weather and temperature.
5. Messages from the garden.
6. Your seed store.
7. The clock: one hour on, run or pause, Fast Forward, and skip to the next sunny morning.
8. Measure the temperature at the weather station.
9. Genotype Viewer, Trait Inheritance Explorer (TIE) and the Observatory.
10. Switch between your two gardens (keys 1 and 2).
11. The selected plot: plant #1, with its water and health. Its right-hand neighbour shows an emasculated (E) and a pollinated (P) flower.
12. The beehive.
13. Mendel's laws: ticked when unlocked, and the Unlock button.
14. Leave the garden for the welcome window.

**Figure 1. The game screen.** A spring morning in 1856, the clock paused; plant #1 is selected.

---

## Welcome to Mendel's garden

Between 1856 and 1863 the Augustinian friar Gregor Mendel grew and counted thousands of pea plants in the monastery garden at Brno. Garden of Inheritance lets you repeat his work: sow peas, cross them by hand, count what their children look like, and discover the rules of heredity yourself.

It is meant for students meeting genetics for the first time and for teachers who want a hands-on tool. Mendel is often called the father of genetics. For his work in its historical setting, and for what the twentieth century made of heredity, including the rise of eugenics, the first chapters of *The Gene: An Intimate History* by Siddhartha Mukherjee are highly recommended.

### Three ways to play

The welcome window offers them when the game starts:

- **Tutorial**: Abbot Cyril shows you everything step by step, in a garden of its own.
- **Missions**: Mendel's own experiments to repeat, from easy to hard.
- **Free Play**: a new garden of your own.

Below them: **Continue**, **Load garden** and **Exit garden**. The garden saves itself every few minutes and when you leave; File ▸ Save Garden… keeps a named copy.

### Difficulty

| Mode | Ripe pods after | The weather |
|---|---|---|
| Casual | about 30 days | never harms plants; sow any time except mid-November to February |
| Moderate | about 55 days | sowing follows the seasons; effects shown, no plant dies of them |
| Realistic | about 85 days | as in Mendel's Brno: sowing in season, some spots dry out faster, autumn frost ends the year |

Game Settings ▸ Difficulty.

---

## The seven traits

Mendel followed seven characters of the pea, each with two clear-cut forms. The **dominant** form shows whenever a plant carries it at all; the **recessive** one only when the plant carries nothing else. Each form below also has the gene letter the game uses: a capital for the dominant form, so ***II*** and ***Ii*** peas are yellow and only ***ii*** peas are green.

| Trait | Dominant | | Recessive | | Seen | Mendel's F2 |
|---|:-:|:-:|:-:|:-:|---|---|
| Seed shape | <img src="guide_images/seed_shape_round.png" width="44" alt=""><br>round | ***R*** | <img src="guide_images/seed_shape_wrinkled.png" width="44" alt=""><br>wrinkled | ***r*** | on the pea itself: the one you sow and every pea you harvest | 5,474 : 1,850 = 2.96 : 1 |
| Seed colour | <img src="guide_images/seed_color_yellow.png" width="44" alt=""><br>yellow | ***I*** | <img src="guide_images/seed_color_green.png" width="44" alt=""><br>green | ***i*** | on the peas: when they are harvested | 6,022 : 2,001 = 3.01 : 1 |
| Flower colour | <img src="guide_images/flower_color_purple.png" width="44" alt=""><br>purple | ***A*** | <img src="guide_images/flower_color_white.png" width="44" alt=""><br>white | ***a*** | from budding on | 705 : 224 = 3.15 : 1 |
| Plant height | <img src="guide_images/plant_height_tall.png" width="44" alt=""><br>tall | ***Le*** | <img src="guide_images/plant_height_dwarf.png" width="44" alt=""><br>dwarf | ***le*** | on the young plant | 787 : 277 = 2.84 : 1 |
| Pod shape | <img src="guide_images/pod_shape_inflated.png" width="44" alt=""><br>inflated | ***P*** | <img src="guide_images/pod_shape_constricted.png" width="44" alt=""><br>constricted | ***p*** | when the seeds are ripe | 882 : 299 = 2.95 : 1 |
| Pod colour | <img src="guide_images/pod_color_green.png" width="44" alt=""><br>green | ***Gp*** | <img src="guide_images/pod_color_yellow.png" width="44" alt=""><br>yellow | ***gp*** | while the pods develop | 428 : 152 = 2.82 : 1 |
| Flower position | <img src="guide_images/flower_position_axial.png" width="44" alt=""><br>axial | ***Fa*** | <img src="guide_images/flower_position_terminal.png" width="44" alt=""><br>terminal | ***fa*** | from budding on | 651 : 207 = 3.14 : 1 |

**Figure 2. The seven traits, in the game's own icons.** The counts are Mendel's second generation (F2) from his 1866 paper.

---

## Growing peas

### Planting

- Press **Plant**, choose seeds from your store, then click the plots one after another (Esc stops). Hold Ctrl (⌘ on a Mac) to see where the seeds will go.
- Right-click an empty plot: **Plant Seed…** for one seed, **Plant All ▸** to fill the empty plots with a group of seeds, for example the starter seeds (F0) with random traits.
- Your seeds wait in the store: »Seeds« at the top shows how many.

### How a pea grows

<img src="guide_images/help_stages.png" alt="Six pea plants growing from a seedling to a plant with ripe pods" width="100%">

**Figure 3. From seedling to ripe seeds.** After the seed: seedling, young plant, budding, flowering, pod development and mature seeds. The traits appear on the way: height on the young plant, the flowers at budding, pod colour and then pod shape as the pods grow.

### Water and health

The colour of the water bar (or drop) tells how wet the soil is. Only in the middle range does a plant's health recover.

<img src="guide_images/moisture_scale.png" alt="Soil moisture scale: dry 0–25, slightly moist 26–50, evenly moist 51–75, soggy 76–90, waterlogged 91–100" width="700">

**Figure 4. Soil moisture.** Dry and waterlogged soil cost health; evenly moist is the only range where health comes back.

- Health shows as four hearts under the plant (one per quarter) or as a bar (Game Settings ▸ Plants). At 0 the plant dies; yellowish plants are weak, don't recover, and their pollen is unreliable.
- Gregor works in the garden from 6:00 to 19:00, not at night. Rain waters the garden by itself (up to 70) and you can't water while it rains.
- On a hot, sunny midday (25 °C and more, 11 to 16 h) much of the water evaporates: water in the morning or evening. Auto-water can do it for you.

### Time

| Key | Does |
|---|---|
| **Space** | Pause or run the clock |
| **⏵1h** | One hour on |
| **Ctrl + ← / →** | Slower or faster (⌘ on a Mac) |
| **▶▶ or F** | Fast Forward: enter how many days; press again to stop early |
| **▶▶ ☀** | Skip to the next sunny morning |

Fast Forward leaves out what nobody can see at that speed (decorations, tracks, leaves) and draws everything again when it stops. Game Settings ▸ Fast Forward Rendering… sets how often it redraws, and »Full detail during Fast Forward« brings back the older, slower way.

### Weather

Each new garden starts on 1 April 1856. Every day brings its own weather, from Mendel's own records of Brno, and every new garden or mission gets weather of its own. Thunder, heat and frost can stress plants, depending on the difficulty. F10 switches between Mendel's records and random weather.

| <img src="guide_images/w_sunny.png" width="44" alt=""> | <img src="guide_images/w_partly_cloudy.png" width="44" alt=""> | <img src="guide_images/w_cloudy.png" width="44" alt=""> | <img src="guide_images/w_rain.png" width="44" alt=""> | <img src="guide_images/w_thunderstorm.png" width="44" alt=""> | <img src="guide_images/w_snow.png" width="44" alt=""> | <img src="guide_images/w_moon.png" width="44" alt=""> |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| sunny | partly cloudy | cloudy | rain | thunder | snow | night |

**Figure 5. The weather icons** at the top of the screen.

---

## Crossing peas by hand

A cross puts the pollen of one plant, the father, on a flower of another, the mother. Peas pollinate themselves inside the closed flower, so the mother's own anthers must come out first. Everything happens on single flowers: select the plant, press the button, then choose the flower in the Inspect window's flower row.

| <img src="guide_images/help_emasculate.png" alt="Forceps next to an opened pea flower with its stigma, filaments and anthers labelled" width="260"> | <img src="guide_images/help_collect.png" alt="A brush touching the yellow anthers of a white flower" width="260"> | <img src="guide_images/help_pollinate.png" alt="A brush with pollen touching the stigma of an emasculated flower" width="260"> |
|---|---|---|
| **1 · Emasculate the mother (E)**<br>Pluck all ten anthers with the forceps, on a bud or a flower open less than a day. Later, the flower has mostly pollinated itself already, and that can't be undone. | **2 · Collect pollen from the father (C)**<br>Touch ripe anthers with the brush. Inspect the father each day first (A is a quick check). It must be healthy (70 or more). Pollen keeps for that day; up to nine brushes carry pollen at once. | **3 · Pollinate the mother (P)**<br>Bring the brush to the stigma of the emasculated, open flower, in the morning or at noon. The flower grows a pod whose seeds are the children of the cross. |

**Figure 6. The three hand steps of a cross.** Left: the stigma (female) and the anthers on their filaments (male) in an opened flower.

<img src="guide_images/plot_close.png" alt="Three plots side by side; the middle one is selected and shows the badges E and P, the plant number #3, a water drop and four red hearts" width="512">

**Figure 7. A plot up close.** The blue frame marks the selected plot, between two neighbours. Top left, **E**: a flower of this plant is emasculated; **P**: a flower is pollinated. Top right, #3: the plant's number (shown when selected or under the mouse). The drop on the left is the water, the four hearts the health.

### Harvest and the next generation

- When the pods are ripe, **Harvest seeds** (S) takes one pod, Shift+S all of them. In the Inspect window, click a ripe pod to harvest it and see its peas.
- The peas go to your store and can be sown again with Plant, in the same year or the next.
- Tips: emasculate early, use fresh pollen, harvest many seeds from each cross, and keep track of the parents with the TIE.
- Game Settings ▸ Automation ▸ the emasculation and pollination windows can be switched off to do the handwork without them (always on in the tutorial).

---

## Discovering Mendel's laws

When your counts show a law, claim it: select a plant of that generation, press **Unlock** under the garden and name the trait or traits. P are the true-breeding parents, F1 their children, F2 the children of the F1 pollinated by themselves (or by each other).

> **Look at phenotypes only.** Once alleles are shown in the Genotype Viewer, no law can be unlocked any more in that garden. Mendel never saw genes; he found them in his counts.

### 1 · Law of Dominance

Cross two true-breeding plants with contrasting forms of one trait. Every child looks like one parent: that form is dominant, the other seems to have vanished. Needed: at least 16 F1 children, all of the same form.

Not sure a plant breeds true? A plant of the recessive form always does. A dominant-looking one may hide the recessive element: let it pollinate itself and look at a dozen of its children. If any shows the recessive form, it was a hybrid.

<img src="guide_images/flower_color_purple.png" width="44" alt="purple"> **×** <img src="guide_images/flower_color_white.png" width="44" alt="white"> **→** <img src="guide_images/flower_color_purple.png" width="44" alt=""><img src="guide_images/flower_color_purple.png" width="44" alt=""><img src="guide_images/flower_color_purple.png" width="44" alt=""><img src="guide_images/flower_color_purple.png" width="44" alt=""> **…**

**Figure 8. Purple × white.** Every child flowers purple.

### 2 · Law of Segregation, about 3 : 1

Each plant carries two elements for a trait and passes on only one of them, by chance, in each pollen grain and egg. In the F1 hybrid the recessive element hides; in the F2 it comes back in about one plant in four.

- Let the F1 plants pollinate themselves and grow at least 65 F2 plants of that one cross.
- 67.7 to 79.6 % of them must show the dominant form, about 2.1 : 1 to 3.9 : 1. With 65 plants: 45 to 51 dominant ones.

<img src="guide_images/diagram_segregation.png" alt="Yellow and green parent peas, their hybrid yellow children, the four ways their elements meet, and the F2: three yellow peas and one green" width="600">

**Figure 9. Yellow × green, from the parents to the F2,** with the game's letters for seed colour (*I* yellow, *i* green). Diagram after Robin Marantz Henig, *The Monk in the Garden* (2000).

*Chance scatters the count: each pea of a yellow × green hybrid is yellow with a chance of three in four, so 65 F2 peas do not always land inside the game's window. The HTML version of this guide lets you sow 65 peas again and again to see how often they do.*

### 3 · Law of Independent Assortment, about 9 : 3 : 3 : 1

Two traits are passed on independently of each other, as long as their genes are not linked. Cross parents that differ in two traits, for example round yellow × wrinkled green peas. The F1 all show both dominant forms; their F2 shows all four combinations.

- At least 80 F2 plants whose four combinations fit 9 : 3 : 3 : 1, with χ² of 4 or less.

**9** <img src="guide_images/pea_yellow_round.png" width="40" alt="round yellow"> **:** **3** <img src="guide_images/pea_green_round.png" width="40" alt="round green"> **:** **3** <img src="guide_images/pea_yellow_wrinkled.png" width="40" alt="wrinkled yellow"> **:** **1** <img src="guide_images/pea_green_wrinkled.png" width="40" alt="wrinkled green">

**Figure 10. The four combinations in the F2** of round yellow × wrinkled green: 9 : 3 : 3 : 1.

<img src="guide_images/diagram_dihybrid.png" alt="A Punnett square of sixteen pea combinations from a hybrid that carries round, wrinkled, yellow and green" width="560">

**Figure 11. Where 9 : 3 : 3 : 1 comes from.** The hybrid *RrIi* passes on four kinds of elements; their sixteen meetings give 9 round yellow, 3 round green, 3 wrinkled yellow and 1 wrinkled green. Mendel counted 315, 108, 101 and 32.

### Cross calculator

The square shows the four equally likely meetings of the parents' elements, and what the children will carry and look like. An example, seed colour, hybrid × hybrid (*Ii* × *Ii*):

| | ***I*** | ***i*** |
|:-:|:-:|:-:|
| ***I*** | <img src="guide_images/seed_color_yellow.png" width="34" alt="yellow"><br>*II* | <img src="guide_images/seed_color_yellow.png" width="34" alt="yellow"><br>*Ii* |
| ***i*** | <img src="guide_images/seed_color_yellow.png" width="34" alt="yellow"><br>*Ii* | <img src="guide_images/seed_color_green.png" width="34" alt="green"><br>*ii* |

**Genotype (kinds):** 1 *II* : 2 *Ii* : 1 *ii* · **Phenotype (looks):** 3 yellow : 1 green

*The HTML version of this guide has a calculator for any trait and any two parents.*

---

## Inspect, TIE and the other tools

<img src="guide_images/inspect_0.png" alt="The Inspect window of plant number 1: its picture, health and water, the planted seed, its traits, harvested seeds, nine ripe pods and the flower row" width="700">

**Figure 12. The Inspect window (I or Enter).** The planted seed, the traits found so far, the harvested peas, the ripe pods (click one to harvest it) and the flower row, where flowers are chosen for emasculating, collecting pollen and pollinating. The tabs on the left switch to the TIE and the Genotype Viewer; Wildlife lists the visitors the plant had.

### <img src="guide_images/act_TIE.png" width="28" alt=""> Trait Inheritance Explorer (TIE)

Right-click Inspect, or View ▸ Trait Inheritance Explorer: the family tree of the plant, its pods, and the counts of its brothers and sisters, the numbers you need for Mendel's laws. Choose the trait in »Trait shown«; the ratio display gives the counts.

Its **Inheritance** tab stays locked until the plant's genotype has been revealed. Then it draws how the trait came to the plant, and the four ways the plant's own elements meet when it pollinates itself.

**Export Plant** saves the plant as a web page to keep or share, with its family tree, pods, genotype and inheritance diagrams. An exported plant can come back into a garden as a seed.

<img src="guide_images/tie_inherit.png" alt="The TIE's Inheritance tab: the parents of plant 243, their elements, the plant crossed with its own pollen, and the four kinds of seed it gives, with genotype and phenotype ratios" width="700">

**Figure 13. The TIE's Inheritance tab** for a hybrid purple plant: genotype (the kinds) 1 : 2 : 1, phenotype (the looks) 3 : 1. In the style of a diagram in Robin Marantz Henig, *The Monk in the Garden* (2000).

### <img src="guide_images/act_genetics.png" width="28" alt=""> Genotype Viewer (Shift+G)

The plant's genetics: its parents, the seven traits with the alleles of mother, father and plant, what each gene does and where it sits. Showing the alleles ends all law discoveries in that garden.

### <img src="guide_images/act_observatory.png" width="28" alt=""> Observatory

The temperatures measured at the weather station (Measure T). Game Settings ▸ Automation can record them for you.

### <img src="guide_images/act_map.png" width="28" alt=""> The monastery map

The Friar's quarters start the tutorial; the garden shed opens the settings.

---

## Missions and achievements

View ▸ Missions: Mendel's own experiments to repeat, each in a garden of its own (accepting one saves your current garden). The easy missions come first; the medium ones open with the Law of Dominance, the hard ones with the Law of Segregation.

- **Aim**: what to do, with a small picture. **Details**: Mendel's own experiment and how to do it, step by step. **Progress**: the checklist.
- While a mission runs, its badge sits at the top: rest the mouse on it for the checklist (small pictures tell which trait a line counts), click it for the card.
- At the end Abbot Cyril often asks a few questions. A wrong answer does no harm: he comes back later.
- View ▸ Achievements: each mission brings one, and so do many things on the way: the laws, weevils caught, a plant every visitor has been to.

<img src="guide_images/hidden_hybrids_aim.png" alt="The mission card of Hidden Hybrids: its aim, and a picture of three alike yellow F2 peas and one green, arrows to question marks for their own peas" width="520">

**Figure 14. A mission card,** the hard mission Hidden Hybrids.

#### Easy missions

- **A Season in the Garden**: Raise 5 pea plants from the seed to ripe pods.
- **True Breeders**: Find a true breeder for each form of seed shape or seed colour.
- **Just in Time**: Emasculate 3 flowers while they are still buds.
- **Weevil Patrol**: Catch 5 pea weevils before they creep into the flowers.
- **The Magnificent Seven**: Find both forms of all seven traits in your own harvest.
- **Contrasting Characters**: Cross the two forms of a trait.
- **Four Generations**: Follow two lines through 4 generations of self-pollination.
- **The Law of Dominance**: Prove true breeders, cross them, unlock the first law.

#### Medium missions

- **The Hidden Form Breeds True**: Show that the recessive form breeds true.
- **A Mixed Pod**: Find a pod with two kinds of pea in it.
- **White Islands**: Surround 3 white-flowering plants with purple ones.
- **Equal Partners**: Show that mother and father pass on their traits equally.
- **The Test Cross**: Hybrid × recessive gives 1 : 1.
- **The Dominant Seven**: Breed one plant with all seven dominant forms.
- **Plant Roulette**: Read a family tree in the TIE and predict the seeds.
- **The Law of Segregation**: Show the 3 : 1 and unlock the second law.

#### Hard missions

- **Hidden Hybrids**: Tell true-breeding F2 plants from hidden hybrids.
- **The Hidden Seven**: Breed one plant with all seven recessive forms.
- **Mendel's Numbers**: Come as close to 3 : 1 as Mendel did, with over 100 F2 plants.
- **True to Type**: Breed a line true for three random traits.
- **Keep the Hybrid Alive**: Keep a hybrid line going for six generations, finding a hybrid by its offspring in each.
- **The Double Backcross**: Two-trait hybrid × double recessive: 1 : 1 : 1 : 1.
- **Two Traits at Once**: Show 9 : 3 : 3 : 1 and unlock the third law.

<details>
<summary><b>Hidden Hybrids: the answer (spoiler)</b></summary>

A yellow F2 pea may carry only yellow or hide green as well, and looks alone can't tell. Let each pollinate itself: one in three gives only yellow peas and breeds true, two in three are hidden hybrids. Behind the 3 : 1 of the F2 lies 1 : 2 : 1, which Mendel wrote A + 2Aa + a.

<img src="guide_images/diagram_one_two_one_done.png" alt="The full diagram: parents, hybrids, the F2 as II, Ii, Ii, ii, and their own peas: all yellow, 3 : 1, 3 : 1, all green" width="560">

**Figure 15. The F2 and its own peas (F3).** Diagram after Robin Marantz Henig, *The Monk in the Garden* (2000).

</details>

---

## Garden visitors

Now and then visitors come into the garden (Game Settings ▸ Wildlife). The Inspect window's Wildlife tab lists which ones came to each plant.

| | |
|:-:|---|
| <img src="guide_images/bee2_frame1.png" width="56" alt=""> | **Bees** visit the flowers, and the little flowers in the grass of empty plots. |
| <img src="guide_images/act_beehive.png" width="56" alt=""> | **The beehive** in the garden is their home: click it for its story. |
| <img src="guide_images/butterfly3_frame1.png" width="56" alt=""> | **Butterflies** come for the flowers too. |
| <img src="guide_images/bruchus_pisi_frame1.png" width="56" alt=""> | **The pea weevil** (*Bruchus pisi*) is a pest: click it to catch it. Caught weevils go into a jar. |
| <img src="guide_images/crow.png" width="56" alt=""> | **A crow** comes down now and then, by day, without rain, at real time or a little faster. It hops from plot to plot; click it and it flies away. Game Settings ▸ Wildlife ▸ Birds. |

**Figure 16. The visitors**, as drawn in the game.

---

## Settings and screen

Game Settings ▸ All Settings… holds everything in one window, in tabs.

| Tab | What it holds |
|---|---|
| <img src="guide_images/set_difficulty.png" width="24" alt=""> **Difficulty & Speed** | Casual, Moderate or Realistic; how fast time runs. |
| <img src="guide_images/set_daynight.png" width="24" alt=""> **Garden** | Day and night, the grass texture and its blur, drawn soil beds, the stone border, Mendel's picture. |
| <img src="guide_images/set_hearts.png" width="24" alt=""> **Plants** | How plants are drawn (with a picture of each style), health as hearts or a bar, water as a drop or a bar, the selected plant's info. |
| <img src="guide_images/set_perf.png" width="24" alt=""> **Performance** | Performance mode, twilight at the fastest speeds, how often growing plants are redrawn, Fast Forward, and what costs the most. |
| <img src="guide_images/set_bird.png" width="24" alt=""> **Wildlife** | Bees, butterflies, weevils, the crow, and how often they come. |
| <img src="guide_images/set_autowater.png" width="24" alt=""> **Automation** | Auto-water (also in Fast Forward), auto-record temperatures, the emasculation and pollination windows. |
| <img src="guide_images/set_speaker.png" width="24" alt=""> **Audio** | Sound effects and music. |
| <img src="guide_images/set_grid.png" width="24" alt=""> **Garden Setup** | The garden size wizard, fitting the window to the screen, full screen. |

The game fits itself to your screen when it first starts; F11 switches full screen (on by default, except on a Mac). Performance mode, twilight and how often plants are redrawn matter most on slower computers; the Performance tab has a table of what costs the most. F3 shows a frame-rate meter, Shift+F3 a 20-second performance report.

---

## Keyboard

Press H in the game for the full Help. Ctrl is ⌘ on a Mac, Alt is Option.

| Key | Does |
|---|---|
| **H** | Help |
| **Space** | Pause or run the clock |
| **Ctrl + ← / →** | Slower or faster |
| **F** | Fast Forward (again: stop) |
| **Arrow keys** | Move the selection |
| **Shift + arrows** | Select a row or column |
| **Ctrl + A** | Select all plots |
| **1 / 2** | Switch garden |
| **I or Enter** | Inspect |
| **w / Shift+W** | Water the selected plants / all |
| **E** | Emasculate a flower |
| **C** | Collect pollen |
| **P** | Pollinate |
| **A** | Quick check: ripe anthers today? |
| **S / Shift+S** | Harvest one pod / all pods |
| **X or Delete** | Remove the selected plant |
| **Shift+X** | Remove all plants |
| **Shift+G** | Genotype Viewer |
| **Alt (hold)** | Outline the selected plant's brothers and sisters |
| **Esc** | Stop planting, put the watering can away |
| **F11** | Full screen on or off |
| **F10** | Mendel's weather records or random weather |
| **F3 / Shift+F3** | Frame-rate meter / performance report |

---

## The garden awaits

You now have everything you need. Begin with simple crosses, observe carefully, and let the patterns reveal themselves. Genetics rewards patience: review your records and enjoy the discovery. Mendel spent nearly a decade breeding thousands of pea plants; here you can find the same principles of inheritance in a day or two of careful work.

Happy gardening, and may your experiments reveal the beautiful patterns of heredity!

### Sources

- Gregor Mendel, *Versuche über Pflanzen-Hybriden* (1866): the F2 counts in Figure 2 and Figure 11.
- Robin Marantz Henig, *The Monk in the Garden* (2000): the style of Figures 9, 13 and 15.
- Siddhartha Mukherjee, *The Gene: An Intimate History* (2016).
- Mariana Ruiz (LadyofHats), [*Mendel seven characters*](https://de.wikipedia.org/wiki/Datei:Mendel_seven_characters.svg) (Wikimedia Commons, public domain): the template for the game's trait icons.

### Acknowledgements

Many thanks to Pavel Tomancak for his enthusiastic support, and to Patrick Egger for his help breaking a big old Python file down into smaller pieces.

*All pictures are from the game. Its version of 11 December 2026.*

---

## License

BSD 3-Clause License – see the LICENSE file.
