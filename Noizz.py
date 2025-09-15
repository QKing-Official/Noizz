import sys
import os
import numpy as np
import wave
import pygame
import subprocess
from scipy import signal
from scipy.fft import fft, ifft
from PyQt6.QtWidgets import (
    QApplication, QWidget, QSystemTrayIcon, QMenu,
    QSlider, QLabel, QVBoxLayout, QPushButton, QHBoxLayout
)
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QAction, QRadialGradient, QBrush, QPen
from PyQt6.QtCore import Qt

APP_NAME = "Noizz"
appdata_folder = os.path.join(os.getenv('APPDATA'), APP_NAME)
os.makedirs(appdata_folder, exist_ok=True)

def save_wav(filename, data, samplerate=44100):
    data = np.clip(data, -1, 1)
    data = (data * 32767).astype(np.int16)
    with wave.open(filename, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(samplerate)
        wf.writeframes(data.tobytes())

def pink_noise(samples):
    white = np.random.randn(samples)
    f = np.fft.rfftfreq(samples)
    f[0] = 1e-10
    spectrum = np.fft.rfft(white) / np.sqrt(f)
    return np.fft.irfft(spectrum)[:samples]

def brown_noise(samples):
    white = np.random.randn(samples)
    return np.cumsum(white) / np.sqrt(samples)

def apply_fade(data, fade_samples=2048):
    fade_in = np.linspace(0, 1, fade_samples)
    fade_out = np.linspace(1, 0, fade_samples)
    
    data[:fade_samples] *= fade_in
    data[-fade_samples:] *= fade_out
    return data

def bandpass_filter(data, low_freq, high_freq, samplerate):
    nyquist = samplerate / 2
    low = low_freq / nyquist
    high = high_freq / nyquist
    sos = signal.butter(4, [low, high], btype='band', output='sos')
    return signal.sosfilt(sos, data)

def add_reverb(data, delay=0.1, decay=0.3, samplerate=44100):
    delay_samples = int(delay * samplerate)
    reverb = np.zeros_like(data)
    
    for i in range(delay_samples, len(data)):
        reverb[i] = data[i] + decay * reverb[i - delay_samples]
    
    return reverb

def generate_white_noise(filename, duration=10, samplerate=44100):
    samples = int(duration * samplerate)
    
    noise = pink_noise(samples)
    
    noise = bandpass_filter(noise, 20, 18000, samplerate)
    
    noise = noise / np.max(np.abs(noise)) * 0.4
    
    t = np.linspace(0, duration, samples)
    modulation = 1 + 0.05 * np.sin(2 * np.pi * 0.1 * t)
    noise *= modulation
    
    noise = apply_fade(noise)
    
    save_wav(filename, noise, samplerate)

def generate_rain(filename, duration=10, samplerate=44100):
    """Ultra-realistic rain with multiple layers and spatial effects"""
    samples = int(duration * samplerate)
    t = np.linspace(0, duration, samples)
    
    base_rain = np.random.normal(0, 0.3, samples)
    base_rain = bandpass_filter(base_rain, 300, 15000, samplerate)
    
    drops = np.zeros(samples)
    drop_times = np.random.poisson(50, int(duration * 10))
    
    for i, intensity in enumerate(drop_times):
        if i * samplerate // 10 < samples:
            for _ in range(intensity):
                drop_start = np.random.randint(i * samplerate // 10, 
                                             min((i + 1) * samplerate // 10, samples - 1000))
                drop_duration = np.random.randint(50, 200)
                drop_env = np.exp(-np.linspace(0, 5, drop_duration))
                drop_sound = np.random.normal(0, 0.5, drop_duration) * drop_env
                
                end_idx = min(drop_start + drop_duration, samples)
                drops[drop_start:end_idx] += drop_sound[:end_idx - drop_start]
    
    if np.random.random() > 0.7:
        thunder_start = np.random.randint(0, samples - samplerate * 3)
        thunder_duration = samplerate * 3
        thunder_freq = np.random.uniform(20, 80)
        thunder = 0.1 * np.sin(2 * np.pi * thunder_freq * t[:thunder_duration])
        thunder *= np.exp(-np.linspace(0, 3, thunder_duration))
        drops[thunder_start:thunder_start + thunder_duration] += thunder
    
    rain = base_rain * 0.6 + drops * 0.4
    
    rain = add_reverb(rain, delay=0.05, decay=0.2, samplerate=samplerate)
    
    rain = rain / np.max(np.abs(rain)) * 0.5
    rain = apply_fade(rain)
    
    save_wav(filename, rain, samplerate)

def generate_coffee(filename, duration=10, samplerate=44100):
    """Simplified but realistic coffee shop ambience"""
    samples = int(duration * samplerate)
    t = np.linspace(0, duration, samples)
    
    hum_fund = 60
    hum = (0.15 * np.sin(2 * np.pi * hum_fund * t) +
           0.08 * np.sin(2 * np.pi * hum_fund * 2 * t) +
           0.04 * np.sin(2 * np.pi * hum_fund * 3 * t))
    
    machine_sounds = np.zeros(samples)
    
    for i in range(5):
        start_time = i * (duration / 5) + np.random.uniform(0, duration/5)
        start_idx = int(start_time * samplerate)
        
        if start_idx < samples - samplerate:
            hiss_duration = 2
            hiss_samples = int(hiss_duration * samplerate)
            
            hiss = np.random.normal(0, 0.2, hiss_samples)
            hiss = bandpass_filter(hiss, 2000, 8000, samplerate)
            hiss_env = np.exp(-np.linspace(0, 2, hiss_samples))
            hiss *= hiss_env
            
            end_idx = min(start_idx + hiss_samples, samples)
            if end_idx > start_idx:
                actual_length = end_idx - start_idx
                machine_sounds[start_idx:end_idx] += hiss[:actual_length]
    
    conversation = pink_noise(samples) * 0.05
    conversation = bandpass_filter(conversation, 200, 3000, samplerate)
    
    syllable_freq = 4
    rhythm = 0.5 + 0.5 * np.sin(2 * np.pi * syllable_freq * t)
    conversation *= rhythm
    
    ambience = np.zeros(samples)
    
    for i in range(10):
        event_time = i * (duration / 10) + np.random.uniform(0, duration/10)
        event_idx = int(event_time * samplerate)
        
        if event_idx < samples - 1000:
            click_duration = 100
            click = np.random.normal(0, 0.2, click_duration)
            click *= np.exp(-np.linspace(0, 5, click_duration))
            
            end_idx = min(event_idx + click_duration, samples)
            if end_idx > event_idx:
                actual_length = end_idx - event_idx
                ambience[event_idx:end_idx] += click[:actual_length]

    coffee_mix = (hum * 0.4 + 
                  machine_sounds * 0.3 + 
                  conversation * 0.2 + 
                  ambience * 0.1)
    

    coffee_mix = add_reverb(coffee_mix, delay=0.08, decay=0.15, samplerate=samplerate)

    air_presence = pink_noise(samples) * 0.02
    coffee_mix += air_presence
    
    coffee_mix = coffee_mix / np.max(np.abs(coffee_mix)) * 0.6
    coffee_mix = apply_fade(coffee_mix)
    
    save_wav(filename, coffee_mix, samplerate)


default_sounds = {
    "whitenoise.wav": generate_white_noise,
    "rain.wav": generate_rain,
    "coffee.wav": generate_coffee
}

if not any(os.listdir(appdata_folder)):
    for fname, gen_func in default_sounds.items():
        gen_func(os.path.join(appdata_folder, fname))

pygame.mixer.init()
channels = {}
for file in os.listdir(appdata_folder):
    if file.lower().endswith(".wav"):
        path = os.path.join(appdata_folder, file)
        sound = pygame.mixer.Sound(path)
        channels[file] = {"sound": sound, "playing": False, "volume": 0.5}


def generate_icon(color="#00aaff", size=64):

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    gradient = QRadialGradient(size / 2, size / 2, size / 2)
    gradient.setColorAt(0, QColor(color).lighter(130))
    gradient.setColorAt(1, QColor(color).darker(130))
    painter.setBrush(QBrush(gradient))
    painter.setPen(Qt.GlobalColor.transparent)
    painter.drawEllipse(0, 0, size - 1, size - 1)

    wave_pen = QPen(QColor(255, 255, 255, 180))
    wave_pen.setWidthF(size * 0.03)
    painter.setPen(wave_pen)

    num_waves = 3
    for i in range(num_waves):
        offset = i * (size * 0.08) + size * 0.15
        painter.drawArc(int(offset), int(offset), int(size - 2*offset), int(size - 2*offset), 0 * 16, 180 * 16)

    glow_pen = QPen(QColor(255, 255, 255, 60))
    glow_pen.setWidthF(2)
    painter.setPen(glow_pen)
    painter.drawEllipse(1, 1, size - 2, size - 2)

    painter.end()
    return QIcon(pixmap)

class NoizzMixer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setGeometry(300, 300, 350, 350)
        self.layout = QVBoxLayout()
        self.setLayout(self.layout)
        self.sliders = {}

        self.playing_all = False
        self.play_pause_btn = QPushButton("Play All")
        self.play_pause_btn.clicked.connect(self.toggle_all)
        self.play_pause_btn.setStyleSheet("font-size: 18px; height: 50px;")
        self.layout.addWidget(self.play_pause_btn)

        folder_btn = QPushButton("Open Sounds Folder")
        folder_btn.setStyleSheet("font-size: 14px; height: 35px;")
        folder_btn.clicked.connect(self.open_folder)
        self.layout.addWidget(folder_btn)

        for name, ch in channels.items():
            label = QLabel(name)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setMinimum(0)
            slider.setMaximum(100)
            slider.setValue(50)
            slider.valueChanged.connect(lambda value, n=name: self.set_volume(n, value))
            self.sliders[name] = slider
            self.layout.addWidget(label)
            self.layout.addWidget(slider)

        self.tray = QSystemTrayIcon(generate_icon(), self)
        
        self.tray_menu = QMenu(self)

        show_action = QAction("Show/Hide Window", self)
        show_action.triggered.connect(self.toggle_window)
        self.tray_menu.addAction(show_action)
        
        self.tray_menu.addSeparator()

        pause_action = QAction("Pause/Unpause All", self)
        pause_action.triggered.connect(self.toggle_all)
        self.tray_menu.addAction(pause_action)

        self.tray_menu.addSeparator()

        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.exit_app)
        self.tray_menu.addAction(quit_action)

        self.tray.setContextMenu(self.tray_menu)
        self.tray.show()

    def toggle_window(self):
        """Toggle main window visibility"""
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def set_volume(self, name, value):
        channels[name]["volume"] = value / 100
        channels[name]["sound"].set_volume(value / 100)

    def toggle_all(self):
        if self.playing_all:
            for ch in channels.values():
                ch["sound"].stop()
                ch["playing"] = False
            self.play_pause_btn.setText("Play All")
            self.playing_all = False
        else:
            for name, ch in channels.items():
                ch["sound"].play(loops=-1)
                ch["sound"].set_volume(ch["volume"])
                ch["playing"] = True
            self.play_pause_btn.setText("Pause All")
            self.playing_all = True

    def open_folder(self):
        if os.name == "nt": 
            subprocess.Popen(f'explorer "{appdata_folder}"')
        else:
            os.system(f'xdg-open "{appdata_folder}"')

    def exit_app(self):
        pygame.mixer.quit()
        QApplication.quit()

    def closeEvent(self, event):

        event.ignore()
        self.hide()


if __name__ == "__main__":
    import sys

    app = QApplication(sys.argv)
    icon = generate_icon("#00aaff", size=64)
    app.setWindowIcon(icon)
    dark_mode = True
    if dark_mode:
        app.setStyleSheet(
            "QWidget { background-color: #2e2e2e; color: white; }"
            "QPushButton { background-color: #555; color: white; }"
        )
    else:
        app.setStyleSheet(
            "QWidget { background-color: #f0f0f0; color: black; }"
        )

    mixer = NoizzMixer()
    mixer.setWindowIcon(icon)
    mixer.tray.setIcon(icon)
    mixer.show()
    sys.exit(app.exec())
