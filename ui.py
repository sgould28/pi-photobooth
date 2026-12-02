
import tkinter as tk
import threading
import queue

from PIL import Image, ImageTk

from camera import take_photo
from s3_upload import upload_photo
from qr_code import generate_qr_code


BG = "#181827"
PINK = "#e89ab0"
WHITE = "#ffffff"


class PhotoBooth:
    def __init__(self, root):
        self.root = root
        self.root.title("Mini Photo Booth")
        self.root.geometry("800x480")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg=BG)

        # Escape key can also close the application
        self.root.bind(
            "<Escape>",
            lambda event: self.root.destroy()
        )

        self.photo_path = None
        self.photo_ref = None
        self.qr_ref = None
        self.qr_image = None

        # Safely pass results from worker thread to Tkinter
        self.results = queue.Queue()
        self.root.after(100, self.check_results)

        self.show_home()

    def clear_screen(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def make_page(self):
        self.clear_screen()

        page = tk.Frame(
            self.root,
            bg=BG,
            width=800,
            height=480
        )
        page.pack(fill="both", expand=True)
        page.pack_propagate(False)

        return page

    def make_label(self, parent, text, size=24):
        return tk.Label(
            parent,
            text=text,
            font=("Arial", size, "bold"),
            fg=WHITE,
            bg=BG
        )

    def make_button(self, parent, text, command,
                    size=15):
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=("Arial", size, "bold"),
            bg=PINK,
            fg=BG,
            activebackground="#f4b6ca",
            padx=10,
            pady=5,
            relief="flat"
        )

    def add_exit(self, page):
        self.make_button(
            page,
            "EXIT",
            self.root.destroy
        ).place(
            x=680, y=10,
            width=105, height=42
        )

    def show_home(self):
        page = self.make_page()
        self.add_exit(page)

        self.make_label(
            page,
            "MINI PHOTO BOOTH",
            30
        ).place(
            x=120, y=90,
            width=560, height=70
        )

        self.make_button(
            page,
            "TAKE PHOTO",
            lambda: self.countdown(3),
            20
        ).place(
            x=260, y=210,
            width=280, height=75
        )

        self.make_label(
            page,
            "Tap to capture a memory!",
            15
        ).place(
            x=170, y=325,
            width=460, height=45
        )

    def countdown(self, number):
        if number <= 0:
            self.capture()
            return

        page = self.make_page()
        self.add_exit(page)

        self.make_label(
            page,
            "GET READY!",
            28
        ).place(
            x=200, y=65,
            width=400, height=60
        )

        self.make_label(
            page,
            str(number),
            85
        ).place(
            x=300, y=145,
            width=200, height=170
        )

        self.root.after(
            1000,
            lambda: self.countdown(number - 1)
        )

    def capture(self):
        page = self.make_page()
        self.add_exit(page)

        self.make_label(
            page,
            "Taking your photo...",
            25
        ).place(
            x=140, y=160,
            width=520, height=70
        )

        self.make_label(
            page,
            "Uploading to AWS after capture",
            14
        ).place(
            x=120, y=245,
            width=560, height=45
        )

        threading.Thread(
            target=self.capture_worker,
            daemon=True
        ).start()

    def capture_worker(self):
        try:
            # Take the picture
            path = take_photo()

            # Upload it to S3
            download_url = upload_photo(path)

            # Generate a QR code from its download URL
            qr_image = generate_qr_code(download_url)

            self.results.put(
                ("success", path, qr_image)
            )

        except Exception as error:
            self.results.put(
                ("error", str(error))
            )

    def check_results(self):
        try:
            while True:
                result = self.results.get_nowait()

                if result[0] == "success":
                    _, path, qr_image = result
                    self.show_photo(path, qr_image)

                elif result[0] == "error":
                    self.show_error(result[1])

        except queue.Empty:
            pass

        self.root.after(100, self.check_results)

    def show_photo(self, path, qr_image):
        self.photo_path = path
        self.qr_image = qr_image

        page = self.make_page()
        self.add_exit(page)

        self.make_label(
            page,
            "YOUR PHOTO!",
            25
        ).place(
            x=210, y=8,
            width=380, height=48
        )

        # Photo preview on the LEFT
        with Image.open(path) as original:
            image = original.copy()

        image.thumbnail((340, 270))

        self.photo_ref = ImageTk.PhotoImage(image)

        tk.Label(
            page,
            image=self.photo_ref,
            bg=BG
        ).place(
            x=185 - image.width // 2,
            y=105,
            width=image.width,
            height=image.height
        )

        # QR code on the RIGHT
        qr_small = qr_image.copy()

        qr_small.thumbnail(
            (340, 340),
            Image.Resampling.NEAREST
        )

        self.qr_ref = ImageTk.PhotoImage(qr_small)

        tk.Label(
            page,
            image=self.qr_ref,
            bg=WHITE
        ).place(
            x=620 - qr_small.width // 2,
            y=65,
            width=qr_small.width,
            height=qr_small.height
        )

        self.make_button(
            page,
            "TAKE ANOTHER",
            self.show_home
        ).place(
            x=190, y=415,
            width=220, height=52
        )

        self.make_button(
            page,
            "ENLARGE QR",
            self.show_large_qr
        ).place(
            x=455, y=415,
            width=195, height=52
        )

    def show_large_qr(self):
        if self.qr_image is None:
            return

        page = self.make_page()
        self.add_exit(page)

        self.make_button(
            page,
            "BACK",
            lambda: self.show_photo(
                self.photo_path,
                self.qr_image
            )
        ).place(
            x=15, y=10,
            width=105, height=42
        )

        self.make_label(
            page,
            "SCAN TO DOWNLOAD",
            20
        ).place(
            x=200, y=5,
            width=400, height=45
        )

        qr_large = self.qr_image.copy()
        qr_large.thumbnail(
            (395, 395),
            Image.Resampling.NEAREST
        )

        self.qr_ref = ImageTk.PhotoImage(qr_large)

        tk.Label(
            page,
            image=self.qr_ref,
            bg=WHITE
        ).place(
            x=400 - qr_large.width // 2,
            y=65,
            width=qr_large.width,
            height=qr_large.height
        )

    def show_error(self, message):
        page = self.make_page()
        self.add_exit(page)

        self.make_label(
            page,
            "Something Went Wrong",
            25
        ).place(
            x=150, y=55,
            width=500, height=65
        )

        tk.Label(
            page,
            text=message[-450:],
            font=("Arial", 12),
            fg=WHITE,
            bg=BG,
            wraplength=650,
            justify="center"
        ).place(
            x=75, y=145,
            width=650, height=170
        )

        self.make_button(
            page,
            "BACK",
            self.show_home
        ).place(
            x=300, y=370,
            width=200, height=55
        )
