<p align="center">
    <img src="assets/scatter-sbs-cross.gif">
</p>

# FUSED: Free-view Utility for Stereoscopic Exploration of Data

FUSED is a data visualization tool for 3D scatter and surface plots. FUSED can generate both side-by-side and random-dot (auto)stereogram interactive visualizations of 3D data. Both visual modes can be free-viewed (requiring no special glasses or hardware). FUSED also generates standard 2D projections for reference.

FUSED started as a learning platform for stereographic image generation, and as such, all rendering code is self-contained.

## Features

FUSED supports both wall-eyed and cross-eyed viewing modes, as well as both perspective and orthographic projections.

### Side-by-side stereograms

Side-by-side stereograms present the same 3-dimensional scene from slightly different perspectives, mimicking binocular sight. This viewing mode has the benefit of maintaining shading and fine details. When properly viewed, you will see three copies of the plot, with the middle copy presenting the 3-dimensional illusion.

![SideBySide](assets/surface-sbs-cross.png)
(**cross-eyed** viewing method)

### Autostereograms

My original interest was in generating random-dot autostereograms. In practicality, autostereograms are not well suited to scatter plot data; however, for surface plots they can be interesting to explore for texture.

![Autostereogram](assets/surface-auto-cross.png)
(**cross-eyed** viewing method)

## Installation

### Prerequisites
* A C++17 compiler
* CMake $\ge$ 3.16
* [Eigen3](https://eigen.tuxfamily.org/)
* [SDL2](https://www.libsdl.org/)

Header-only dependencies (`stb`, `csv-parser`, and `argparse`) are fetched automatically at configure time via CMake `FetchContent`.

On Debian/Ubuntu:
```bash
sudo apt install build-essential cmake libeigen3-dev libsdl2-dev
```

### Build

To build the FUSED executable:

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j$(nproc)
```

You can, optionally, run the unit test suite:

```bash
ctest --test-dir build
```

### Install

Install the binary somewhere on the executable path:

```bash
cmake --install build --prefix ~/.local
```

## Usage

FUSED supports visualizing surface data or 3-dimensional pointwise data. You specify the type of plot as a subcommand:

```bash
fused scatter <file.csv> [options]
fused surface <file.csv> [options]
```

Examples:

```bash
fused scatter examples/scatter_helix.csv --mode sbs --scale isotropic
fused surface examples/surface_sinc.csv --mode sbs --view wall
```

You can get a full list of options with the "--help" flag:

```bash
fused scatter --help
fused surface --help
```

### Input Data Formats

Both subcommands accept CSV files. All numeric entries must be finite.

#### Scatter

Scatter data is a simple 3 column (x, y, z) table. A single non-numeric header row will be skipped if present.

```csv
x,y,z
5.0,0.0,0.0
4.93,0.79,0.25
...
```

#### Surface

A bordered $(M + 1) \times (N + 1)$ matrix representing $z(y, x)$ on a rectilinear grid ($M \ge 2$, $N \ge 2$):

* Cell (0, 0) is ignored (may be blank or a label such as y/x).
* Row 0 (columns 1..N) contains the x coordinates.
* Column 0 (rows 1..M) contains the y coordinates.
* The remaining $M \times N$ interior holds the z values, with rows aligned to y and columns aligned to x.

```csv
y/x,-8.0,-7.68,-7.36
-6.0,0.065,0.120,0.162
-5.7,0.112,0.158,0.184
...
```

Helper export scripts for MATLAB/GNU Octave and R are included to write matrices directly in these formats. These can be found in the **utility** directory.

### Command Line Options

#### Shared Options (`scatter` and `surface`)

| Option | Values / Range | Default | Description |
| :--- | :--- | :--- | :--- |
| `--scale` | `anisotropic` \| `isotropic` | `anisotropic` | Axis normalization mode |
| `--ticks` | integer >= 2 | `5` | Number of axis ticks |
| `--grid-thickness` | float > 0 | `0.012` | Grid line thickness |
| `--mode` | `2d` \| `sbs` \| `auto` | `2d` | Initial visual mode (`Reference2D`, `Side-By-Side`, `Autostereogram`) |
| `--view` | `cross` \| `wall` | `cross` | Stereoscopic viewing mode |
| `--proj` | `perspective` \| `ortho` | `perspective` | Camera projection type |
| `--width` | integer >= 2 | `1280` | Window width in pixels |
| `--height` | integer >= 2 | `720` | Window height in pixels |
| `--eye-sep` | float in `[0.0, 0.25]` | `0.1` | Stereo eye separation ratio |
| `--convergence` | float (`4.2 + val > 0.1`) | `1.5` | Stereo convergence offset |
| `--title` | string | `FUSED` | Window title prefix |

#### `scatter`-Only Options

| Option | Values / Range | Default | Description |
| :--- | :--- | :--- | :--- |
| `--radius` | float > 0 | `0.04` | Scatter sphere radius |
| `--subdivisions` | integer >= 0 | `1` | Icosphere subdivision level |

### Key-commands inside the visualization

With the visualization open, the following interactive commands allow you to modify the view:

| Input | Action |
| :--- | :--- |
| **Left-drag** | Orbit camera (azimuth / elevation) |
| **Scroll wheel** | Zoom (camera distance in perspective; half-height in orthographic) |
| `s` | Cycle visual mode (`Reference2D` -> `Side-By-Side` -> `Autostereogram`) |
| `v` | Toggle viewing mode (`Cross-Eyed` / `Wall-Eyed`) |
| `p` | Toggle projection (`Perspective` / `Orthographic`) |
| `f` | Toggle 3D back-wall grid |
| `l` | Toggle axis tick labels (when grid is visible) |
| `g` | Toggle fusion guide dots (`Side-By-Side` and `Autostereogram`) |
| `[` / `]` | Decrease / increase eye separation ratio |
| `-` / `=` | Decrease / increase convergence offset |
| `r` | Reset camera and stereo parameters |
| `q` / `Esc` | Quit |

## Viewing Tips

Free-viewing stereograms, whether side-by-side or autostereogram, can take some practice. Two methods, **cross-eyed** and **wall-eyed**, can be used to adjust focus to attain the three dimensional illusion. Some experimentation will help identify which mode works best for you. 

The visualization, by default, puts two small dots at the upper center of the image. These can be used to adjust your focus to the proper point: as you allow your focus to relax, these dots will split into 2 dots each. If you continue to allow your focus to adjust, the illusory inner dots will move toward each other. When they overlap, so that you see only 3 dots, you have reached the proper focal adjustment for the image. 

## License

[MIT](https://mit-license.org/)

## Acknowledgement

Google Gemini was instrumental in learning how to generate these images. Most of the code for FUSED is hand written, though I did have Gemini generate some of the more mundane code pieces (specifically, file IO, command line processing, unit tests, and cmake files).
