# Passive Sonar Detection System

Lightweight passive sonar localization and visualization using TDOA (GCC-PHAT) and the Chen & Ho solver.

**What this repo contains**
- Core scripts to preprocess audio and run both real-audio and synthetic simulations
- Documentation about the noise filter and direction detection
- Small test scripts for algorithm verification

**Quick summary of important files**
- [passive_sonar_real.py](passive_sonar_real.py): real-audio simulation and GUI visualization
- [passive_sonar_sim.py](passive_sonar_sim.py): synthetic/simulated signals (no external audio required)
- [prepare_audio.py](prepare_audio.py): helper that uses the noise filter to produce *_clean.wav files
- [noise_filter.py](noise_filter.py): spectral-subtraction noise cleaner
- [test_real_audio.py](test_real_audio.py), [test_sonar_logic.py](test_sonar_logic.py): simple tests
- [HOW_DIRECTION_DETECTION_WORKS.md](HOW_DIRECTION_DETECTION_WORKS.md), [NOISE_FILTER_README.md](NOISE_FILTER_README.md): design & usage notes

**Note about audio data**
This repository may contain WAV/MP3 files used during development. Large audio files (raw or cleaned) are not recommended to commit to GitHub. See the "Files to exclude" section below.

## Prerequisites
- Python 3.8 or newer (3.10+ recommended)
- Recommended: create and use a virtual environment

## Install dependencies
Create and activate a virtual environment (PowerShell):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Or with pip directly (quick):

```powershell
pip install numpy matplotlib librosa soundfile scipy
```

## Step-by-step: Prepare and run

1) Prepare (clean) real audio files

	- Place your raw audio files in the repository root (or `data/` folder). By default `prepare_audio.py` looks for `data1.wav`, `data2.wav`, and noise files `water_sound.mp3` and `Free Whale Sound Effects Download.mp3`.

```powershell
python prepare_audio.py
```

This will produce cleaned files like `data1_clean.wav` and `data2_clean.wav` which are used by the real-audio simulator.

2) Run the real-audio passive sonar visualization

```powershell
python passive_sonar_real.py
```

Make sure the cleaned files (`data1_clean.wav`, `data2_clean.wav`) are present in the repository root.

3) Run the synthetic simulator (no external audio required)

```powershell
python passive_sonar_sim.py
```

4) Run quick tests (non-GUI)

```powershell
python test_real_audio.py
python test_sonar_logic.py
```

## Files to include in your GitHub repo
- `passive_sonar_real.py`, `passive_sonar_sim.py`, `prepare_audio.py`, `noise_filter.py`
- `test_real_audio.py`, `test_sonar_logic.py`
- `HOW_DIRECTION_DETECTION_WORKS.md`, `NOISE_FILTER_README.md`, `README.md`, `requirements.txt`, `.gitignore`

## Files recommended to exclude (do not commit large binaries)
These files are large audio assets created during development. Do not upload them to GitHub unless you intentionally want the dataset in the repo.

- `data1.wav`, `data2.wav`, `input.wav`
- `water_sound.mp3`, `Free Whale Sound Effects Download.mp3`
- `data1_clean.wav`, `data2_clean.wav` (generated files)

If you want, add these to `.gitignore` (a sample `.gitignore` is included in this repo).

## Notes & troubleshooting
- If `passive_sonar_real.py` complains about missing cleaned audio, run `python prepare_audio.py` or provide your own cleaned files.
- If you get audio library errors, verify the virtual environment and that `librosa` and `soundfile` are installed.

## License & attribution
This project is a research/prototype implementation. Remove large audio files before publishing unless you have rights to distribute them.

---
Updated README with step-by-step instructions.
