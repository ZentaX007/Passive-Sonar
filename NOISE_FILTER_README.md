# Noise Filter - Audio Cleaning Tool

## Overview

`noise_filter.py` is a Python-based audio processing tool that removes unwanted background noise (such as water and whale sounds) from audio files using spectral subtraction techniques. The tool is designed to preserve target signals (e.g., submarine propeller sounds) while effectively filtering out environmental noise.

## Features

- **Adaptive Noise Profile Generation**: Automatically learns noise characteristics from reference files
- **Sample Rate Handling**: Intelligently resamples noise profiles to match target audio files
- **Spectral Subtraction**: Uses frequency-domain filtering to remove noise while preserving signal quality
- **Batch Processing**: Process multiple target files in a single run
- **Configurable Parameters**: Adjustable subtraction strength for fine-tuning results
- **Artifact Prevention**: Implements spectral flooring to minimize musical noise artifacts

## Dependencies

```bash
pip install librosa numpy soundfile
```

Required libraries:
- `librosa` - Audio analysis and processing
- `numpy` - Numerical computations
- `soundfile` - Audio file I/O
- `argparse` - Command-line argument parsing

## Usage

### Basic Command

```bash
python noise_filter.py --targets <target_files> --noise <noise_reference_files> [--alpha <strength>]
```

### Arguments

| Argument | Required | Description | Default |
|----------|----------|-------------|---------|
| `--targets` | Yes | List of audio files to clean (WAV/MP3) | - |
| `--noise` | Yes | List of noise reference files | - |
| `--alpha` | No | Subtraction strength (higher = more aggressive) | 2.0 |

### Examples

#### Single Target with Multiple Noise Sources

```bash
python noise_filter.py --targets submarine_audio.wav --noise water_noise.wav whale_sounds.wav
```

#### Multiple Targets

```bash
python noise_filter.py --targets data1.wav data2.wav --noise water.wav whale.wav --alpha 1.5
```

#### Aggressive Noise Removal

```bash
python noise_filter.py --targets recording.wav --noise background.wav --alpha 3.0
```

## How It Works

### 1. Noise Profile Computation

The tool analyzes noise reference files to create a spectral profile:

- Loads each noise file at the target's sample rate (automatic resampling)
- Computes Short-Time Fourier Transform (STFT) with:
  - FFT size: 2048 samples
  - Hop length: 512 samples
- Averages magnitude spectrum over time
- Combines multiple noise profiles using maximum values (captures all noise features)

### 2. Spectral Subtraction

For each target file:

```
D(k,t) = |Y(k,t)| - α × |N(k)|
```

Where:
- `D(k,t)` = Cleaned magnitude spectrum
- `Y(k,t)` = Original signal magnitude
- `N(k)` = Noise profile magnitude
- `α` = Subtraction strength (alpha parameter)

### 3. Spectral Flooring

To prevent over-subtraction and musical noise artifacts:

```
D(k,t) = max(D(k,t), β × |Y(k,t)|)
```

Where `β = 0.001` (maintains 0.1% of original signal as minimum)

### 4. Signal Reconstruction

- Preserves original phase information
- Applies inverse STFT to return to time domain
- Saves cleaned audio with `_clean.wav` suffix

## Output

Cleaned files are saved in the same directory as the input files with the suffix `_clean.wav`:

```
Input:  submarine_recording.wav
Output: submarine_recording_clean.wav
```

## Technical Details

### Sample Rate Handling

The tool automatically handles sample rate mismatches between noise references and target files:

- Noise files are resampled to match each target's native sample rate
- Ensures STFT frequency bins align correctly
- Prevents frequency-domain artifacts from SR mismatches

### Parameters

#### Alpha (Subtraction Strength)

- **Low (0.5-1.0)**: Conservative removal, preserves more original signal
- **Medium (1.5-2.5)**: Balanced noise reduction (recommended)
- **High (3.0+)**: Aggressive removal, may introduce artifacts

#### FFT Configuration

- **n_fft = 2048**: Frequency resolution (46.9 Hz bins at 48kHz SR)
- **hop_length = 512**: Time resolution (10.7 ms frames at 48kHz SR)

### Noise Profile Strategy

Uses **maximum** of multiple noise profiles rather than mean:

- Captures union of noise features from all sources
- Example: Water noise at 50Hz + whale sounds at 300Hz → both removed
- More conservative but ensures comprehensive noise removal

## Limitations

- Works best with stationary noise (consistent spectral characteristics)
- May introduce artifacts with very aggressive alpha values
- Requires representative noise reference files
- Not suitable for removing transient/impulsive noise

## Tips for Best Results

1. **Collect Clean Noise Samples**: Record pure noise without target signals
2. **Match Recording Conditions**: Noise references should match target environment
3. **Start Conservative**: Begin with alpha=1.5, increase gradually if needed
4. **Multiple Noise Sources**: Provide separate files for each noise type
5. **Check Output**: Listen to cleaned files and adjust alpha accordingly

## Error Handling

The tool includes robust error handling:

- Skips missing files with warnings
- Continues processing remaining files if one fails
- Validates noise profile generation
- Reports sample rate information

## Integration with Passive Sonar System

This tool is designed to work as a preprocessing step for passive sonar applications:

1. Clean raw hydrophone recordings with `noise_filter.py`
2. Use cleaned audio (`*_clean.wav`) as input to sonar localization
3. Improves TDOA estimation accuracy by reducing noise interference

## Example Workflow

```bash
# Step 1: Prepare noise references
# Record water_ambient.wav (pure water noise)
# Record whale_calls.wav (whale vocalizations)

# Step 2: Clean target recordings
python noise_filter.py \
    --targets hydrophone_ch1.wav hydrophone_ch2.wav hydrophone_ch3.wav hydrophone_ch4.wav \
    --noise water_ambient.wav whale_calls.wav \
    --alpha 2.0

# Step 3: Use cleaned files for sonar processing
python passive_sonar_real.py --input hydrophone_ch1_clean.wav ...
```

## Performance

- Processing speed: ~1-2x real-time (depends on file length and CPU)
- Memory usage: Proportional to audio file size
- Supports files of any length (streaming STFT processing)

## License

Part of the passive sonar localization system.

## Author

Developed for underwater acoustic signal processing and submarine detection applications.
