
import curses
import time
import json
import random
from pathlib import Path
import os

# --- Word Loading ---
WORD_LIST = []

def load_words():
    """Loads the word list from a system dictionary file."""
    global WORD_LIST
    dict_path = "/usr/share/dict/words"
    if os.path.exists(dict_path):
        with open(dict_path, "r") as f:
            WORD_LIST = [word.strip().lower() for word in f]

# --- Configuration & Constants ---
LETTER_FREQ_ORDER = list("etaoinsrhldcumfpgwybvkxjqz")
INITIAL_LETTERS = set(list("neitar"))
WORDS_PER_LESSON = 30 # Increased for a slightly longer lesson
PROFICIENCY_THRESHOLD = {"accuracy": 95.0, "wpm": 20.0}
CONFIG_FILE = Path.home() / ".cli_typer_profile.json"

# --- User Profile Management ---
def load_profile():
    """Loads the user profile. Creates a default one if it doesn't exist."""
    if not CONFIG_FILE.exists():
        return {"learned_letters": sorted(list(INITIAL_LETTERS)), "stats": {}}
    try:
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {"learned_letters": sorted(list(INITIAL_LETTERS)), "stats": {}}

def save_profile(profile):
    """Saves the user profile."""
    with open(CONFIG_FILE, "w") as f:
        json.dump(profile, f, indent=2)


def generate_word(letters, min_len=3, max_len=7):
    """Generates a random word from a given set of letters."""
    length = random.randint(min_len, max_len)
    return "".join(random.choice(letters) for _ in range(length))

def generate_lesson_text(learned_letters, num_words=WORDS_PER_LESSON):
    """Generates a full lesson string from the word list."""
    if not learned_letters:
        learned_letters = list(INITIAL_LETTERS)

    learned_letters_set = set(learned_letters)
    
    # Filter the word list to include only words that can be typed with the learned letters
    eligible_words = [
        word for word in WORD_LIST 
        if set(word).issubset(learned_letters_set) and 3 <= len(word) <= 7
    ]

    if not eligible_words:
        # Fallback to original random word generation if no eligible words are found
        words = [generate_word(learned_letters) for _ in range(num_words)]
    else:
        words = random.choices(eligible_words, k=num_words)

    return " ".join(words)

