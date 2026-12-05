        if c2.button("➕", key=f"p{i}"):
            it["qty"] += 1; st.rerun()
        if c3.button("➖", key=f"m{i}"):
            it["qty"] -= 1
            if it["qty"] <= 0:
                cart.pop(i)
            st.rerun()
        if c4.button("🗑", key=f"d{i}"):
            cart.pop(i); st.rerun()

    st.divider()
    disc = st.number_input("Giảm giá (%)", 0, 100, 0)
    paid = st.number_input("Khách đưa (đ)", 0, step=1000)
    sub = sum(i["price"] * i["qty"] for i in cart)
    dv = sub * disc / 100
    total = sub - dv
    st.write(f"Tạm tính: **{money(sub)}**")
    st.write(f"Giảm giá: **-{money(dv)}**")
    st.metric("TỔNG CỘNG", money(total))
    if paid:
        if paid >= total:
            st.success(f"Tiền thừa: {money(paid - total)}")
        else:
            st.error(f"Còn thiếu: {money(total - paid)}")

    if cart:
        lines = ["===== QUÁN TRÀ SỮA ====="]
        for i in cart:
            t = f" + {', '.join(i['tops'])}" if i["tops"] else ""
            lines.append(f"{i['name']} ({i['size']}){t}\n   {i['qty']} x {money(i['price'])} = {money(i['price'] * i['qty'])}")
        lines += ["-" * 24, f"Tạm tính: {money(sub)}", f"Giảm giá: -{money(dv)}",
                  f"TỔNG: {money(total)}", "Cảm ơn quý khách!"]
        st.download_button("🧾 Tải bill (.txt)", "\n".join(lines), "bill.txt", use_container_width=True)
        if st.button("Xóa hết", use_container_width=True):
            cart.clear(); st.rerun()

Antigravity
