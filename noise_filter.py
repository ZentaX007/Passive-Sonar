import librosa
import numpy as np
import soundfile as sf
import argparse
import os

def compute_noise_profile(noise_files, n_fft=2048, hop_length=512):
    """
    Computes an average magnitude spectrum from a list of noise files.
    """
    profiles = []
    
    for nf in noise_files:
        if not os.path.exists(nf):
            print(f"Warning: Noise file {nf} not found, skipping.")
            continue
            
        print(f"Learning noise profile from: {nf}")
        y, sr = librosa.load(nf, sr=None) # Load as native
        
        # Compute STFT
        S = librosa.stft(y, n_fft=n_fft, hop_length=hop_length)
        magnitude = np.abs(S)
        
        # Average magnitude over time
        avg_mag = np.mean(magnitude, axis=1)
        profiles.append(avg_mag)
        
    if not profiles:
        raise ValueError("No valid noise files provided.")
        
    # Combine profiles (taking the max to be conservative and catch peaks from all sources)
    # Alternatively taking the mean. Max is safer for removal but risks more artifacting.
    # Let's use mean of the profiles to get a general "noise floor".
    # Actually, if we have water AND whale, we want to remove BOTH.
    # So if one has energy at 50Hz and other at 300Hz, we want the profile to have BOTH.
    # So max is better to capture the union of noise features.
    combined_profile = np.max(profiles, axis=0)
    
    return combined_profile

def spectral_subtraction(y, sr, noise_profile, n_fft=2048, hop_length=512, alpha=1.0, beta=1e-3):
    """
    Performs spectral subtraction.
    alpha: Subtraction strength (higher = more removal)
    beta: Spectral floor (to prevent musical noise / zeros)
    """
    S = librosa.stft(y, n_fft=n_fft, hop_length=hop_length)
    magnitude = np.abs(S)
    phase = np.angle(S)
    
    # Expand noise profile to match time dimension of target
    # noise_profile is (freq_bins,) -> (freq_bins, 1)
    noise_profile_broad = noise_profile.reshape(-1, 1)
    
    # Subtract
    # D(k, t) = |Y(k, t)| - alpha * |N(k)|
    corrected_magnitude = magnitude - (alpha * noise_profile_broad)
    
    # Apply spectral flooring (keep small amount of original signal to avoid artifacts)
    # Lower bound is beta * original magnitude
    corrected_magnitude = np.maximum(corrected_magnitude, beta * magnitude)
    
    # Reconstruct
    S_hat = corrected_magnitude * np.exp(1j * phase)
    y_hat = librosa.istft(S_hat, hop_length=hop_length)
    
    return y_hat

def process_file(input_file, noise_profile, output_file=None, alpha=1.5):
    if not os.path.exists(input_file):
        print(f"Error: Target file {input_file} not found.")
        return

    print(f"Processing target: {input_file}")
    y, sr = librosa.load(input_file, sr=None)
    
    # Ensure profile size matches (if FFT size is constant, it matches)
    # We assume standard 2048 n_fft. If SR differs, we might have issues if STFT bins don't align in Hz.
    # Realistically, we should resample noise to match target, or vice versa.
    # For now, assuming consistent SR or close enough for this prototype.
    # Let's enforce SR=22050 or native? 
    # The noise files were 24k and 44.1k. This MISMATCH is critical.
    # I MUST handle sample rates.
    
    # To fix SR mismatch: I will derive the profile *per target*.
    # Actually, I should load noise files AT the target's SR.
    pass # Refactored logic below

def main():
    parser = argparse.ArgumentParser(description="Remove water and whale sounds from audio.")
    parser.add_argument("--targets", nargs='+', required=True, help="List of target WAV/MP3 files to clean")
    parser.add_argument("--noise", nargs='+', required=True, help="List of noise reference files")
    parser.add_argument("--alpha", type=float, default=2.0, help="Subtraction strength (default 2.0)")
    
    args = parser.parse_args()

    # We need to re-compute noise profile for EACH target because the Sample Rate (SR) might differ.
    # STFT bins depend on SR. Bin 10 at 44.1k != Bin 10 at 24k.
    
    for target_path in args.targets:
        if not os.path.exists(target_path):
            continue
            
        print(f"\nScanning target: {target_path}")
        try:
            y_target, sr_target = librosa.load(target_path, sr=None)
        except Exception as e:
            print(f"Failed to load {target_path}: {e}")
            continue
            
        # Re-load noise files at THIS target's SR
        target_noise_profiles = []
        for nf in args.noise:
            if not os.path.exists(nf): continue
            try:
                y_noise, _ = librosa.load(nf, sr=sr_target) # Resample to match target
                # Compute profile
                S_noise = librosa.stft(y_noise, n_fft=2048, hop_length=512)
                target_noise_profiles.append(np.mean(np.abs(S_noise), axis=1))
            except Exception as e:
                print(f"Warning: Could not process noise {nf} for this target: {e}")
        
        if not target_noise_profiles:
            print("No valid noise profiles generated.")
            continue
            
        combined_profile = np.max(target_noise_profiles, axis=0)
        
        # Apply filter
        y_clean = spectral_subtraction(y_target, sr_target, combined_profile, alpha=args.alpha)
        
        # Save
        base, ext = os.path.splitext(target_path)
        out_path = f"{base}_clean.wav"
        sf.write(out_path, y_clean, sr_target)
        print(f"Saved cleaned audio to: {out_path}")

if __name__ == "__main__":
    main()
