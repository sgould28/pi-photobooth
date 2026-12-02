
import tkinter as tk
import threading
import queue

from pathlib import Path
from datetime import datetime

from PIL import Image, ImageTk, ImageOps
from picamera2 import Picamera2

from s3_upload import upload_photo
from qr_code import generate_qr_code


# ---------------------------------
# SETTINGS
# ---------------------------------

BG = "#181827"
PINK = "#e89ab0"
WHITE = "#ffffff"

PHOTO_DIR = Path(__file__).parent / "photos"
PHOTO_DIR.mkdir(parents=True, exist_ok=True)


class PhotoBooth:
    def __init__(self, root):
        self.root = root
        self.root.title("Mini Photo Booth")

        # Waveshare 5-inch touchscreen
        self.root.geometry("800x480")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg=BG)

        # Exit with Escape or the EXIT button
        self.root.bind(
            "<Escape>",
            lambda event: self.close()
        )
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.photo_path = None
        self.photo_ref = None
        self.qr_ref = None
        self.qr_image = None

        self.preview_label = None
        self.preview_enabled = True
        self.capturing = False
        self.closing = False

        self.results = queue.Queue()

        # ---------------------------------
        # CAMERA CONFIGURATION
        # ---------------------------------

        self.camera = Picamera2()

        # BGR888 fixes blue/red colors in Pillow preview
        self.preview_config = (
            self.camera.create_preview_configuration(
                main={
                    "size": (640, 480),
                    "format": "BGR888"
                },
                buffer_count=3
            )
        )

        # Full-resolution camera capture
        self.still_config = (
            self.camera.create_still_configuration(
                main={
                    "size": (2592, 1944)
                }
            )
        )

        self.camera.configure(self.preview_config)
        self.camera.start()

        self.show_home()

        self.root.after(150, self.update_preview)
        self.root.after(100, self.check_results)

    # ---------------------------------
    # CLOSE APPLICATION
    # ---------------------------------

    def close(self):
        if self.closing or self.capturing:
            return

        self.closing = True
        self.preview_enabled = False

        self.camera.stop()
        self.camera.close()
        self.root.destroy()

    # ---------------------------------
    # INTERFACE HELPERS
    # ---------------------------------

    def clear_screen(self):
        self.preview_label = None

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

    def make_button(self, parent, text, command, size=15):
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
            self.close
        ).place(
            x=680,
            y=10,
            width=105,
            height=42
        )

    # ---------------------------------
    # LIVE CAMERA PREVIEW
    # ---------------------------------

    def update_preview(self):
        if self.closing:
            return

        if (
            self.preview_enabled
            and not self.capturing
            and self.preview_label is not None
        ):
            try:
                frame = self.camera.capture_array("main")

                image = Image.fromarray(frame)

                # Mirror the live preview horizontally
                image = ImageOps.mirror(image)

                image.thumbnail((480, 300))

                self.photo_ref = ImageTk.PhotoImage(image)

                self.preview_label.configure(
                    image=self.photo_ref
                )

            except Exception as error:
                print("Preview error:", error)

        self.root.after(150, self.update_preview)

    def add_live_preview(self, page):
        self.preview_label = tk.Label(
            page,
            bg="#34344d"
        )

        self.preview_label.place(
            x=160,
            y=68,
            width=480,
            height=300
        )

    # ---------------------------------
    # HOME SCREEN
    # ---------------------------------

    def show_home(self):
        self.preview_enabled = True
        self.capturing = False

        page = self.make_page()
        self.add_exit(page)

        self.make_label(
            page,
            "MINI PHOTO BOOTH",
            25
        ).place(
            x=175,
            y=8,
            width=450,
            height=48
        )

        self.add_live_preview(page)

        self.make_button(
            page,
            "TAKE PHOTO",
            lambda: self.countdown(3),
            18
        ).place(
            x=270,
            y=390,
            width=260,
            height=60
        )

    # ---------------------------------
    # COUNTDOWN WITH LIVE PREVIEW
    # ---------------------------------

    def countdown(self, number):
        if number <= 0:
            self.capture()
            return

        page = self.make_page()
        self.add_exit(page)
        self.add_live_preview(page)

        self.make_label(
            page,
            "GET READY!",
            23
        ).place(
            x=190,
            y=10,
            width=420,
            height=48
        )

        self.make_label(
            page,
            str(number),
            62
        ).place(
            x=330,
            y=375,
            width=140,
            height=90
        )

        self.root.after(
            1000,
            lambda: self.countdown(number - 1)
        )

    # ---------------------------------
    # CAPTURE PHOTO AND UPLOAD TO AWS
    # ---------------------------------

    def capture(self):
        self.preview_enabled = False
        self.capturing = True

        page = self.make_page()
        self.add_exit(page)

        self.make_label(
            page,
            "Taking your photo...",
            25
        ).place(
            x=135,
            y=155,
            width=530,
            height=70
        )

        self.make_label(
            page,
            "Uploading to AWS...",
            17
        ).place(
            x=160,
            y=240,
            width=480,
            height=55
        )

        threading.Thread(
            target=self.capture_worker,
            daemon=True
        ).start()

    def capture_worker(self):
        try:
            filename = datetime.now().strftime(
                "photo_%Y%m%d_%H%M%S_%f.jpg"
            )

            path = PHOTO_DIR / filename

            # Take the picture at full resolution
            self.camera.switch_mode_and_capture_file(
                self.still_config,
                str(path)
            )

            # MIRROR THE SAVED PHOTO
            # This makes the final picture match
            # what people saw in the live preview.
            with Image.open(path) as original:
                mirrored = ImageOps.mirror(original)
                mirrored.save(
                    path,
                    format="JPEG",
                    quality=95
                )

            # Upload the mirrored photo to AWS S3
            download_url = upload_photo(path)

            # Generate a QR code for the AWS photo
            qr_image = generate_qr_code(download_url)

            self.results.put(
                ("success", path, qr_image)
            )

        except Exception as error:
            self.results.put(
                ("error", str(error))
            )

    def check_results(self):
        if self.closing:
            return

        try:
            while True:
                result = self.results.get_nowait()

                self.capturing = False

                if result[0] == "success":
                    _, path, qr_image = result
                    self.show_photo(path, qr_image)

                elif result[0] == "error":
                    self.show_error(result[1])

        except queue.Empty:
            pass

        self.root.after(100, self.check_results)

    # ---------------------------------
    # PHOTO AND QR CODE SCREEN
    # ---------------------------------

    def show_photo(self, path, qr_image):
        self.preview_enabled = False

        self.photo_path = path
        self.qr_image = qr_image

        page = self.make_page()
        self.add_exit(page)

        self.make_label(
            page,
            "YOUR PHOTO!",
            25
        ).place(
            x=210,
            y=8,
            width=380,
            height=48
        )

        # Display mirrored photo on the left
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

        # Display QR code on the right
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
            x=190,
            y=415,
            width=220,
            height=52
        )

        self.make_button(
            page,
            "ENLARGE QR",
            self.show_large_qr
        ).place(
            x=455,
            y=415,
            width=195,
            height=52
        )

    # ---------------------------------
    # ENLARGED QR CODE SCREEN
    # ---------------------------------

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
            x=15,
            y=10,
            width=105,
            height=42
        )

        self.make_label(
            page,
            "SCAN TO DOWNLOAD",
            20
        ).place(
            x=200,
            y=5,
            width=400,
            height=45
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

    # ---------------------------------
    # ERROR SCREEN
    # ---------------------------------

    def show_error(self, message):
        self.preview_enabled = False

        page = self.make_page()
        self.add_exit(page)

        self.make_label(
            page,
            "Something Went Wrong",
            25
        ).place(
            x=150,
            y=55,
            width=500,
            height=65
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
            x=75,
            y=145,
            width=650,
            height=170
        )

        self.make_button(
            page,
            "BACK",
            self.show_home
        ).place(
            x=300,
            y=370,
            width=200,
            height=55
        )
