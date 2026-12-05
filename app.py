"""App tính bill quán trà sữa (Streamlit). Chạy: streamlit run bill_streamlit.py"""
import streamlit as st

MENU = {
    "Trà sữa trân châu": 35000, "Trà sữa matcha": 40000,
    "Trà sữa khoai môn": 38000, "Hồng trà sữa": 32000,
    "Trà đào cam sả": 38000, "Trà vải": 36000, "Trà chanh": 25000,
    "Cà phê sữa": 28000, "Bạc xỉu": 30000, "Sinh tố xoài": 42000,
    "Cookie đá xay": 45000, "Sữa tươi trân châu đường đen": 42000,
}
SIZES = {"S": -5000, "M": 0, "L": 7000}
TOPPINGS = {"Trân châu đen": 5000, "Thạch dừa": 5000, "Pudding": 7000,
            "Kem cheese": 10000, "Thạch trái cây": 5000}


def money(n):
    return f"{round(n):,}".replace(",", ".") + "đ"


st.set_page_config(page_title="Quán Trà Sữa", page_icon="🧋", layout="wide")
st.title("🧋 Quán Trà Sữa - Tính Bill")
if "cart" not in st.session_state:
    st.session_state.cart = []
cart = st.session_state.cart

left, right = st.columns([3, 2])

with left:
    st.subheader("Chọn sản phẩm")
    drink = st.selectbox("Món", list(MENU), format_func=lambda d: f"{d} - {money(MENU[d])}")
    size = st.radio("Size", list(SIZES), index=1, horizontal=True,
                    format_func=lambda s: f"{s} ({SIZES[s]:+,}đ)".replace(",", ".") if SIZES[s] else s)
    tops = st.multiselect("Topping", list(TOPPINGS),
                          format_func=lambda t: f"{t} (+{money(TOPPINGS[t])})")
    qty = st.number_input("Số lượng", 1, 99, 1)
    price = MENU[drink] + SIZES[size] + sum(TOPPINGS[t] for t in tops)
    st.info(f"Đơn giá: {money(price)} · Thành tiền: {money(price * qty)}")