# --- Core Typing Application Class ---
class Typer:
    """Encapsulates the state and logic of the typing application."""

    def __init__(self, stdscr, profile):
        self.stdscr = stdscr
        self.profile = profile
        
        # Get terminal dimensions
        self.height, self.width = self.stdscr.getmaxyx()
        
        # Generate lesson text that fits the initial screen width
        self.lesson_text = generate_lesson_text(self.profile["learned_letters"])
        
        # UI layout constants
        self.text_start_y, self.text_start_x = 2, 2
        self.line_width = self.width - self.text_start_x * 2

        self.user_input = []
        self.start_time = None
        self.wpm = 0
        self.accuracy = 100

        self._setup_curses()

    def _setup_curses(self):
        """Initializes curses colors and settings."""
        curses.curs_set(1)
        curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)
        curses.init_pair(2, curses.COLOR_RED, curses.COLOR_BLACK)
        curses.init_pair(3, curses.COLOR_WHITE, curses.COLOR_BLACK)
        curses.init_pair(4, curses.COLOR_BLACK, curses.COLOR_WHITE)
        self.colors = {
            "correct": curses.color_pair(1),
            "incorrect": curses.color_pair(2),
            "default": curses.color_pair(3),
            "cursor": curses.color_pair(4)
        }

    def _get_lesson_line_count(self):
        """Calculates how many lines the lesson text will occupy."""
        if self.line_width <= 0: return 1
        return (len(self.lesson_text) // self.line_width) + 1

    def _display_lesson(self):
        """
        Displays the lesson text, wrapping it across multiple lines if it
        exceeds the terminal width.
        """
        # Failsafe for extremely small terminal
        if self.line_width <= 0:
            self.stdscr.addstr(self.text_start_y, 0, "Terminal too small!")
            return

        for i, char in enumerate(self.lesson_text):
            # Calculate the (y, x) position for the character
            display_y = self.text_start_y + (i // self.line_width)
            display_x = self.text_start_x + (i % self.line_width)

            # Stop drawing if we're about to write off the bottom of the screen
            if display_y >= self.height - 2:
                break

            color = self.colors["default"]
            if i < len(self.user_input):
                color = self.colors["correct"] if self.user_input[i] == char else self.colors["incorrect"]
            
            attribute = self.colors["cursor"] if i == len(self.user_input) else color
            self.stdscr.addstr(display_y, display_x, char, attribute)
    
    def _display_ui(self):
        """Central function to draw the entire user interface."""
        self.stdscr.clear()
        
        # Header
        self.stdscr.addstr(0, 2, "Typing Trainer (keybr.com style)", curses.A_BOLD)
        self.stdscr.addstr(0, self.width - 20, "Press ESC to quit")
        
        # Lesson Text
        self._display_lesson()
        
        # Stats
        stats_y = self.text_start_y + self._get_lesson_line_count() + 1
        if stats_y < self.height - 1:
            if self.start_time:
                elapsed_time = max(time.time() - self.start_time, 1)
                self.wpm = (len(self.user_input) / 5) / (elapsed_time / 60)
                errors = sum(1 for i, c in enumerate(self.user_input) if self.lesson_text[i] != c)
                self.accuracy = ((len(self.user_input) - errors) / len(self.user_input)) * 100 if self.user_input else 100

            stats_line = f"WPM: {self.wpm:.1f} | Accuracy: {self.accuracy:.1f}% | Letters: {' '.join(self.profile['learned_letters'])}"
            self.stdscr.addstr(stats_y, self.text_start_x, stats_line)
        
        self.stdscr.refresh()

    def run(self):
        """Main loop for the typing test."""
        while len(self.user_input) < len(self.lesson_text):
            self._display_ui()

            try:
                key = self.stdscr.getkey()
            except curses.error:
                time.sleep(0.1)
                continue

            if self.start_time is None and key:
                self.start_time = time.time()

            if ord(key) == 27:  # ESC key
                return False
            
            if key in ("KEY_BACKSPACE", '\b', '\x7f'):
                if self.user_input:
                    self.user_input.pop()
            elif len(key) == 1:
                self.user_input.append(key)

        
        
        
        summary_y = self.text_start_y + self._get_lesson_line_count() + 3
        if summary_y < self.height:
            # Check for proficiency and unlock new letter
            if (self.accuracy >= PROFICIENCY_THRESHOLD["accuracy"] and 
                self.wpm >= PROFICIENCY_THRESHOLD["wpm"]):
                current_learned_set = set(self.profile["learned_letters"])
                for letter in LETTER_FREQ_ORDER:
                    if letter not in current_learned_set:
                        self.profile["learned_letters"].append(letter)
                        self.profile["learned_letters"].sort()
                        unlock_msg = f"🎉 New letter unlocked: '{letter}'!"
                        self.stdscr.addstr(summary_y, self.text_start_x, unlock_msg, self.colors["correct"])
                        summary_y += 1
                        break

            save_profile(self.profile)
            self.stdscr.addstr(summary_y, self.text_start_x, "Lesson finished! Progress saved.")
            summary_y += 1
            self.stdscr.addstr(summary_y, self.text_start_x, "Press 'c' to continue or 'q' to quit.")

            while True:
                try:
                    key = self.stdscr.getkey()
                    if key == 'c':
                        return True
                    elif key == 'q':
                        return False
                except curses.error:
                    time.sleep(0.1)
                    continue

def main(stdscr):
    """Wrapper function to be called by curses."""
    profile = load_profile()
    app = Typer(stdscr, profile)
    while app.run():
        app = Typer(stdscr, app.profile)

if __name__ == "__main__":
    load_words()
    try:
        curses.wrapper(main)
        print("✅ Typing trainer exited cleanly. Your progress has been saved.")
    except KeyboardInterrupt:
        print("\n🛑 Program interrupted by user. Exiting.")
    except Exception as e:
        # Catch other curses errors, e.g., terminal too small.
        print(f"\nAn error occurred: {e}")
        print("Please ensure your terminal window is large enough and try again.")
n.")
ugh and try again.")
n.")
 try again.")
n.")
 and try again.")
n.")
