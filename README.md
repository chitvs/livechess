# livechess

Play on Lichess with a real chessboard. A phone films the board, the computer recognises your moves and sends them to Lichess, and reads your opponent's moves out loud so you can play them on the board.

## Table of Contents

- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Installation](#installation)
  - [Prerequisites](#prerequisites)
  - [Installing dependencies](#installing-dependencies)
  - [Phone camera](#phone-camera)
  - [Lichess token](#lichess-token)
- [Usage](#usage)
  - [Calibration](#calibration)
  - [Playing a game](#playing-a-game)
  - [Options](#options)
- [Tips](#tips)
- [Tests](#tests)
- [License](#license)

## How it works

livechess does not recognise pieces. It compares the current image of the board with the image taken when the position was last known, and finds which squares changed. Since the position is known, only one legal move can explain those changes: castling, en passant and captures are handled by the rules of chess, not by the camera. Promotion is always to a queen.

A move is accepted once the image stays still for one second, which means your hand has left the board.

The squares of a move do not all need to change visibly. A black piece leaving a dark square barely changes it, so livechess only requires one square to change clearly, and all the squares of the move to stand out from the rest of the board.

## Project structure

```
src/livechess/
├── __main__.py     # entry point, options, main loop
├── game.py         # game state
├── lichess.py      # Lichess Board API
├── moves.py        # chess logic
├── vision.py       # square by square image comparison
├── calibration.py  # clicking the four corners, straightening the image
├── camera.py       # camera reading in a background thread
├── display.py      # window with the board and the status bar
└── speech.py       # text to speech with espeak-ng
tests/              # unit tests and a simulated game
```

## Installation

### Prerequisites

- Linux
- Python
- espeak-ng
- An Android phone or any webcam
- A Lichess account

### Installing dependencies

Install the system packages:

```
sudo pacman -S python espeak-ng
```

Create a virtual environment and install livechess:

```
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

### Phone camera

The phone streams its camera over Wi-Fi with [Android IP Camera](https://f-droid.org/packages/com.github.digitallyrefined.androidipcamera/).

Install it, start the stream and note the address it shows. Phone and computer must be on the same network. The stream URL is:

```
https://PHONE-IP:4444/video/mjpeg
```

If you set a username and password in the app, add them to the URL:

```
https://user:password@PHONE-IP:4444/video/mjpeg
```

> [!NOTE]
> A USB webcam works too, just pass its index, for example `--camera 0`.

### Lichess token

Create a token with the `board:play` permission [here](https://lichess.org/account/oauth/token/create?scopes[]=board:play&description=livechess), then copy the example file and paste the token into it:

```
cp .env.example .env
```

```
LICHESS_TOKEN=lip_xxxxxxxxxxxx
```

## Usage

Start livechess from the project folder:

```
livechess --camera https://PHONE-IP:4444/video/mjpeg
```

### Calibration

On the first run, set up the pieces in the starting position and click the outer corners of `a1`, `h1`, `h8` and `a8`, in this order. The corners are saved in `~/.config/livechess/corners.json` and reused on later runs.

Run with `--recalibrate` whenever you move the phone or change the zoom.

### Playing a game

Start a game on Lichess, from the website or the app. livechess picks it up automatically and says "Game started".

- **Your turn**: make your move on the board and take your hand away. livechess reads it back and sends it to Lichess.
- **Opponent's turn**: livechess reads the move out loud. Play it on the board and when the board matches, it says "Your turn".

Keys in the window:

| Key     | Action                                                              |
|---------|---------------------------------------------------------------------|
| `r`     | repeat the last announcement                                        |
| `space` | the opponent's move is on the board (use it if livechess missed it) |
| `q`     | quit                                                                |

> [!NOTE]
> The Lichess Board API only allows rapid, classical and correspondence games. Blitz is allowed only in direct challenges and against the computer.

### Options

| Option          | Default | Description                                                    |
|-----------------|---------|----------------------------------------------------------------|
| `--camera`      | `0`     | webcam index, device such as `/dev/video9`, or stream URL      |
| `--game`        |         | follow a specific game ID instead of the first one that starts |
| `--recalibrate` |         | click the board corners again                                  |
| `--threshold`   | `18`    | how much a square must change to count as changed              |
| `--hold`        | `1`     | seconds the image must stay still before a move is accepted    |
| `--rate`        | `160`   | speech speed in words per minute                               |

## Tests

```
pip install -e '.[dev]'
pytest
```

## License

This project is licensed under the MIT License, see [LICENSE](LICENSE).