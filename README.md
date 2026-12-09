# Raspberry Pi sports scoreboard

A Python scoreboard for a Raspberry Pi 3 and two horizontally daisy-chained 64×64 HUB75 RGB panels. The panels form a 128×64 display. It rotates through college football, NFL, NBA, NHL, and PGA event pages, displaying scores and team logos when the feed provides them.

## What the starter does (and doesn't do)

- Reads event data from ESPN's public, undocumented scoreboard endpoints. They can change, rate-limit, or be unavailable; for a dependable public installation, use a licensed provider and follow its terms.
- Fetches team logos from the URLs in event data and caches them in memory. It does not contain a complete bundled logo library; logos may be missing if a feed omits one or the image cannot be fetched.
- The current PGA page displays tournament name and status only. It does not fetch player leaderboard positions or strokes. Add a golf leaderboard source/provider for those scores.
- Shows “No games or scores available” when no events are returned, such as during an off-season or after a network/API error.

## Hardware

- Raspberry Pi 3 with 40-pin GPIO header and Raspberry Pi OS.
- Adafruit RGB Matrix Bonnet/HAT compatible with the Pi's 40-pin header.
- Two 64×64 HUB75 panels, connected side-by-side in one daisy chain.
- Suitable regulated 5V supply for the panels, panel power wiring, and HUB75 IDC cable.

**Power and wiring:** power the Pi and panels according to their manufacturers' instructions. The panels need a separate supply sized for their maximum current; do not power both panels through the Pi or assume the Bonnet supplies panel current. Verify polarity before powering up. Connect the Bonnet's HUB75 output to the first panel's `IN`, then connect the first panel's `OUT` to the second panel's `IN`. Confirm the panel scan/multiplexing type and any Bonnet jumper requirements for your exact hardware. Never connect or disconnect panel power while energized.

Two 64×64 panels chained horizontally require `--rows 64 --cols 64 --chain 2`. The library's `cols` value is the width of one panel, not the combined width.

## Raspberry Pi software setup

The matrix library drives GPIO directly. Use a Raspberry Pi OS version and library build supported by the upstream project, and consult its current `README.md`, `bindings/python/README.md`, and `wiring.md` if a command below differs for your OS or Bonnet revision.

1. Update the Pi and install build/runtime packages:

   ```bash
   sudo apt update
   sudo apt install -y git build-essential python3-dev python3-pip python3-pillow cython3 python3-setuptools
   ```

2. Disable the onboard audio driver if required by the matrix library/GPIO configuration. On Raspberry Pi OS this is commonly done by adding `blacklist snd_bcm2835` to `/etc/modprobe.d/blacklist-rgb-matrix.conf`, then rebooting. Do not blindly run `update-initramfs` on Raspberry Pi OS; follow the OS-specific upstream instructions.

3. Build and install the Python binding from the upstream project:

   ```bash
   git clone https://github.com/hzeller/rpi-rgb-led-matrix.git
   cd rpi-rgb-led-matrix
   make build-python
   sudo make install-python
   cd ..
   ```

   If the upstream build instructions have changed, follow them instead. The Python module is named `rgbmatrix`.

4. Get this project and install its Python dependency:

   ```bash
   git clone https://github.com/garrett216/sports-scoreboard.git
   cd sports-scoreboard
   python3 -m pip install --user -r requirements.txt
   ```

   On Raspberry Pi OS versions that mark the system Python as externally managed, use a virtual environment for Pillow or install the OS package (`python3-pil`). Ensure the Python interpreter used with `sudo` can import both `PIL` and the installed `rgbmatrix` binding; the upstream matrix binding is commonly installed system-wide.

5. Test without hardware first:

   ```bash
   python3 scoreboard.py --simulate
   ```

   The simulator prints the active sport and image dimensions. It still needs internet access to retrieve event data.

6. Run on the display. Direct GPIO access typically requires root; run only code you trust as root:

   ```bash
   sudo python3 scoreboard.py --rows 64 --cols 64 --chain 2 --parallel 1 --gpio-mapping adafruit-hat
   ```

   Use `--gpio-mapping adafruit-bonnet` instead if that is the mapping name required by your Bonnet/library version. Stop with Ctrl+C. Adjust GPIO slowdown and other panel options only after checking the library's docs and panel specifications.

## Options

```text
--simulate              Do not initialize matrix hardware
--rows 64               Panel height
--cols 64               Width of one panel
--chain 2               Number of horizontally daisy-chained panels
--parallel 1            Number of parallel chains
--gpio-mapping NAME     GPIO mapping (commonly adafruit-hat or adafruit-bonnet)
```

The display refreshes event data about once a minute and changes pages every eight seconds. Changing `REFRESH_SECONDS` and `PAGE_SECONDS` near the top of `scoreboard.py` changes those intervals.

## Troubleshooting

- **No output / wrong geometry:** verify panel `IN`/`OUT` order, chain length, rows/columns, GPIO mapping, panel scan type, and Bonnet seating. Test the upstream library's own demo before this application.
- **Flicker or unstable display:** use a properly rated supply and short, secure power leads; check the panel type and upstream GPIO timing guidance. Tune `gpio_slowdown` only as documented for your Pi and panel.
- **`ModuleNotFoundError: rgbmatrix`:** build/install the Python binding for the Python version running the program, and check `sudo`'s Python environment.
- **No games:** verify network/DNS access, try the ESPN endpoint in a browser, and remember that some leagues have no active games at certain times. The feed is unofficial and can change.
- **Missing logos:** check that the Pi can reach the image URLs. Logos are downloaded on demand and cached only until the process exits.

## Logo and data rights

Team names, logos, and live sports data may be subject to provider terms and third-party rights. This starter downloads images referenced by the data feed; check applicable permissions before redistribution or commercial use.
