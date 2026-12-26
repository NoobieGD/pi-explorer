# pi-explorer
Explore and search the decimal digits of π, e, √2, √3, √5 and the golden ratio. All computation runs locally.

## New in 1.1.4

- Open **Generate → Storage folders** to choose separate locations for datasets, native scratch space and exports. Use **Browse** or type an absolute path. Changing folders leaves existing files in place. Select an earlier folder to reopen its last dataset.
- **Auto** uses CPU arithmetic. The exact GMP engine now overlaps large multiplications and the integer square root on multicore machines. See [measurements and limitations](RELEASE-v1.1.4.md).
- For experimental GPU-assisted π generation, choose **PyTorch CUDA + GMP** on desktop or **WebGPU + BigInt** in the [standalone edition](HTML%20Version/READ%20ME.txt). Both check integer results and fall back to CPU arithmetic if unavailable. Check **Fresh calculation** to bypass cached digits. Other constants continue to use their specialized CPU engines.

The default data folder is still `data/`. Work files go into a `native-output/` subdirectory of the selected scratch folder. When the folders are on different drives, the planner accounts for the staged native result and the final copy. Leave the exports field blank to keep browser downloads. A small `.local-settings.json` beside the app remembers these choices. Bookmarks and UI preferences stay in your browser.

## Optional CUDA setup

On Windows, run **Select CUDA Python.cmd** and select the trusted `python.exe` in your existing PyTorch CUDA environment. This checks real GPU integer operations and saves its path locally in `.torch-python`. The regular application environment stays separate. You can also set `PI_EXPLORER_TORCH_PYTHON` to the interpreter path before starting Pi Explorer. That variable takes precedence. Without either setting, the app checks `.venv-cuda`, `.venv-quadro` and then its own Python.

No GPU driver, CUDA toolkit or PyTorch build is installed by Pi Explorer. The driver, PyTorch build and GPU must support one another. The active engine or fallback reason appears in Generate. The CPU often wins on elapsed time, especially when starting PyTorch.

## Browser, macOS and Linux

Open **HTML Version/index.html** directly, or click **WebGPU edition** on desktop. The browser uses its own storage and offers a save dialog for exported digits where supported. It cannot change desktop folders. WebGPU requires a compatible browser, driver and security context. A missing or blocked adapter falls back to the BigInt worker.

For the desktop server on macOS and Linux, use a 64-bit Python installation with wheels for the pinned dependencies. Run these commands from the project folder.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py
```

GMP and MPFR work independently of the optional Windows tools. Disk-backed generation requires a supported native backend. If the Tk folder picker is unavailable, type the full path.

## Run on Windows

Extract the complete source folder, run **Setup Pi Explorer.cmd**, then **Start Pi Explorer.cmd**. The setup launcher detects Python rather than requiring a separate Python 3.12 installation. See [launcher instructions](LAUNCHER-FIX.md).

## y-cruncher and benchmarks

Extract the complete official y-cruncher distribution, including its Binaries folder, under `vendor/y-cruncher/`. A single installation is detected automatically. For another location or several copies, set `PI_EXPLORER_YCRUNCHER` to the full `y-cruncher.exe` path before starting the app. This integration was verified with release 0.8.7.9547b.

Native errors stay visible in the app and `last-computation-error.log` in your selected data folder. A silent native launch times out after 45 seconds; active calculations are not limited to 45 seconds. Large diagnostic output is drained continuously so it cannot block the worker monitor.

Tuning works without a private reference dataset. Scan benchmarking accepts existing TXT, YCD and MPT datasets. Run `python benchmarks/tune_native.py --check` for preflight without starting a calculation. The full tuner still runs its advertised benchmarks.

See [native startup fixes and validation](NATIVE-STARTUP-FIX.md) and [supported constants](MULTI-CONSTANTS.md). Computed datasets, scratch files, virtual environments and third-party executables are excluded from this repository.

## v1.1.3 search update

See [the v1.1.3 changelog and measurements](RELEASE-v1.1.3.md) for the source-only search improvements and their limits.
