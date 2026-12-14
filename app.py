import io
import hashlib
import streamlit as st
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

st.set_page_config(page_title="Photo Workshop 2.0", page_icon="🖼️", layout="wide")

st.title("Photo Workshop 2.0")
st.caption("Выделение области → восстановление фона → демонстрационный текстовый макет")

st.warning("Редактор предназначен для создания демонстрационных макетов. Экспортируемое изображение содержит заметную отметку «МАКЕТ».")

uploaded = st.file_uploader("Загрузи фотографию", type=["jpg", "jpeg", "png", "webp"])

def load_font(uploaded_font, size):
    if uploaded_font is not None:
        try:
            return ImageFont.truetype(io.BytesIO(uploaded_font.getvalue()), size=size)
        except Exception:
            pass
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            continue
    return ImageFont.load_default()

if uploaded:
    raw = Image.open(uploaded).convert("RGB")
    original_w, original_h = raw.size
    digest = hashlib.md5(uploaded.getvalue()).hexdigest()[:10]

    st.subheader("1. Выдели старую надпись")
    st.write("Пальцем или мышью нарисуй прямоугольник вокруг текста. Можно передвинуть и изменить рамку повторным выделением.")
    max_canvas_w = 1000
    scale = min(1.0, max_canvas_w / original_w)
    canvas_w = max(1, int(original_w * scale))
    canvas_h = max(1, int(original_h * scale))
    preview = raw.resize((canvas_w, canvas_h), Image.Resampling.LANCZOS)

    try:
        from streamlit_drawable_canvas import st_canvas
        canvas_result = st_canvas(
            fill_color="rgba(255, 60, 60, 0.18)",
            stroke_width=3,
            stroke_color="#ff3030",
            background_image=preview,
            update_streamlit=True,
            height=canvas_h,
            width=canvas_w,
            drawing_mode="rect",
            key=f"canvas_{digest}",
            display_toolbar=True,
        )
    except Exception as e:
        st.error("Не удалось загрузить инструмент выделения. Обнови страницу или перезапусти приложение.")
        st.exception(e)
        st.stop()

    objects = []
    if canvas_result.json_data and canvas_result.json_data.get("objects"):
        objects = canvas_result.json_data["objects"]
    rect = next((o for o in reversed(objects) if o.get("type") == "rect"), None)

    if rect:
        left = max(0, int(rect.get("left", 0) / scale))
        top = max(0, int(rect.get("top", 0) / scale))
        width = int(rect.get("width", 0) * rect.get("scaleX", 1) / scale)
        height = int(rect.get("height", 0) * rect.get("scaleY", 1) / scale)
        right = min(original_w, left + width)
        bottom = min(original_h, top + height)
    else:
        left = top = right = bottom = 0

    st.subheader("2. Восстановление фона")
    radius = st.slider("Сила восстановления", 1, 25, 9, help="Больше значение — шире область смешивания. Сложные текстуры могут восстанавливаться неидеально.")
    if rect and right > left + 2 and bottom > top + 2:
        st.caption(f"Выделенная область: {right-left} × {bottom-top} пикселей")
        if st.button("Восстановить фон в выделенной области", type="primary"):
            arr = np.array(raw)
            mask = np.zeros((original_h, original_w), dtype=np.uint8)
            pad = max(1, int(radius * 0.7))
            x1, y1 = max(0, left-pad), max(0, top-pad)
            x2, y2 = min(original_w, right+pad), min(original_h, bottom+pad)
            mask[y1:y2, x1:x2] = 255
            restored = cv2.inpaint(cv2.cvtColor(arr, cv2.COLOR_RGB2BGR), mask, radius, cv2.INPAINT_TELEA)
            restored = cv2.cvtColor(restored, cv2.COLOR_BGR2RGB)
            st.session_state[f"restored_{digest}"] = Image.fromarray(restored)
            st.session_state[f"rect_{digest}"] = (left, top, right, bottom)
    restored = st.session_state.get(f"restored_{digest}")
    if restored is not None:
        st.success("Фон обработан. Если результат неидеален, попробуй изменить силу восстановления и нажать кнопку ещё раз.")
    else:
        st.info("Сначала выдели область и нажми «Восстановить фон».")

    st.subheader("3. Текст демонстрационного макета")
    new_text = st.text_input("Новый текст", "ДЕМОНСТРАЦИОННАЯ МАРКИРОВКА")
    c1, c2 = st.columns(2)
    with c1:
        font_size = st.slider("Размер текста", 10, max(12, min(180, original_w // 3)), max(18, min(48, original_w // 12)))
        rotation = st.slider("Наклон", -45, 45, 0)
        opacity = st.slider("Непрозрачность", 20, 100, 90)
    with c2:
        text_color = st.color_picker("Цвет текста", "#222222")
        font_file = st.file_uploader("Свой шрифт (необязательно, .ttf)", type=["ttf"])
        position_mode = st.selectbox("Положение", ["По центру выделенной области", "Слева сверху выделенной области"])

    if restored is not None and st.button("Сформировать макет", type="primary"):
        base_img = restored.convert("RGBA")
        font = load_font(font_file, font_size)
        text_layer = Image.new("RGBA", base_img.size, (0,0,0,0))
        draw = ImageDraw.Draw(text_layer)
        bbox = draw.textbbox((0,0), new_text, font=font)
        tw, th = bbox[2]-bbox[0], bbox[3]-bbox[1]
        rect_saved = st.session_state.get(f"rect_{digest}", (0,0,original_w,original_h))
        x1,y1,x2,y2 = rect_saved
        if position_mode == "По центру выделенной области":
            tx = x1 + ((x2-x1)-tw)//2
            ty = y1 + ((y2-y1)-th)//2
        else:
            tx, ty = x1, y1
        rgba = tuple(int(text_color[i:i+2],16) for i in (1,3,5)) + (int(255*opacity/100),)
        draw.text((tx,ty), new_text, font=font, fill=rgba)
        if rotation:
            text_layer = text_layer.rotate(rotation, resample=Image.Resampling.BICUBIC, center=(tx+tw/2,ty+th/2))
        composed = Image.alpha_composite(base_img, text_layer)
        # Clear, prominent mockup label to prevent the result being mistaken for an authentic marking.
        watermark = Image.new("RGBA", composed.size, (0,0,0,0))
        wd = ImageDraw.Draw(watermark)
        wm_font = load_font(None, max(28, original_w//16))
        label = "МАКЕТ"
        wb = wd.textbbox((0,0), label, font=wm_font)
        wx = max(8, (original_w-(wb[2]-wb[0]))//2)
        wy = max(8, original_h//2)
        wd.text((wx,wy), label, font=wm_font, fill=(220,0,0,155), stroke_width=2, stroke_fill=(255,255,255,190))
        composed = Image.alpha_composite(composed, watermark).convert("RGB")
        st.session_state[f"final_{digest}"] = composed

    final_img = st.session_state.get(f"final_{digest}")
    if final_img is not None:
        st.subheader("Предпросмотр")
        st.image(final_img, use_container_width=True)
        out = io.BytesIO()
        final_img.save(out, format="PNG")
        st.download_button("Скачать PNG-макет", data=out.getvalue(), file_name="photo_workshop_mockup.png", mime="image/png")
else:
    st.info("Загрузи фотографию, чтобы начать.")
    st.markdown("**Как пользоваться:** нарисуй прямоугольник вокруг старого текста, восстанови фон, введи демонстрационный текст и сформируй макет.")
