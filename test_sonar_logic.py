from passive_sonar_sim import Simulator, TDOAEstimator
import numpy as np

def debug_tdoa():
    print("\n--- Debugging TDOA ---")
    fs = 44100
    N = 4000
    t = np.arange(N) / fs
    sig = np.random.normal(0, 1, N)
    
    # Create sig2 delayed by 10 samples (positive delay)
    # sig2(t) = sig1(t - tau)
    # So sig2 should be [0,0,..0, sig1[0], sig1[1]...]
    delay_samples = 10
    sig1 = sig
    sig2 = np.pad(sig, (delay_samples, 0), mode='constant')[:N]
    
    est_delay_s = TDOAEstimator.gcc_phat(sig1, sig2, fs)
    est_samples = est_delay_s * fs
    
    print(f"True Delay: {delay_samples} samples")
    print(f"Est Delay: {est_samples:.2f} samples")
    
    if abs(est_samples - delay_samples) < 1.0:
        print("TDOA Polarity: CORRECT (sig2 delayed -> positive)")
    elif abs(est_samples + delay_samples) < 1.0:
        print("TDOA Polarity: INVERTED (sig2 delayed -> negative)")
    else:
        print("TDOA Calculation: FAILED")

def test_onestep():
    print("\n--- Simulation Step ---")
    sim = Simulator()
    true_pos, est_pos = sim.run_step()
    
    print(f"True Pos: {true_pos}")
    print(f"Est Pos : {est_pos}")
    print(f"Error   : {np.linalg.norm(true_pos - est_pos):.2f} m")
    
    if np.linalg.norm(true_pos - est_pos) < 50.0:
        print("SUCCESS: Long range localization works with larger array.")

if __name__ == "__main__":
    debug_tdoa()
    test_onestep()
