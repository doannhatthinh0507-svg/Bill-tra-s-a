"""App tính bill quán trà sữa (Python + Tkinter). Chạy: python3 bill_tra_sua.py"""
import tkinter as tk
from tkinter import ttk, messagebox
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
def unit_price(drink, size, tops):
    return MENU[drink] + SIZES[size] + sum(TOPPINGS[t] for t in tops)
def calc_bill(items, discount_pct=0, paid=0):
    sub = sum(i["price"] * i["qty"] for i in items)
    disc = sub * max(0, min(100, discount_pct)) / 100
    total = sub - disc
    return sub, disc, total, max(0, paid - total)
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("🧋 Quán Trà Sữa - Tính Bill")
        self.geometry("900x560")
        self.items = []  # {name,size,tops,price,qty}
        left = ttk.LabelFrame(self, text="Chọn sản phẩm")
        left.pack(side="left", fill="both", expand=True, padx=8, pady=8)
        ttk.Label(left, text="Món:").pack(anchor="w")
        self.lb = tk.Listbox(left, exportselection=False, height=12)
        for n, p in MENU.items():
            self.lb.insert("end", f"{n} - {money(p)}")
        self.lb.selection_set(0)
