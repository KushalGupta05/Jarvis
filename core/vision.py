"""One-shot, local screen analysis. Never save screenshots to the chat database."""

from io import BytesIO


def as_png(image):
    image.thumbnail((1440, 1000))
    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="PNG")
    return buffer.getvalue()


def capture():
    from PIL import ImageGrab

    return as_png(ImageGrab.grab())


def review(pending, brain, question, capture_image):
    def analyze():
        image = capture_image()
        return brain.read_only(question, image=image)

    return pending.request(
        "Share one snapshot of your primary display with local Qwen3.5? "
        "Hide private windows before confirming. Jarvis will not save the image.\n\n" + question,
        analyze,
    )
