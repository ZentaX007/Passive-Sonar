import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import scipy.signal
import time

# --- Constants ---
SOUND_SPEED = 1500.0  # m/s
FS = 44100  # Sampling rate

class HydrophoneArray:
    def __init__(self, spacing=1.0):
        # Tetrahedral Array Configuration
        # 4 Sensors: One at origin, three on axes or spread out
        # Let's use a standard regular tetrahedron or a simple orthogonal configuration for easier math visualization
        # Orthogonal: (0,0,0), (d,0,0), (0,d,0), (0,0,d)
        d = spacing
        self.positions = np.array([
            [0.0, 0.0, 0.0],
            [d,   0.0, 0.0],
            [0.0, d,   0.0],
            [0.0, 0.0, d]
        ])
        
    def get_num_sensors(self):
        return self.positions.shape[0]

class TDOAEstimator:
    @staticmethod
    def gcc_phat(sig1, sig2, fs=FS, upsample=20):
        """
        Compute TDOA using GCC-PHAT with upsampling for sub-sample accuracy.
        """
        n = len(sig1)
        SIG1 = np.fft.rfft(sig1)
        SIG2 = np.fft.rfft(sig2)
        R = SIG1 * np.conj(SIG2)
        
        # PHAT weighting
        R = R / (np.abs(R) + 1e-10)
        
        # Zero padding for upsampling
        # R is size (n//2 + 1)
        # We want IFFT size to be n * upsample
        n_up = n * upsample
        
        cc = np.fft.irfft(R, n=n_up)
        
        # Shift to center
        cc = np.fft.fftshift(cc)
        
        # Find peak
        max_idx = np.argmax(np.abs(cc))
        delay_samples_up = max_idx - (n_up // 2)
        
        return delay_samples_up / (fs * upsample)

class ChenHoEstimator:
    """
    Implementation of the Chen & Ho algorithm for Source Localization.
    Reference: 'A New Method for Source Localization Using TDOA Measurements'
    """
    def __init__(self, sensors):
        self.sensors = sensors # Shape (M, 3)
        self.M = sensors.shape[0]
        
    def estimate(self, tdoas):
        """
        Estimate position using TDOAs relative to the first sensor (Reference Sensor 0).
        """
        # Convert TDOA to Range Differences (r_i,1 in standard paper notation, here r_i0)
        r_i0 = np.array(tdoas) * SOUND_SPEED 
        
        # Matrix A (M-1 x 4)
        A_new = np.zeros((self.M - 1, 4))
        p_new = np.zeros((self.M - 1, 1))
        
        K = np.sum(self.sensors**2, axis=1)
        
        for i in range(1, self.M):
            idx = i - 1
            A_new[idx, 0] = self.sensors[i, 0] - self.sensors[0, 0]
            A_new[idx, 1] = self.sensors[i, 1] - self.sensors[0, 1]
            A_new[idx, 2] = self.sensors[i, 2] - self.sensors[0, 2]
            A_new[idx, 3] = r_i0[idx]
            p_new[idx] = 0.5 * (K[i] - K[0] - r_i0[idx]**2)
            
        # Check for M=4 case (Exact Determinate Solution)
        if self.sensors.shape[0] == 4:
            S = A_new[:, :3]
            r = A_new[:, 3].reshape(-1, 1)
            p = p_new
            
            try:
                S_inv = np.linalg.inv(S)
                u0 = S_inv @ p
                u1 = S_inv @ r
                
                u0_sq = np.sum(u0**2)
                u1_sq = np.sum(u1**2)
                dot = np.sum(u0 * u1)
                
                A_quad = u1_sq - 1
                B_quad = -2 * dot
                C_quad = u0_sq
                
                delta = B_quad**2 - 4 * A_quad * C_quad
                
                if delta >= 0:
                    R1 = (-B_quad + np.sqrt(delta)) / (2 * A_quad)
                    R2 = (-B_quad - np.sqrt(delta)) / (2 * A_quad)
                    
                    candidates = []
                    if R1 > 0: candidates.append(R1)
                    if R2 > 0: candidates.append(R2)
                    
                    if candidates:
                        R_sol = candidates[0]
                        u_sol = u0 - R_sol * u1
                        return u_sol.flatten()
            except np.linalg.LinAlgError:
                pass

        # Fallback
        try:
            theta = np.linalg.lstsq(A_new, p_new, rcond=None)[0]
            pos = theta[:3].flatten()
            return pos
        except:
            return np.array([0.,0.,0.])

class Simulator:
    def __init__(self):
        self.array = HydrophoneArray(spacing=10.0)
        self.chen_ho = ChenHoEstimator(self.array.positions)
        
        # Simulation State
        self.target_pos = np.array([500.0, 500.0, -100.0]) # Initial pos (x,y,depth)
        self.velocity = np.array([-5.0, -5.0, 0.0]) # Moving towards origin
        self.last_update = time.time()
        
    def generate_signals(self, duration=0.1):
        """
        Generate synthetic signals using Frequency Domain fractional delay.
        """
        # Distances to each sensor
        dists = np.linalg.norm(self.array.positions - self.target_pos, axis=1)
        delays = dists / SOUND_SPEED # Propagation delay in seconds
        
        n_samples = int(duration * FS)
        t = np.arange(n_samples) / FS
        
        # Base signal: White noise
        src_sig = np.random.normal(0, 1, n_samples)
        SRC = np.fft.rfft(src_sig)
        freqs = np.fft.rfftfreq(n_samples, d=1/FS)
        
        received_signals = []
        min_delay = np.min(delays)
        
        for d in delays:
            # Shift relative to 0 (or min_delay to keep causality?)
            # Let's shift by actual delay.
            # phase shift = -2 * pi * f * delay
            shift = np.exp(-1j * 2 * np.pi * freqs * (d - min_delay))
            
            SIG_shifted = SRC * shift
            sig_time = np.fft.irfft(SIG_shifted, n=n_samples)
            received_signals.append(sig_time)
            
        return np.array(received_signals), dists

    def update(self, dt):
        self.target_pos += self.velocity * dt

    def run_step(self):
        # 1. Update Physics
        dt = 0.1 # Simulation step
        self.update(dt)
        
        # 2. Generate Audio
        signals, true_dists = self.generate_signals(duration=0.1)
        
        # 3. Estimate TDOAs
        # Calculate delays relative to Sensor 0
        tdoas = []
        for i in range(1, 4):
            # We want delay of i relative to 0
            # If d_i > d_0, delay is positive (signal arrives later at i)
            # gcc_phat(ref, other) returns negative if other is delayed (based on my debug).
            # So delay = -gcc_phat(ref, other)
            tau = -TDOAEstimator.gcc_phat(signals[0], signals[i])
            tdoas.append(tau)
            
        # 4. Localize
        est_pos = self.chen_ho.estimate(tdoas)
        
        return self.target_pos, est_pos

def main():
    sim = Simulator()
    
    # Setup Visualization
    fig = plt.figure(figsize=(10, 8), facecolor='black')
    
    # 1. Main Radar Plot (Top Down)
    ax_radar = fig.add_subplot(121, facecolor='black')
    ax_radar.set_title("Passive Sonar Radar (Top-Down)", color='lime')
    ax_radar.grid(color='green', linestyle='--', linewidth=0.5)
    ax_radar.set_xlim(-1000, 1000)
    ax_radar.set_ylim(-1000, 1000)
    ax_radar.spines['bottom'].set_color('lime')
    ax_radar.spines['top'].set_color('lime')
    ax_radar.spines['left'].set_color('lime')
    ax_radar.spines['right'].set_color('lime')
    ax_radar.tick_params(axis='x', colors='lime')
    ax_radar.tick_params(axis='y', colors='lime')
    
    # Own Ship
    ax_radar.plot(0, 0, 'b^', markersize=10, label='Own Ship')
    
    # Target Markers
    true_dot, = ax_radar.plot([], [], 'ro', label='True Target')
    est_dot, = ax_radar.plot([], [], 'gx', label='Est. Target')
    ax_radar.legend(loc='upper right')
    
    # 2. Depth View (Side view)
    ax_depth = fig.add_subplot(122, facecolor='black')
    ax_depth.set_title("Depth Profile", color='lime')
    ax_depth.grid(color='green', linestyle='--', linewidth=0.5)
    ax_depth.set_xlim(0, 1500) # Range
    ax_depth.set_ylim(-500, 0) # Depth
    ax_depth.set_xlabel("Range (m)", color='lime')
    ax_depth.set_ylabel("Depth (m)", color='lime')
    ax_depth.spines['bottom'].set_color('lime')
    ax_depth.spines['top'].set_color('lime')
    ax_depth.spines['left'].set_color('lime')
    ax_depth.spines['right'].set_color('lime')
    ax_depth.tick_params(colors='lime')
    
    depth_dot, = ax_depth.plot([], [], 'ro', markersize=8)
    
    # Text Annotation
    text_info = fig.text(0.05, 0.95, "", color='lime', fontfamily='monospace', fontsize=12)
    
    def update(frame):
        true_pos, est_pos = sim.run_step()
        
        # Update Radar
        true_dot.set_data([true_pos[0]], [true_pos[1]])
        est_dot.set_data([est_pos[0]], [est_pos[1]])
        
        # Calc Range and Depth
        r_true = np.linalg.norm(true_pos[:2])
        r_est = np.linalg.norm(est_pos[:2])
        d_true = true_pos[2]
        d_est = est_pos[2]
        
        dist_3d = np.linalg.norm(est_pos)
        
        # Update Depth Plot (X=Range, Y=Depth)
        depth_dot.set_data([r_est], [d_est])
        
        # Terminal Output
        print(f"\r[SONAR DETECT] Range: {r_est:.1f}m | Depth: {d_est:.1f}m | Dist: {dist_3d:.1f}m | Loc: {est_pos}", end="")
        
        # UI Text
        info = (f"TARGET DETECTED\n"
                f"----------------\n"
                f"RANGE : {r_est:.1f} m\n"
                f"DEPTH : {d_est:.1f} m\n"
                f"DIST  : {dist_3d:.1f} m")
        text_info.set_text(info)
        
        return true_dot, est_dot, depth_dot, text_info

    ani = FuncAnimation(fig, update, frames=200, interval=100, blit=False)
    plt.show()

if __name__ == "__main__":
    main()
