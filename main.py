import os
import tkinter as tk
from tkinter import messagebox
from dotenv import load_dotenv
from google import genai
from google.genai import types


load_dotenv()


class GuessAnimalApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Угадай животное — ИИ Ведущий")
        self.root.geometry("500x500")
        self.root.resizable(False, False)
        self.root.configure(padx=20, pady=20)

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            messagebox.showwarning(
                "Внимание",
                "Переменная окружения GEMINI_API_KEY не найдена.\n"
                "Укажите ключ в системе, файле .env или в коде."
            )
        self.client = genai.Client(api_key=api_key)
        self.model_id = "gemini-3.5-flash"

        self.used_animals = []
        self.secret_animal = ""
        self.forbidden_words = []
        self.round_active = False

        self.setup_ui()

    def setup_ui(self):
        self.welcome_label = tk.Label(
            self.root,
            text="Добро пожаловать в игру «Угадай животное»!",
            font=("Arial", 13, "bold"),
            wraplength=460,
            justify="center"
        )
        self.welcome_label.pack(pady=(0, 12))

        self.start_button = tk.Button(
            self.root,
            text="START",
            font=("Arial", 12, "bold"),
            bg="#4CAF50",
            fg="white",
            width=16,
            pady=4,
            command=self.start_round
        )
        self.start_button.pack(pady=(0, 14))

        guess_frame = tk.Frame(self.root)
        guess_frame.pack(pady=(0, 12))

        self.guess_entry = tk.Entry(
            guess_frame,
            font=("Arial", 12),
            width=24,
            state=tk.DISABLED
        )
        self.guess_entry.pack(side=tk.LEFT, padx=(0, 8))
        self.guess_entry.bind("<Return>", lambda event: self.check_guess())

        self.guess_button = tk.Button(
            guess_frame,
            text="Проверить",
            font=("Arial", 11, "bold"),
            bg="#2196F3",
            fg="white",
            padx=10,
            pady=2,
            state=tk.DISABLED,
            command=self.check_guess
        )
        self.guess_button.pack(side=tk.LEFT)

        self.reveal_button = tk.Button(
            self.root,
            text="Показать ответ",
            font=("Arial", 10),
            padx=10,
            pady=2,
            state=tk.DISABLED,
            command=self.reveal_answer
        )
        self.reveal_button.pack(pady=(0, 12))

        self.output_text = tk.Text(
            self.root,
            font=("Consolas", 11),
            height=13,
            width=52,
            state=tk.DISABLED,
            bg="#F4F4F4",
            relief=tk.SOLID,
            borderwidth=1,
            padx=10,
            pady=10,
            wrap=tk.WORD
        )
        self.output_text.pack(fill=tk.BOTH, expand=True)

    def set_output(self, text: str):
        self.output_text.config(state=tk.NORMAL)
        self.output_text.delete("1.0", tk.END)
        self.output_text.insert(tk.END, text)
        self.output_text.config(state=tk.DISABLED)

    def append_output(self, text: str):
        self.output_text.config(state=tk.NORMAL)
        self.output_text.insert(tk.END, "\n" + text)
        self.output_text.see(tk.END)
        self.output_text.config(state=tk.DISABLED)

    def set_controls_busy(self, busy: bool):
        if busy:
            self.start_button.config(state=tk.DISABLED)
            self.guess_button.config(state=tk.DISABLED)
            self.guess_entry.config(state=tk.DISABLED)
            self.reveal_button.config(state=tk.DISABLED)
            self.root.update_idletasks()
        else:
            self.start_button.config(state=tk.NORMAL)
            if self.round_active:
                self.guess_button.config(state=tk.NORMAL)
                self.guess_entry.config(state=tk.NORMAL)
                self.reveal_button.config(state=tk.NORMAL)
                self.guess_entry.focus()
            else:
                self.guess_button.config(state=tk.DISABLED)
                self.guess_entry.config(state=tk.DISABLED)
                self.reveal_button.config(state=tk.DISABLED)

    def generate_animal_and_forbidden(self):
        if self.used_animals:
            excluded = ", ".join(self.used_animals)
        else:
            excluded = "нет"

        prompt = (
            "Ты ведущий игры «Угадай животное». "
            "Придумай одно известное животное на русском языке "
            f"(не используй этих животных: {excluded}). "
            "Придумай ровно 3 запрещённых слова (ассоциации), которые нельзя "
            "использовать при объяснении этого животного.\n\n"
            "Ответь СТРОГО в таком формате без лишнего текста:\n"
            "Животное: <НАЗВАНИЕ>\n"
            "Запрещённые слова: <слово1>, <слово2>, <слово3>"
        )

        response = self.client.models.generate_content(
            model=self.model_id,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=1.0)
        )

        animal = ""
        forbidden = []

        for line in response.text.strip().splitlines():
            lower_line = line.lower()
            if lower_line.startswith("животное:"):
                animal = line.split(":", 1)[1].strip()
            elif lower_line.startswith("запрещённые слова:") or lower_line.startswith("запрещенные слова:"):
                raw_words = line.split(":", 1)[1].strip()
                forbidden = []
                for w in raw_words.split(","):
                    cleaned = w.strip()
                    if cleaned:
                        forbidden.append(cleaned)

        if not animal:
            raise ValueError("Модель вернула ответ не в ожидаемом формате.")

        if len(forbidden) < 3:
            raise ValueError("Модель вернула ответ не в ожидаемом формате.")

        return animal, forbidden[:3]

    def ask_host_for_hint(self, user_guess: str) -> str:
        forbidden_str = ", ".join(self.forbidden_words)
        prompt = (
            "Ты ведущий игры «Угадай животное». "
            f"Загаданное животное: «{self.secret_animal}». "
            f"Запрещённые слова: {forbidden_str}. "
            f"Игрок предположил: «{user_guess}».\n"
            "Ответь на русском языке (2-3 предложения):\n"
            "1. Скажи, угадал ли игрок (учитывай синонимы и множественное число, "
            "но не называй загаданное животное напрямую, если не угадал).\n"
            "2. Дай подсказку, НЕ используя ни одно из запрещённых слов и их однокоренных форм."
        )

        response = self.client.models.generate_content(
            model=self.model_id,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.7)
        )
        return response.text.strip()

    def start_round(self):
        self.round_active = False
        self.set_controls_busy(True)
        self.set_output("Ведущий загадывает животное и подбирает запрещённые слова...")

        try:
            animal, forbidden = self.generate_animal_and_forbidden()
            self.secret_animal = animal
            self.forbidden_words = forbidden
            self.used_animals.append(animal)
            self.round_active = True

            forbidden_lines_list = []
            for i, word in enumerate(self.forbidden_words):
                forbidden_lines_list.append(f"{i + 1}. {word}")
            forbidden_lines = "\n".join(forbidden_lines_list)

            self.set_output(
                "Раунд начался! Животное загадано.\n\n"
                "Запрещённые слова (ведущий не использует их в подсказках):\n"
                f"{forbidden_lines}\n\n"
                "Введите ваш вариант ответа и нажмите «Проверить»."
            )
        except Exception as e:
            self.set_output(f"Ошибка при запуске раунда:\n{e}")
        finally:
            self.set_controls_busy(False)

    def check_guess(self):
        if not self.round_active:
            return

        user_guess = self.guess_entry.get().strip()
        if not user_guess:
            messagebox.showinfo("Пустой ввод", "Введите название животного.")
            return

        self.guess_entry.delete(0, tk.END)
        self.set_controls_busy(True)
        self.append_output(f"\nВаш вариант: {user_guess}\nВедущий проверяет...")

        try:
            reply = self.ask_host_for_hint(user_guess)
            self.append_output(f"Ведущий: {reply}")
        except Exception as e:
            self.append_output(f"Ошибка при проверке ответа:\n{e}")
        finally:
            self.set_controls_busy(False)

    def reveal_answer(self):
        if not self.round_active:
            return

        self.round_active = False
        self.append_output(
            f"\nОтвет: {self.secret_animal.upper()}\n"
            "Нажмите START, чтобы сыграть ещё раз."
        )
        self.set_controls_busy(False)


if __name__ == "__main__":
    root = tk.Tk()
    app = GuessAnimalApp(root)
    root.mainloop()