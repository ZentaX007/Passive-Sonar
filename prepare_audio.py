"""
Preprocessing script to clean submarine audio using noise filter.
This prepares audio files for use with the passive sonar simulation.
"""
import os
import sys
import librosa
import numpy as np
import soundfile as sf
from noise_filter import spectral_subtraction

def clean_submarine_audio(target_file, noise_files, output_file, alpha=2.0):
    """
    Clean submarine audio by removing water and whale noise.
    
    Args:
        target_file: Path to submarine audio (e.g., 'input.wav')
        noise_files: List of noise reference files
        output_file: Where to save cleaned audio
        alpha: Noise removal strength
    """
    print(f"\n=== Cleaning {target_file} ===")
    
    # Load target audio
    y_target, sr_target = librosa.load(target_file, sr=None)
    print(f"Loaded target: SR={sr_target}Hz, Duration={len(y_target)/sr_target:.2f}s")
    
    # Build noise profile at target's sample rate
    noise_profiles = []
    for nf in noise_files:
        if not os.path.exists(nf):
            print(f"Warning: {nf} not found, skipping")
            continue
        
        print(f"Learning noise from: {nf}")
        y_noise, _ = librosa.load(nf, sr=sr_target)
        S_noise = librosa.stft(y_noise, n_fft=2048, hop_length=512)
        noise_profiles.append(np.mean(np.abs(S_noise), axis=1))
    
    if not noise_profiles:
        print("ERROR: No valid noise files!")
        return False
    
    # Combine noise profiles
    combined_profile = np.max(noise_profiles, axis=0)
    
    # Apply spectral subtraction
    print(f"Applying spectral subtraction (alpha={alpha})...")
    y_clean = spectral_subtraction(y_target, sr_target, combined_profile, alpha=alpha)
    
    # Save
    sf.write(output_file, y_clean, sr_target)
    print(f"[OK] Saved cleaned audio to: {output_file}")
    return True

if __name__ == "__main__":
    # Define noise sources
    noise_files = [
        "water_sound.mp3",
        "Free Whale Sound Effects Download.mp3"
    ]
    
    # Clean input.wav (submarine propeller sound)
    clean_submarine_audio(
        target_file="data2.wav",
        noise_files=noise_files,
        output_file="data2_clean.wav",
        alpha=2.0
    )
    
    # Clean data1.wav if it contains submarine sounds
    if os.path.exists("data1.wav"):
        clean_submarine_audio(
            target_file="data1.wav",
            noise_files=noise_files,
            output_file="data1_clean.wav",
            alpha=1.5
        )
    
    print("\n[OK] Audio preprocessing complete!")
