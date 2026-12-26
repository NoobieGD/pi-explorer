# Pi Explorer 1.1.4

## Choose where files go

Open **Generate → Storage folders** in the desktop app. You can put calculations, imports, caches and logs on one drive, temporary native work on another, and exported text and PNG captures in a third folder. Paths persist across restarts. Switching folders leaves files in place and reopens the selected folder’s last dataset. Leave the export folder blank for browser downloads.

For native calculations, the planner checks available space on each drive. Same-volume results use a rename. Across volumes, the worker copies in bounded blocks, checks the completed size and only then publishes the file. The 2 GiB free-space reserve applies to each participating volume.

## Choose a calculation engine

- **Auto** keeps CPU arithmetic as the default. GMP can overlap the integer square root and large multiplications on multicore computers. The worker skips unused products, factors powers of two out of denominators, loads fewer dependencies at startup and hashes digits as it writes them.
- **PyTorch CUDA + GMP** is experimental. On Windows, run **Select CUDA Python.cmd** and select the trusted Python interpreter from your GPU-enabled PyTorch environment. On other platforms, set `PI_EXPLORER_TORCH_PYTHON` to that interpreter. The helper tests integer operations on available devices and sizes transfers to available GPU memory.
- **WebGPU + BigInt** is available in **HTML Version/index.html** and the desktop **WebGPU edition** link. It uses the browser’s adapter limits and requires no Python installation. It has separate browser storage. Digit exports open a file picker when supported.

Both GPU options compute batches of integer coefficients for π. The CPU checks those coefficients, merges the series, takes the square root and produces decimal digits using exact integer arithmetic. A missing or incompatible GPU triggers CPU fallback. The other five constants retain their CPU algorithms. Select **Fresh calculation** to bypass a cached result.

## Measurements

Fresh Auto calculations on one eight-logical-CPU Windows computer with Python 3.13 and GMP 6.3, without y-cruncher. Each timed run launched a separate worker in a new output folder. Times include process startup and saving digits. Runs alternated between versions, and all resulting digits matched.

| Decimal places | 1.1.3 median | 1.1.4 median | Trials per version |
| ---: | ---: | ---: | ---: |
| 100,000 | 0.626 s | 0.419 s | 5 |
| 1,000,000 | 1.507 s | 1.399 s | 5 |
| 2,000,000 | 3.214 s | 2.745 s | 3 |

In a separate two-million-digit comparison, a Quadro running PyTorch 2.7.1 with CUDA 11.8 took 8.74 s including startup. Auto took 2.74 s. The outputs were byte-identical. PyTorch startup and transfers can outweigh GPU work. Results depend on hardware, drivers and system load. These measurements do not predict performance on billion-digit calculations.

The distribution scan now tracks repeated-run boundaries without allocating several full-size index arrays. Search benchmarks also work on machines without the optional scanner DLL.

## Validation and upgrade

- 84 Python tests passed and 10 optional native tests were skipped. All 28 JavaScript tests passed.
- Chrome’s WebGPU worker matched one million bundled π digits. Firefox and WebKit completed 10,000-digit calculations using CPU fallback.
- Desktop checks covered CUDA, folder switching and reopening, and text and PNG exports. Simulated separate volumes covered disk admission, transfer interruption and publication. Native disk calculations were not benchmarked in this release.

Close the previous desktop server before starting this version. Extract the full source archive, run **Setup Pi Explorer.cmd**, then **Start Pi Explorer.cmd**. To reuse an earlier dataset, select its existing data folder. The standalone ZIP contains the browser edition only.
