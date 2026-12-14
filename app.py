
import io
import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

st.set_page_config(page_title="Photo Workshop", layout="wide")
st.title("Photo Workshop")
st.caption("Локальный редактор фотографий • макеты с обязательной маркировкой")

uploaded = st.file_uploader("Загрузить фотографию", type=["jpg", "jpeg", "png", "webp"])
if not uploaded:
    st.info("Загрузите фотографию, чтобы начать.")
    st.stop()

original = Image.open(uploaded).convert("RGBA")
w, h = original.size

left, right = st.columns([1.5, 1])
with right:
    st.subheader("Текст макета")
    text = st.text_input("Надпись", "ВЕС 4565 КГ")
    x_pct = st.slider("Положение по горизонтали", 0, 100, 50)
    y_pct = st.slider("Положение по вертикали", 0, 100, 55)
    font_size = st.slider("Размер текста", 12, max(14, min(220, w // 3)), max(18, min(64, w // 10)))
    rotation = st.slider("Наклон", -25, 25, 0)
    opacity = st.slider("Непрозрачность", 10, 100, 65)
    distress = st.slider("Эффект потёртости", 0, 90, 35)
    st.markdown("---")
    st.subheader("Маркировка макета")
    watermark = st.checkbox("Добавить заметную маркировку «МАКЕТ»", value=True)
    st.caption("Маркировка помогает отличить учебный/демонстрационный макет от подлинной фотографии.")

def get_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/impact.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
    ]
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()

# Draw text on transparent layer
layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
draw = ImageDraw.Draw(layer)
font = get_font(font_size)
bbox = draw.textbbox((0, 0), text, font=font, stroke_width=0)
tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
tx = int((w - tw) * x_pct / 100)
ty = int((h - th) * y_pct / 100)
draw.text((tx, ty), text, font=font, fill=(235, 220, 175, int(255 * opacity / 100)))

if distress:
    arr = np.array(layer)
    rng = np.random.default_rng(42)
    noise = rng.random((h, w))
    # Randomly remove small patches from the lettering to simulate worn paint.
    mask = arr[:, :, 3] > 0
    remove = noise < (distress / 100 * 0.30)
    arr[remove & mask, 3] = 0
    layer = Image.fromarray(arr, "RGBA")

if rotation:
    layer = layer.rotate(rotation, resample=Image.Resampling.BICUBIC, center=(tx + tw/2, ty + th/2))

result = Image.alpha_composite(original, layer)

if watermark:
    wm = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wm)
    wf = get_font(max(18, w // 18))
    label = "МАКЕТ"
    wb = wd.textbbox((0, 0), label, font=wf)
    pad = max(8, w // 100)
    ww, wh = wb[2] - wb[0], wb[3] - wb[1]
    # Visible diagonal watermark across the image
    wd.text((w - ww - pad, h - wh - pad), label, font=wf, fill=(255, 255, 255, 210),
            stroke_width=max(1, w // 500), stroke_fill=(30, 30, 30, 220))
    result = Image.alpha_composite(result, wm)

with left:
    st.subheader("Предпросмотр")
    st.image(result.convert("RGB"), use_container_width=True)
    buf = io.BytesIO()
    result.convert("RGB").save(buf, format="PNG")
    st.download_button("Скачать макет PNG", data=buf.getvalue(),
                       file_name="photo_mockup.png", mime="image/png")
