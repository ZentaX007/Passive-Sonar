"""
Passive Sonar Simulation using REAL AUDIO FILES
Integrates noise filtering with Chen & Ho localization algorithm.
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import librosa
import soundfile as sf
import time
import os

# --- Constants ---
SOUND_SPEED = 1500.0  # m/s underwater

class KalmanFilter3D:
    """Simple Kalman Filter for 3D position smoothing"""
    def __init__(self, process_variance=1.0, measurement_variance=100.0):
        self.state = np.zeros(3)  # [x, y, z]
        self.P = np.eye(3) * 1000  # Covariance matrix
        self.Q = np.eye(3) * process_variance  # Process noise
        self.R = np.eye(3) * measurement_variance  # Measurement noise
        self.initialized = False
        
    def update(self, measurement):
        """Update filter with new measurement"""
        if not self.initialized:
            self.state = measurement
            self.initialized = True
            return self.state
        
        # Prediction (assuming constant position model)
        # state_pred = state (no motion model)
        P_pred = self.P + self.Q
        
        # Update
        K = P_pred @ np.linalg.inv(P_pred + self.R)  # Kalman gain
        self.state = self.state + K @ (measurement - self.state)
        self.P = (np.eye(3) - K) @ P_pred
        
        return self.state

class HydrophoneArray:
    def __init__(self, spacing=10.0):
        """Tetrahedral array configuration"""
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
    def gcc_phat(sig1, sig2, fs, upsample=20):
        """GCC-PHAT with upsampling for sub-sample accuracy"""
        n = len(sig1)
        SIG1 = np.fft.rfft(sig1)
        SIG2 = np.fft.rfft(sig2)
        R = SIG1 * np.conj(SIG2)
        
        # PHAT weighting
        R = R / (np.abs(R) + 1e-10)
        
        # Upsample
        n_up = n * upsample
        cc = np.fft.irfft(R, n=n_up)
        cc = np.fft.fftshift(cc)
        
        # Find peak
        max_idx = np.argmax(np.abs(cc))
        delay_samples_up = max_idx - (n_up // 2)
        
        return delay_samples_up / (fs * upsample)

class ChenHoEstimator:
    """Chen & Ho algorithm for 3D source localization"""
    def __init__(self, sensors):
        self.sensors = sensors
        self.M = sensors.shape[0]
        
    def estimate(self, tdoas):
        """Estimate position from TDOAs"""
        r_i0 = np.array(tdoas) * SOUND_SPEED 
        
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
            
        # M=4 exact solution
        if self.M == 4:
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
                    
                    candidates = [R for R in [R1, R2] if R > 0]
                    
                    if candidates:
                        R_sol = candidates[0]
                        u_sol = u0 - R_sol * u1
                        return u_sol.flatten()
            except:
                pass
        
        # Fallback
        try:
            theta = np.linalg.lstsq(A_new, p_new, rcond=None)[0]
            return theta[:3].flatten()
        except:
            return np.array([0., 0., 0.])

class RealAudioSimulator:
    def __init__(self, audio_file, array_spacing=10.0):
        """
        Initialize simulator with real audio file.
        
        Args:
            audio_file: Path to cleaned submarine audio (e.g., 'submarine_clean.wav')
            array_spacing: Hydrophone array spacing in meters
        """
        self.array = HydrophoneArray(spacing=array_spacing)
        self.chen_ho = ChenHoEstimator(self.array.positions)
        self.kalman = KalmanFilter3D(process_variance=1.0, measurement_variance=50.0)
        
        # Load real audio
        print(f"Loading audio: {audio_file}")
        self.source_audio, self.fs = librosa.load(audio_file, sr=None)
        self.audio_duration = len(self.source_audio) / self.fs
        print(f"Audio loaded: {self.audio_duration:.2f}s @ {self.fs}Hz")
        
        # Simulation state
        self.target_pos = np.array([500.0, 500.0, -100.0])  # Initial position
        self.velocity = np.array([-5.0, -5.0, 0.0])  # Moving towards origin
        self.time_idx = 0
        self.chunk_size = int(0.1 * self.fs)  # 100ms chunks
        
    def generate_signals(self):
        """
        Generate 4-channel hydrophone signals from real audio.
        Simulates propagation delays based on target position.
        """
        # Get next chunk of source audio
        start_idx = self.time_idx
        end_idx = min(start_idx + self.chunk_size, len(self.source_audio))
        
        if start_idx >= len(self.source_audio):
            # Loop audio
            self.time_idx = 0
            start_idx = 0
            end_idx = self.chunk_size
        
        src_chunk = self.source_audio[start_idx:end_idx]
        self.time_idx = end_idx
        
        # Calculate distances and delays
        dists = np.linalg.norm(self.array.positions - self.target_pos, axis=1)
        delays = dists / SOUND_SPEED
        
        # Apply delays using frequency domain
        SRC = np.fft.rfft(src_chunk)
        freqs = np.fft.rfftfreq(len(src_chunk), d=1/self.fs)
        min_delay = np.min(delays)
        
        received_signals = []
        for d in delays:
            shift = np.exp(-1j * 2 * np.pi * freqs * (d - min_delay))
            SIG_shifted = SRC * shift
            sig_time = np.fft.irfft(SIG_shifted, n=len(src_chunk))
            received_signals.append(sig_time)
        
        return np.array(received_signals), dists
    
    def update(self, dt):
        """Update target position"""
        self.target_pos += self.velocity * dt
    
    def run_step(self):
        """Run one simulation step"""
        dt = 0.1
        self.update(dt)
        
        # Generate signals
        signals, true_dists = self.generate_signals()
        
        # Estimate TDOAs
        tdoas = []
        for i in range(1, 4):
            tau = -TDOAEstimator.gcc_phat(signals[0], signals[i], self.fs)
            tdoas.append(tau)
        
        # Localize
        est_pos_raw = self.chen_ho.estimate(tdoas)
        
        # Apply Kalman filter for smoothing
        est_pos = self.kalman.update(est_pos_raw)
        
        return self.target_pos, est_pos

def main():
    # Check if cleaned audio files exist
    audio_file1 = "data1_clean.wav"
    audio_file2 = "data2_clean.wav"
    
    if not os.path.exists(audio_file1):
        print(f"ERROR: {audio_file1} not found!")
        print("Please run: python prepare_audio.py")
        return
    
    if not os.path.exists(audio_file2):
        print(f"ERROR: {audio_file2} not found!")
        print("Please run: python prepare_audio.py")
        return
    
    # Create two simulators for both datasets
    sim1 = RealAudioSimulator(audio_file1, array_spacing=10.0)
    sim2 = RealAudioSimulator(audio_file2, array_spacing=10.0)
    
    # Set different initial positions for the two targets
    # Target 1: Coming from NORTHEAST (right-forward) at shallow depth - FAST
    sim1.target_pos = np.array([700.0, 500.0, -80.0])
    sim1.velocity = np.array([-21.0, -15.0, -3.0])  # 3x faster: Moving left, back, and down
    
    # Target 2: Coming from SOUTHWEST (left-back) at deeper depth - FAST
    sim2.target_pos = np.array([-400.0, -600.0, -200.0])
    sim2.velocity = np.array([12.0, 18.0, 6.0])  # 3x faster: Moving right, forward, and up
    
    # Setup visualization
    fig = plt.figure(figsize=(14, 8), facecolor='black')
    
    # Radar plot
    ax_radar = fig.add_subplot(121, facecolor='black')
    ax_radar.set_title("Passive Sonar - Dual Target Detection", color='lime', fontsize=14)
    ax_radar.grid(color='green', linestyle='--', linewidth=0.5, alpha=0.3)
    ax_radar.set_xlim(-1000, 1000)
    ax_radar.set_ylim(-1000, 1000)
    ax_radar.set_xlabel("X (m)", color='lime')
    ax_radar.set_ylabel("Y (m)", color='lime')
    for spine in ax_radar.spines.values():
        spine.set_color('lime')
    ax_radar.tick_params(colors='lime')
    
    ax_radar.plot(0, 0, 'b^', markersize=12, label='Own Ship', markeredgecolor='white')
    
    # Target 1 (data1_clean)
    true_dot1, = ax_radar.plot([], [], 'ro', markersize=8, label='Target 1 (True)')
    est_dot1, = ax_radar.plot([], [], 'o', color='orange', markersize=10, markeredgewidth=2, label='Target 1 (Est)')
    
    # Target 2 (data2_clean)
    true_dot2, = ax_radar.plot([], [], 'co', markersize=8, label='Target 2 (True)')
    est_dot2, = ax_radar.plot([], [], 'o', color='yellow', markersize=10, markeredgewidth=2, label='Target 2 (Est)')
    
    ax_radar.legend(loc='upper right', facecolor='black', edgecolor='lime', labelcolor='lime', fontsize=8)
    
    # Depth profile
    ax_depth = fig.add_subplot(122, facecolor='black')
    ax_depth.set_title("Depth Profile", color='lime', fontsize=14)
    ax_depth.grid(color='green', linestyle='--', linewidth=0.5, alpha=0.3)
    ax_depth.set_xlim(0, 1500)
    ax_depth.set_ylim(-500, 0)
    ax_depth.set_xlabel("Range (m)", color='lime')
    ax_depth.set_ylabel("Depth (m)", color='lime')
    for spine in ax_depth.spines.values():
        spine.set_color('lime')
    ax_depth.tick_params(colors='lime')
    
    depth_dot1, = ax_depth.plot([], [], 'ro', markersize=8, label='Target 1')
    depth_dot2, = ax_depth.plot([], [], 'co', markersize=8, label='Target 2')
    ax_depth.legend(loc='upper right', facecolor='black', edgecolor='lime', labelcolor='lime', fontsize=8)
    
    # Info text
    text_info = fig.text(0.05, 0.95, "", color='lime', fontfamily='monospace', 
                         fontsize=10, verticalalignment='top')
    
    def update(frame):
        # Process both targets
        true_pos1, est_pos1 = sim1.run_step()
        true_pos2, est_pos2 = sim2.run_step()
        
        # Update plots for Target 1
        true_dot1.set_data([true_pos1[0]], [true_pos1[1]])
        est_dot1.set_data([est_pos1[0]], [est_pos1[1]])
        
        r_est1 = np.linalg.norm(est_pos1[:2])
        d_est1 = est_pos1[2]
        dist_3d1 = np.linalg.norm(est_pos1)
        
        depth_dot1.set_data([r_est1], [d_est1])
        
        # Update plots for Target 2
        true_dot2.set_data([true_pos2[0]], [true_pos2[1]])
        est_dot2.set_data([est_pos2[0]], [est_pos2[1]])
        
        r_est2 = np.linalg.norm(est_pos2[:2])
        d_est2 = est_pos2[2]
        dist_3d2 = np.linalg.norm(est_pos2)
        
        depth_dot2.set_data([r_est2], [d_est2])
        
        # Terminal output
        print(f"\r[T1] R:{r_est1:.1f}m D:{d_est1:.1f}m | [T2] R:{r_est2:.1f}m D:{d_est2:.1f}m", end="")
        
        # UI text
        info = (f"🎯 DUAL TARGET TRACKING\n"
                f"{'─'*25}\n"
                f"TARGET 1 (data1_clean)\n"
                f"  RANGE : {r_est1:7.1f} m\n"
                f"  DEPTH : {d_est1:7.1f} m\n"
                f"  DIST  : {dist_3d1:7.1f} m\n"
                f"{'─'*25}\n"
                f"TARGET 2 (data2_clean)\n"
                f"  RANGE : {r_est2:7.1f} m\n"
                f"  DEPTH : {d_est2:7.1f} m\n"
                f"  DIST  : {dist_3d2:7.1f} m\n"
                f"{'─'*25}")
        text_info.set_text(info)
        
        return true_dot1, est_dot1, true_dot2, est_dot2, depth_dot1, depth_dot2, text_info
    
    ani = FuncAnimation(fig, update, frames=200, interval=100, blit=False)
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    main()
