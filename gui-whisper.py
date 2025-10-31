import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import whisper
import pyaudio
import numpy as np
import threading
import time
import queue
from collections import deque

class LiveMicTranscriber:
    def __init__(self, root):
        self.root = root
        self.root.title("🎤 Live Mic Transcriber - CPU Only")
        self.root.geometry("800x600")
        
        # Audio variables
        self.is_recording = False
        self.audio = pyaudio.PyAudio()
        self.stream = None
        self.model = None
        self.model_loaded = False
        
        # Live transcription settings
        self.audio_queue = queue.Queue()
        self.CHUNK = 1024
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 1
        self.RATE = 16000
        self.SEGMENT_DURATION = 5  # Process every 5 seconds
        
        # Track all audio for complete transcription
        self.all_audio_frames = []
        self.processing_lock = threading.Lock()
        
        # Mode
        self.mode = "live"  # Default
        
        # Create GUI
        self.create_widgets()
        
        # Load model in background
        self.load_model()
    
    def create_widgets(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="15")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Title
        title_label = ttk.Label(main_frame, text="🎤 Live Microphone Transcriber (CPU Only)", 
                               font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 15))
        
        # Model status
        self.status_label = ttk.Label(main_frame, text="⏳ Loading Whisper model...", 
                                     foreground="orange", font=("Arial", 10))
        self.status_label.grid(row=1, column=0, columnspan=3, pady=(0, 10))
        
        # Settings frame
        settings_frame = ttk.LabelFrame(main_frame, text="⚙️ Settings", padding="10")
        settings_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 15))
        
        # Model selection
        ttk.Label(settings_frame, text="Model:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.model_var = tk.StringVar(value="tiny")
        model_combo = ttk.Combobox(settings_frame, textvariable=self.model_var, 
                                  values=["tiny", "base", "small"], 
                                  state="readonly", width=12)
        model_combo.grid(row=0, column=1, sticky=tk.W)
        model_combo.bind('<<ComboboxSelected>>', self.on_model_change)
        
        ttk.Label(settings_frame, text="(tiny = fastest)", 
                 foreground="gray", font=("Arial", 8)).grid(row=0, column=2, sticky=tk.W, padx=(5, 20))
        
        # Processing mode
        ttk.Label(settings_frame, text="Mode:").grid(row=0, column=3, sticky=tk.W, padx=(20, 10))
        self.mode_var = tk.StringVar(value="live")
        mode_combo = ttk.Combobox(settings_frame, textvariable=self.mode_var,
                                 values=["live", "batch"], state="readonly", width=10)
        mode_combo.grid(row=0, column=4, sticky=tk.W)
        mode_combo.bind('<<ComboboxSelected>>', self.on_mode_change)
        
        ttk.Label(settings_frame, text="(live=during, batch=after)", 
                 foreground="gray", font=("Arial", 8)).grid(row=0, column=5, sticky=tk.W, padx=(5, 0))
        
        # Segment duration (for live mode)
        self.settings_frame2 = ttk.Frame(settings_frame)
        self.settings_frame2.grid(row=1, column=0, columnspan=6, sticky=tk.W, pady=(10, 0))
        
        self.segment_label_txt = ttk.Label(self.settings_frame2, text="Live Update Every:")
        self.segment_label_txt.grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.segment_var = tk.StringVar(value="5")
        self.segment_combo = ttk.Combobox(self.settings_frame2, textvariable=self.segment_var,
                                   values=["3", "5", "7", "10"], state="readonly", width=8)
        self.segment_combo.grid(row=0, column=1, sticky=tk.W)
        self.segment_combo.bind('<<ComboboxSelected>>', lambda e: self.update_segment_duration())
        
        self.segment_unit_label = ttk.Label(self.settings_frame2, text="seconds", 
                 foreground="gray", font=("Arial", 8))
        self.segment_unit_label.grid(row=0, column=2, sticky=tk.W, padx=(5, 0))
        
        # Control buttons frame
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, columnspan=3, pady=(0, 15))
        
        # Record button
        self.record_btn = ttk.Button(button_frame, text="🎤 Start Live Transcription", 
                                    command=self.toggle_recording,
                                    state="disabled",
                                    width=25)
        self.record_btn.grid(row=0, column=0, padx=(0, 10))
        
        # Clear button
        self.clear_btn = ttk.Button(button_frame, text="🗑️ Clear", 
                                   command=self.clear_text,
                                   width=10)
        self.clear_btn.grid(row=0, column=1, padx=(0, 10))
        
        # Recording indicator
        self.record_indicator = tk.Canvas(button_frame, width=20, height=20, highlightthickness=0)
        self.record_indicator.grid(row=0, column=2, padx=(10, 5))
        self.indicator_circle = self.record_indicator.create_oval(2, 2, 18, 18, fill="gray", outline="")
        
        # Recording timer
        self.timer_label = ttk.Label(button_frame, text="00:00", font=("Arial", 12, "bold"))
        self.timer_label.grid(row=0, column=3, padx=(5, 0))
        
        # Segments processed counter
        self.segment_label = ttk.Label(button_frame, text="Segments: 0", font=("Arial", 9))
        self.segment_label.grid(row=0, column=4, padx=(15, 0))
        
        # Audio level indicator
        level_frame = ttk.Frame(main_frame)
        level_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(level_frame, text="Audio Level:", font=("Arial", 9)).grid(row=0, column=0, padx=(0, 10))
        self.level_bar = ttk.Progressbar(level_frame, mode='determinate', length=300)
        self.level_bar.grid(row=0, column=1, sticky=(tk.W, tk.E))
        self.level_label = ttk.Label(level_frame, text="0%", font=("Arial", 9), width=5)
        self.level_label.grid(row=0, column=2, padx=(10, 0))
        
        # Processing indicator
        self.processing_label = ttk.Label(level_frame, text="", font=("Arial", 9), foreground="blue")
        self.processing_label.grid(row=0, column=3, padx=(20, 0))
        
        level_frame.columnconfigure(1, weight=1)
        
        # Results area
        results_frame = ttk.LabelFrame(main_frame, text="📝 Live Transcription", padding="10")
        results_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.results_text = scrolledtext.ScrolledText(results_frame, height=15, width=90, 
                                                     font=("Monospace", 10), wrap=tk.WORD)
        self.results_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure text tags for styling
        self.results_text.tag_config("timestamp", foreground="#666666", font=("Monospace", 8))
        self.results_text.tag_config("text", foreground="#000000", font=("Monospace", 10))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(5, weight=1)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)
        
        # Instructions
        instructions = ttk.Label(main_frame, 
                                text="💡 Click 'Start' and speak continuously. ALL audio is captured and transcribed in segments.", 
                                foreground="gray", font=("Arial", 9), wraplength=750)
        instructions.grid(row=6, column=0, columnspan=3, pady=(10, 0))
        
        # Info label
        info_label = ttk.Label(main_frame, 
                              text="ℹ️ Using CPU-only processing. Nothing is missed - all audio is saved and transcribed!", 
                              foreground="green", font=("Arial", 8), wraplength=750)
        info_label.grid(row=7, column=0, columnspan=3, pady=(5, 0))
    
    def load_model(self):
        """Load Whisper model in background thread"""
        def load_model_thread():
            try:
                model_name = self.model_var.get()
                self.update_status(f"⏳ Loading {model_name} model (CPU only)...", "orange")
                
                # Force CPU-only mode
                import torch
                torch.set_num_threads(4)  # Limit threads for better performance
                
                self.model = whisper.load_model(model_name, device="cpu")
                self.model_loaded = True
                
                self.root.after(0, self.update_status, f"✅ {model_name.upper()} model loaded! Ready to transcribe.", "green")
                self.root.after(0, lambda: self.record_btn.config(state="normal"))
            except Exception as e:
                self.root.after(0, self.update_status, f"❌ Error: {str(e)}", "red")
                self.root.after(0, lambda: messagebox.showerror("Model Error", 
                    f"Failed to load model:\n{str(e)}\n\nMake sure whisper is installed:\npip install openai-whisper"))
        
        threading.Thread(target=load_model_thread, daemon=True).start()
    
    def update_status(self, message, color="black"):
        """Update status label"""
        self.status_label.config(text=message, foreground=color)
    
    def update_segment_duration(self):
        """Update segment duration setting"""
        self.SEGMENT_DURATION = int(self.segment_var.get())
    
    def on_model_change(self, event):
        """Handle model change"""
        if self.model_loaded and not self.is_recording:
            self.update_status("🔄 Switching model...", "orange")
            self.record_btn.config(state="disabled")
            threading.Thread(target=self.switch_model, daemon=True).start()
    
    def switch_model(self):
        """Switch to different model"""
        try:
            model_name = self.model_var.get()
            import torch
            torch.set_num_threads(4)
            self.model = whisper.load_model(model_name, device="cpu")
            
            self.root.after(0, self.update_status, f"✅ Switched to {model_name.upper()} model!", "green")
            self.root.after(0, lambda: self.record_btn.config(state="normal"))
        except Exception as e:
            self.root.after(0, self.update_status, f"❌ Error switching: {str(e)}", "red")
    
    def on_mode_change(self, event):
        """Handle mode change"""
        if self.is_recording:
            return  # Don't allow changes while recording
        mode = self.mode_var.get()
        if mode == "batch":
            self.settings_frame2.grid_remove()
        else:
            self.settings_frame2.grid()
    
    def toggle_recording(self):
        """Start or stop recording"""
        if not self.is_recording:
            self.start_recording()
        else:
            self.stop_recording()
    
    def start_recording(self):
        """Start live recording and transcription"""
        try:
            # Clear previous data
            self.all_audio_frames = []
            self.segment_count = 0
            while not self.audio_queue.empty():
                self.audio_queue.get()
            
            self.mode = self.mode_var.get()  # Capture current mode
            
            # Start recording stream
            self.stream = self.audio.open(
                format=self.FORMAT,
                channels=self.CHANNELS,
                rate=self.RATE,
                input=True,
                frames_per_buffer=self.CHUNK,
                stream_callback=self.audio_callback
            )
            
            self.is_recording = True
            self.stream.start_stream()
            
            # Update UI
            self.record_btn.config(text="⏹️ Stop Transcription")
            self.record_indicator.itemconfig(self.indicator_circle, fill="red")
            self.clear_btn.config(state="disabled")
            self.segment_label.config(text="Segments: 0")
            
            # Start processing threads
            self.start_time = time.time()
            self.update_timer()
            
            # Start audio collector thread
            self.collector_thread = threading.Thread(target=self.collect_audio, daemon=True)
            self.collector_thread.start()
            
            # Start transcription processor if live mode
            if self.mode == "live":
                self.transcription_thread = threading.Thread(target=self.process_audio_segments, daemon=True)
                self.transcription_thread.start()
            
            # Start audio level monitor
            self.monitor_audio_level()
            
            self.update_status("🔴 Recording... Speak now! Everything is being captured.", "red")
            
        except Exception as e:
            messagebox.showerror("Recording Error", f"Cannot access microphone:\n{str(e)}\n\nMake sure your microphone is connected and not used by another app.")
            self.is_recording = False
    
    def audio_callback(self, in_data, frame_count, time_info, status):
        """Callback for audio stream - captures ALL audio"""
        if self.is_recording:
            self.audio_queue.put(in_data)
        return (in_data, pyaudio.paContinue)
    
    def collect_audio(self):
        """Continuously collect all audio data"""
        while self.is_recording:
            try:
                data = self.audio_queue.get(timeout=0.1)
                with self.processing_lock:
                    self.all_audio_frames.append(data)
            except queue.Empty:
                continue
            except Exception as e:
                print(f"Collection error: {e}")
    
    def process_audio_segments(self):
        """Process audio in segments while continuing to record"""
        last_processed_frame = 0
        
        while self.is_recording or last_processed_frame < len(self.all_audio_frames):
            try:
                # Calculate how many frames we need for the next segment
                frames_per_segment = int(self.RATE * self.SEGMENT_DURATION / self.CHUNK)
                
                with self.processing_lock:
                    current_frame_count = len(self.all_audio_frames)
                
                # Check if we have enough new frames to process
                if current_frame_count - last_processed_frame >= frames_per_segment:
                    self.root.after(0, lambda: self.processing_label.config(text="🔄 Processing..."))
                    
                    # Get the frames for this segment
                    with self.processing_lock:
                        segment_frames = self.all_audio_frames[last_processed_frame:last_processed_frame + frames_per_segment]
                    
                    # Convert to numpy array
                    audio_data = np.frombuffer(b''.join(segment_frames), dtype=np.int16)
                    audio_float = audio_data.astype(np.float32) / 32768.0
                    
                    # Check if there's actual audio (not silence)
                    if np.abs(audio_float).max() > 0.01:
                        # Transcribe
                        result = self.model.transcribe(
                            audio_float,
                            language=None,  # Auto-detect
                            fp16=False,  # CPU doesn't support fp16
                            verbose=False
                        )
                        
                        transcription = result["text"].strip()
                        
                        if transcription and len(transcription) > 1:
                            self.segment_count += 1
                            self.root.after(0, self.append_transcription, transcription)
                            self.root.after(0, lambda: self.segment_label.config(text=f"Segments: {self.segment_count}"))
                    
                    # Move to next segment
                    last_processed_frame += frames_per_segment
                    self.root.after(0, lambda: self.processing_label.config(text=""))
                
                else:
                    # Wait a bit before checking again
                    time.sleep(0.5)
                
            except Exception as e:
                print(f"Transcription error: {e}")
                self.root.after(0, lambda: self.processing_label.config(text=""))
                time.sleep(1)
        
        # Process any remaining audio after stopping
        if last_processed_frame < len(self.all_audio_frames):
            try:
                with self.processing_lock:
                    remaining_frames = self.all_audio_frames[last_processed_frame:]
                
                if len(remaining_frames) > 10:  # At least some audio
                    audio_data = np.frombuffer(b''.join(remaining_frames), dtype=np.int16)
                    audio_float = audio_data.astype(np.float32) / 32768.0
                    
                    if np.abs(audio_float).max() > 0.01:
                        result = self.model.transcribe(audio_float, language=None, fp16=False, verbose=False)
                        transcription = result["text"].strip()
                        
                        if transcription:
                            self.segment_count += 1
                            self.root.after(0, self.append_transcription, transcription)
                            self.root.after(0, lambda: self.segment_label.config(text=f"Segments: {self.segment_count}"))
            except Exception as e:
                print(f"Final segment error: {e}")
    
    def batch_transcribe(self):
        """Transcribe the entire audio in batch mode"""
        self.update_status("⏳ Processing entire audio...", "orange")
        self.root.after(0, lambda: self.processing_label.config(text="🔄 Processing..."))
        self.root.update()
        
        try:
            with self.processing_lock:
                if len(self.all_audio_frames) > 0:
                    audio_data = np.frombuffer(b''.join(self.all_audio_frames), dtype=np.int16)
                    audio_float = audio_data.astype(np.float32) / 32768.0
                    
                    if np.abs(audio_float).max() > 0.01:
                        result = self.model.transcribe(audio_float, language=None, fp16=False, verbose=False)
                        transcription = result["text"].strip()
                        
                        if transcription:
                            self.segment_count = 1
                            self.root.after(0, self.append_transcription, transcription)
                            self.root.after(0, lambda: self.segment_label.config(text=f"Segments: {self.segment_count}"))
        except Exception as e:
            print(f"Batch transcription error: {e}")
            self.root.after(0, self.update_status, f"❌ Error: {str(e)}", "red")
        
        self.root.after(0, lambda: self.processing_label.config(text=""))
    
    def append_transcription(self, text):
        """Append transcription to text widget"""
        if text and len(text) > 1:
            timestamp = time.strftime("%H:%M:%S")
            self.results_text.insert(tk.END, f"[{timestamp}] ", "timestamp")
            self.results_text.insert(tk.END, f"{text}\n", "text")
            self.results_text.see(tk.END)
    
    def monitor_audio_level(self):
        """Monitor and display audio input level"""
        if self.is_recording:
            try:
                # Check recent frames for level
                with self.processing_lock:
                    if len(self.all_audio_frames) > 0:
                        recent_frames = self.all_audio_frames[-5:]  # Last 5 frames
                        audio_data = np.frombuffer(b''.join(recent_frames), dtype=np.int16)
                        level = np.abs(audio_data).mean() / 32768.0 * 100
                        level = min(100, level * 10)  # Scale up for visibility
                        
                        self.level_bar['value'] = level
                        self.level_label.config(text=f"{int(level)}%")
            except:
                pass
            
            self.root.after(100, self.monitor_audio_level)
    
    def update_timer(self):
        """Update recording timer"""
        if self.is_recording:
            elapsed = int(time.time() - self.start_time)
            minutes = elapsed // 60
            seconds = elapsed % 60
            self.timer_label.config(text=f"{minutes:02d}:{seconds:02d}")
            self.root.after(1000, self.update_timer)
    
    def stop_recording(self):
        """Stop recording"""
        self.is_recording = False
        
        # Give threads time to finish processing
        self.update_status("⏳ Processing remaining audio...", "orange")
        self.root.update()
        
        # Wait a moment for final processing
        time.sleep(0.5)
        
        # Stop stream
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None
        
        # Process batch if in batch mode
        if self.mode == "batch":
            self.batch_transcribe()
        
        # Update UI
        self.record_btn.config(text="🎤 Start Live Transcription", state="normal")
        self.record_indicator.itemconfig(self.indicator_circle, fill="gray")
        self.clear_btn.config(state="normal")
        self.timer_label.config(text="00:00")
        self.level_bar['value'] = 0
        self.level_label.config(text="0%")
        self.processing_label.config(text="")
        
        total_duration = len(self.all_audio_frames) * self.CHUNK / self.RATE
        self.update_status(f"✅ Recording stopped. Captured {total_duration:.1f} seconds of audio in {self.segment_count} segments", "green")
    
    def clear_text(self):
        """Clear the transcription text"""
        self.results_text.delete(1.0, tk.END)
        self.update_status("🗑️ Text cleared", "blue")
    
    def on_closing(self):
        """Clean up when closing the application"""
        self.is_recording = False
        if self.stream:
            try:
                self.stream.stop_stream()
                self.stream.close()
            except:
                pass
        self.audio.terminate()
        self.root.destroy()

def main():
    root = tk.Tk()
    app = LiveMicTranscriber(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()