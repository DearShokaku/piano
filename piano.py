import tkinter as tk
from tkinter import ttk
import pygame
import numpy as np
import threading

class PianoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("电子琴 - Electronic Piano")
        self.root.geometry("1000x400")
        self.root.resizable(False, False)
        
        self.initialize_audio()
        self.setup_notes()
        self.create_ui()
        self.bind_events()
        
        self.active_notes = set()
        self.note_sounds = {}
        self.playing_notes = {}
        self.pending_stops = {}
        self.DEBOUNCE_DELAY = 80
        
    def initialize_audio(self):
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(16)
        
    def setup_notes(self):
        self.notes = [
            ('C4', 261.63, 'white', 'a'),
            ('C#4', 277.18, 'black', 'w'),
            ('D4', 293.66, 'white', 's'),
            ('D#4', 311.13, 'black', 'e'),
            ('E4', 329.63, 'white', 'd'),
            ('F4', 349.23, 'white', 'f'),
            ('F#4', 369.99, 'black', 't'),
            ('G4', 392.00, 'white', 'g'),
            ('G#4', 415.30, 'black', 'y'),
            ('A4', 440.00, 'white', 'h'),
            ('A#4', 466.16, 'black', 'u'),
            ('B4', 493.88, 'white', 'j'),
            ('C5', 523.25, 'white', 'k'),
            ('C#5', 554.37, 'black', 'o'),
            ('D5', 587.33, 'white', 'l'),
            ('D#5', 622.25, 'black', 'p'),
            ('E5', 659.25, 'white', ';'),
        ]
        
        self.key_map = {note[3]: note for note in self.notes}
        
    def generate_sound(self, frequency, duration=5.0, volume=0.5):
        sample_rate = 44100
        t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        
        wave = 0.6 * np.sin(2 * np.pi * frequency * t)
        wave += 0.3 * np.sin(4 * np.pi * frequency * t)
        wave += 0.1 * np.sin(6 * np.pi * frequency * t)
        
        attack = int(0.05 * sample_rate)
        decay = int(0.1 * sample_rate)
        sustain_level = 0.8
        release = int(0.5 * sample_rate)
        
        envelope = np.ones_like(wave) * sustain_level
        envelope[:attack] = np.linspace(0, 1, attack)
        envelope[attack:attack+decay] = np.linspace(1, sustain_level, decay)
        envelope[-release:] = np.linspace(sustain_level, 0, release)
        
        wave = wave * envelope
        wave = wave * volume
        
        wave = (wave * 32767).astype(np.int16)
        wave = np.column_stack([wave, wave])
        
        return pygame.sndarray.make_sound(wave)
    
    def create_ui(self):
        self.main_frame = tk.Frame(self.root, bg='#2c3e50')
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.title_label = tk.Label(
            self.main_frame, 
            text="电子琴 - Electronic Piano",
            font=('Arial', 18, 'bold'),
            bg='#2c3e50',
            fg='white'
        )
        self.title_label.pack(pady=(0, 10))
        
        self.keyboard_frame = tk.Frame(self.main_frame, bg='#34495e')
        self.keyboard_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        self.key_buttons = {}
        self.white_keys = []
        self.black_keys = []
        
        white_key_width = 60
        white_key_height = 200
        black_key_width = 40
        black_key_height = 130
        
        white_note_index = 0
        x_offset = 50
        
        for note_name, frequency, note_type, key_char in self.notes:
            if note_type == 'white':
                btn = tk.Button(
                    self.keyboard_frame,
                    text=f"{note_name}\n{key_char}",
                    bg='white',
                    fg='black',
                    font=('Arial', 10),
                    relief=tk.RAISED,
                    borderwidth=2,
                    activebackground='#e0e0e0'
                )
                btn.place(
                    x=x_offset, 
                    y=50, 
                    width=white_key_width, 
                    height=white_key_height
                )
                self.white_keys.append(btn)
                self.key_buttons[note_name] = btn
                white_note_index += 1
                x_offset += white_key_width
            else:
                btn = tk.Button(
                    self.keyboard_frame,
                    text=f"{note_name}\n{key_char}",
                    bg='black',
                    fg='white',
                    font=('Arial', 9),
                    relief=tk.RAISED,
                    borderwidth=2,
                    activebackground='#333333'
                )
                btn.place(
                    x=x_offset - black_key_width // 2, 
                    y=50, 
                    width=black_key_width, 
                    height=black_key_height
                )
                self.black_keys.append(btn)
                self.key_buttons[note_name] = btn
        
        for btn in self.black_keys:
            btn.lift()
        
        self.info_label = tk.Label(
            self.main_frame,
            text="键盘映射: a-w-s-e-d-f-t-g-y-h-u-j-k-o-l-p-;  鼠标点击或按键弹奏",
            font=('Arial', 10),
            bg='#2c3e50',
            fg='#bdc3c7'
        )
        self.info_label.pack(pady=(10, 0))
        
    def bind_events(self):
        for note_name, button in self.key_buttons.items():
            note_info = next(n for n in self.notes if n[0] == note_name)
            button.bind('<Button-1>', lambda e, nn=note_name, ni=note_info: self.play_note(e, nn, ni))
            button.bind('<ButtonRelease-1>', lambda e, nn=note_name: self.stop_note(e, nn))
        
        self.root.bind('<KeyPress>', self.on_key_press)
        self.root.bind('<KeyRelease>', self.on_key_release)
        
    def play_note(self, event, note_name, note_info):
        if note_name in self.active_notes:
            return
        
        self.active_notes.add(note_name)
        
        button = self.key_buttons[note_name]
        if note_info[2] == 'white':
            button.config(bg='#e0e0e0', relief=tk.SUNKEN)
        else:
            button.config(bg='#444444', relief=tk.SUNKEN)
        
        if note_name not in self.note_sounds:
            self.note_sounds[note_name] = self.generate_sound(note_info[1])
        
        sound = self.note_sounds[note_name]
        channel = sound.play(loops=-1)
        if channel:
            self.playing_notes[note_name] = channel
            
    def stop_note(self, event, note_name, delayed=False):
        if note_name not in self.active_notes:
            return
        
        if delayed:
            if note_name in self.pending_stops:
                self.root.after_cancel(self.pending_stops[note_name])
            
            def do_stop():
                if note_name in self.pending_stops:
                    del self.pending_stops[note_name]
                self._do_stop_note(note_name)
            
            self.pending_stops[note_name] = self.root.after(
                self.DEBOUNCE_DELAY, do_stop
            )
        else:
            if note_name in self.pending_stops:
                self.root.after_cancel(self.pending_stops[note_name])
                del self.pending_stops[note_name]
            self._do_stop_note(note_name)
    
    def _do_stop_note(self, note_name):
        if note_name not in self.active_notes:
            return
        
        self.active_notes.discard(note_name)
        
        note_info = next(n for n in self.notes if n[0] == note_name)
        button = self.key_buttons[note_name]
        
        if note_info[2] == 'white':
            button.config(bg='white', relief=tk.RAISED)
        else:
            button.config(bg='black', relief=tk.RAISED)
        
        if note_name in self.playing_notes:
            channel = self.playing_notes[note_name]
            channel.fadeout(300)
            del self.playing_notes[note_name]
            
    def on_key_press(self, event):
        key = event.keysym.lower()
        if key == 'semicolon':
            key = ';'
        
        if key in self.key_map:
            note_info = self.key_map[key]
            note_name = note_info[0]
            
            if note_name in self.pending_stops:
                self.root.after_cancel(self.pending_stops[note_name])
                del self.pending_stops[note_name]
                return
            
            self.play_note(None, note_name, note_info)
            
    def on_key_release(self, event):
        key = event.keysym.lower()
        if key == 'semicolon':
            key = ';'
        
        if key in self.key_map:
            note_info = self.key_map[key]
            note_name = note_info[0]
            self.stop_note(None, note_name, delayed=True)

def main():
    root = tk.Tk()
    app = PianoApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
