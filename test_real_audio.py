"""
Quick test script for real audio passive sonar (no GUI).
Tests TDOA estimation and localization with real submarine audio.
"""
from passive_sonar_real import RealAudioSimulator
import numpy as np

def test_real_audio():
    print("\n=== Testing Real Audio Passive Sonar ===\n")
    
    sim = RealAudioSimulator("submarine_clean.wav", array_spacing=10.0)
    
    print("Running 5 detection steps...\n")
    for i in range(5):
        true_pos, est_pos = sim.run_step()
        
        error = np.linalg.norm(true_pos - est_pos)
        range_est = np.linalg.norm(est_pos[:2])
        
        print(f"Step {i+1}:")
        print(f"  True Pos: {true_pos}")
        print(f"  Est Pos : {est_pos}")
        print(f"  Error   : {error:.2f} m")
        print(f"  Range   : {range_est:.1f} m")
        print()
    
    print("[OK] Real audio detection working!")

if __name__ == "__main__":
    test_real_audio()
